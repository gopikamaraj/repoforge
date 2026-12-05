"""Phase 3: the model rung's access to a local model, through the hackathon's drafting client.

Nothing here decides correctness: a completion is only text. Callers accept a patch only by running code.

* The client is ``repoforge.drafting`` (``load_settings`` -> ``OllamaBackend`` -> ``Drafter``), used as Step 3b
  uses it: temperature 0, a fixed seed, one request at a time, every call recorded (redacted) by the drafter.
* Only the local, free backend is allowed (no paid or cloud backend can be constructed here).
* A call budget is enforced across processes: every backend call (the drafter retries once on an invalid
  output or an infrastructure error, and that retry is a call) is one line of the JSONL call log, and a new call is
  refused once the log holds ``budget`` lines.
* One request at a time: an exclusive lock file is held for the duration of each call.
* Nothing configuration-derived is written except the model name and the redacted endpoint host.
"""

from __future__ import annotations

import json
import os
import sys
import time
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from repoforge.core.hashing import sha256_bytes
from repoforge.drafting.base import EndpointError, endpoint_message

SEED = 20261201
ROLE = "patch"


class ModelUnavailable(EndpointError):
    """No local model is configured or reachable."""

    def __init__(self, why: str, **details: Any) -> None:
        super().__init__(why if why.startswith("Model endpoint ") else endpoint_message(why), **details)


class ModelBudgetExceeded(Exception):
    """The phase's call budget is spent."""


@dataclass
class Reply:
    text: str | None  # None: the call failed (infrastructure, context overflow, budget)
    prompt_sha256: str
    calls: int  # backend calls this request used (retries included)
    tokens_in: int = 0
    tokens_out: int = 0
    seconds: float = 0.0
    error: str | None = None
    records: list[str] = field(default_factory=list)


def calls_logged(log: Path) -> int:
    if not log.is_file():
        return 0
    return sum(1 for line in log.read_text(encoding="utf-8").splitlines() if line.strip())


LOCK_REPORT_S = 30.0  # how often a wait on a held model lock says what it is waiting for


def _alive(pid: int) -> bool:
    """Whether a process with this id exists. On Windows ``os.kill(pid, 0)`` is not a harmless probe, so ask the
    kernel for the process's exit code instead."""
    if sys.platform == "win32":
        import ctypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.OpenProcess.restype = ctypes.c_void_p
        handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return ctypes.get_last_error() == 5  # access denied: it exists
        code = ctypes.c_ulong()
        ok = kernel32.GetExitCodeProcess(ctypes.c_void_p(handle), ctypes.byref(code))
        kernel32.CloseHandle(ctypes.c_void_p(handle))
        return not ok or code.value == 259  # STILL_ACTIVE
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


class _Lock:
    def __init__(self, path: Path, wait_s: float = 3600.0) -> None:
        self.path, self.wait_s = path, wait_s

    def _holder(self) -> tuple[str, bool]:
        """(what the lock file says, whether its owner is gone)."""
        try:
            text = self.path.read_text(encoding="utf-8").strip()
            age = time.time() - self.path.stat().st_mtime
        except OSError:
            return "", False  # released meanwhile
        if text.isdigit():
            return text, not _alive(int(text))
        return text, age > 10  # killed between creating the file and writing its id

    def _clear(self, holder: str) -> None:
        """Move the dead owner's file aside, and put it back if another waiter had already replaced it."""
        aside = self.path.with_name(f"{self.path.name}.stale-{os.getpid()}")
        try:
            os.replace(self.path, aside)
            if aside.read_text(encoding="utf-8").strip() != holder:
                os.replace(aside, self.path)
                return
            aside.unlink()
        except OSError:
            return
        print(f"cleared stale model lock {self.path}: process {holder or '?'} is gone", file=sys.stderr, flush=True)

    def __enter__(self) -> "_Lock":
        self.path.parent.mkdir(parents=True, exist_ok=True)
        t0 = time.monotonic()
        report_at = t0
        while True:
            try:
                fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, str(os.getpid()).encode())
                os.close(fd)
                return self
            except (FileExistsError, PermissionError):  # PermissionError: Windows, while the file is being removed
                holder, gone = self._holder()
                if gone:
                    self._clear(holder)
                    continue
                now = time.monotonic()
                if now - t0 > self.wait_s:
                    raise ModelUnavailable(f"Model endpoint not tried: model lock {self.path} held for over "
                                           f"{self.wait_s:g} s by process {holder or '?'}") from None
                if now >= report_at:
                    print(f"waiting for model lock {self.path}, held by process {holder or '?'} "
                          f"({now - t0:.0f} s so far, gives up after {self.wait_s:g} s)", file=sys.stderr, flush=True)
                    report_at = now + LOCK_REPORT_S
                time.sleep(min(1.0, LOCK_REPORT_S))

    def __exit__(self, *exc: object) -> None:
        try:
            self.path.unlink()
        except FileNotFoundError:
            pass


class _Offline:
    """A local backend that never sends: used only when the model gate answers every call (test mode)."""

    name = "ollama"
    paid = False
    local = True
    timeout_s = 0.0
    num_ctx = 65536
    keep_alive = None

    def __init__(self, model: str, why: str) -> None:
        self.model, self.why = model, why

    def complete(self, req: Any, *, seed: int) -> Any:
        from repoforge.drafting.base import DraftingError

        raise DraftingError(f"no live model: {self.why}")

    def max_cost_usd(self, req: Any) -> float:
        return 0.0


class LocalModel:
    """A local model behind the drafting client, with a call budget and a call log."""

    def __init__(self, drafter: Any, model: str, host: str, log: Path, *, budget: int, lock: Path,
                 context_length: int | None = None) -> None:
        self.drafter, self.model, self.host, self.log = drafter, model, host, log
        self.budget, self.lock = budget, lock
        self.context_length = context_length

    @classmethod
    def from_env_file(cls, env_file: Path | None, drafts_root: Path, log: Path, *, budget: int, lock: Path) -> "LocalModel":
        """Build the client from the drafting settings (the loader reads ``env_file`` itself). In test mode (the
        model gate answers every call from recorded responses) no settings are read and nothing can be sent."""
        from repoforge.stepper import gate as _gate

        g = _gate.current()
        if g is not None and g.mode == "recorded":
            return cls.offline(drafts_root, log, budget=budget, lock=lock, why="test mode: recorded responses")
        from repoforge.drafting.backends import OllamaBackend
        from repoforge.drafting.base import DraftingError
        from repoforge.drafting.chain import Budget, Drafter
        from repoforge.drafting.redact import Redactor, redact_url
        from repoforge.drafting.settings import load_settings

        loaded = load_settings(env_file=env_file)
        s = loaded.settings
        try:
            backend = OllamaBackend(s)  # local and free; no other backend is constructed
            backend.preflight()
        except EndpointError as exc:
            raise ModelUnavailable(exc.message) from None
        except DraftingError as exc:
            raise ModelUnavailable(f"is not usable ({exc.message})") from None
        run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-p3-" + uuid.uuid4().hex[:6]
        drafter = Drafter([backend], drafts_root, run_id, seed=SEED, redactor=Redactor(s.secret_values()),
                          budget=Budget(total_usd=0.0, per_attempt_usd=0.0))
        host = redact_url(s.ollama_base_url.get_secret_value()) if s.ollama_base_url else "-"
        return cls(drafter, backend.model, host, log, budget=budget, lock=lock)

    @classmethod
    def offline(cls, drafts_root: Path, log: Path, *, budget: int, lock: Path, why: str,
                model: str | None = None) -> "LocalModel":
        """A client whose backend cannot send (the gate answers from recorded calls; sending raises)."""
        from repoforge.drafting.chain import Budget, Drafter
        from repoforge.drafting.redact import Redactor
        from repoforge.drafting.settings import default_model

        model = model or default_model()
        run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-p3-" + uuid.uuid4().hex[:6]
        drafter = Drafter([_Offline(model, why)], drafts_root, run_id, seed=SEED, redactor=Redactor({}),
                          budget=Budget(total_usd=0.0, per_attempt_usd=0.0))
        return cls(drafter, model, "-", log, budget=budget, lock=lock)

    def used(self) -> int:
        return calls_logged(self.log)

    def complete(self, system: str, prompt: str, *, stage: str, purpose: str, attempt: str,
                 max_output_tokens: int = 4096) -> Reply:
        from repoforge.drafting.base import DraftingError, DraftRequest

        prompt_sha = sha256_bytes(f"[system]\n{system}\n\n[user]\n{prompt}\n".encode())
        if self.used() + 2 > self.budget:  # a request may use 2 backend calls (one retry)
            raise ModelBudgetExceeded(f"{self.used()} of {self.budget} model calls used")
        req = DraftRequest(role=ROLE, system=system, prompt=prompt, inputs={"stage": stage, "purpose": purpose},
                           max_output_tokens=max_output_tokens, temperature=0.0)
        before = len(self.drafter.calls)
        text: str | None = None
        error: str | None = None
        with _Lock(self.lock):
            try:
                text = self.drafter.call(attempt, req).completion.text
            except EndpointError:
                raise
            except DraftingError as exc:
                error = f"{exc.code}: {exc.message}"
        new = self.drafter.calls[before:]
        reply = Reply(text=text, prompt_sha256=prompt_sha, calls=len(new), error=error)
        self.log.parent.mkdir(parents=True, exist_ok=True)
        with self.log.open("a", encoding="utf-8", newline="\n") as fh:
            for c in new:
                reply.tokens_in += c.get("tokens_in") or 0
                reply.tokens_out += c.get("tokens_out") or 0
                reply.seconds += c.get("seconds") or 0.0
                rec = f"{self.drafter.run_id}/{c['attempt']}/{c['role']}-{c['n']}.json"
                reply.records.append(rec)
                fh.write(json.dumps({
                    "at": datetime.now(UTC).isoformat(timespec="seconds"), "stage": stage, "purpose": purpose,
                    "attempt": attempt, "prompt_sha256": prompt_sha, "model": self.model, "seed": SEED,
                    "temperature": 0.0, "tokens_in": c.get("tokens_in"), "tokens_out": c.get("tokens_out"),
                    "latency_s": c.get("seconds"), "result": c.get("status"), "record": rec,
                }, sort_keys=True) + "\n")
        reply.seconds = round(reply.seconds, 3)
        return reply
