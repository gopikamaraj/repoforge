"""The only door to the model for this research run.

``install(log_dir, mode)`` makes every Ollama call in the process (proposals, the advisor, the code writer, the
promotion drafts) go through one record/replay layer:

* the settings loader is the project's own (``load_settings``), reading the one settings file (``--env-file``, else
  ``REPOFORGE_ENV_FILE``, else ``.env`` in the repository root). One server is used, the second if one is set, with
  one model. The change is made on the loaded object in memory: nothing is written to disk and no URL is printed;
* each request is logged with its response (``<log_dir>/calls.jsonl``), keyed by a hash of the whole request;
* ``mode="replay"``: answers come from the log; no server is contacted and a missing request is an error;
* ``mode="live"``: a request already in the log is answered from it too (resume);
* an endpoint that is missing or unreachable at the first live request stops the run (``EndpointError``);
* an infrastructure error later (HTTP 52x, a broken stream) is never a model answer: wait 10 minutes and retry, for
  at most 30 minutes, then ``EndpointDown``.
"""

from __future__ import annotations

import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from repoforge.drafting import backends as B
from repoforge.drafting import http
from repoforge.drafting import settings as S
from repoforge.drafting.base import Completion, EndpointError
from repoforge.irloop import common as K

MODEL = "gemma4:31b"
SEED = 20261201
NUM_CTX = 49152
WAIT_S, GIVE_UP_S = 600, 1800


class NotInLog(RuntimeError):
    pass


class EndpointDown(EndpointError):
    pass


_STATE: dict[str, Any] = {}


def _key(req: Any, seed: int) -> tuple[str, dict[str, Any]]:
    body = {"system": req.system, "prompt": req.prompt, "schema": req.json_schema(), "temperature": req.temperature,
            "seed": seed + req.candidate, "max_output_tokens": req.max_output_tokens}
    return K.sha(json.dumps(body, sort_keys=True, default=str)), body


def _load(path: Path) -> dict[str, dict[str, Any]]:
    out = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                if r.get("response") is not None:
                    out[r["sha"]] = r
    return out


def _append(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(row, sort_keys=True, ensure_ascii=False, default=str) + "\n")


def _complete(self: Any, req: Any, *, seed: int) -> Completion:
    log_dir, mode = _STATE["log_dir"], _STATE["mode"]
    path = log_dir / "calls.jsonl"
    sha, body = _key(req, seed)
    hit = _load(path).get(sha)
    if hit is not None:
        r = hit["response"]
        _STATE["replayed"] += 1
        return Completion(text=r["text"], backend="ollama", model_requested=hit["model"], model_reported=hit["model"],
                          model_digest=r.get("digest"), tokens_in=r.get("tokens_in"), tokens_out=r.get("tokens_out"),
                          seconds=r.get("seconds") or 0.0, options={}, meta={"replayed": True, "server": "log",
                                                                              "done_reason": r.get("done_reason")})
    if mode == "replay":
        raise NotInLog(f"no logged answer for request {sha[:12]} (role {req.role})")
    if not _STATE.get("checked"):
        self.preflight()
        _STATE["checked"] = True
    waited = 0
    while True:
        try:
            comp = self._complete_on("primary", req, seed=seed)
            break
        except http.InfraError as exc:
            _append(log_dir / "infra.jsonl", {"at": datetime.now(UTC).isoformat(timespec="seconds"), "sha": sha,
                                              "role": req.role, "error": _STATE["redact"](str(exc))[:300]})
            if waited >= GIVE_UP_S:
                raise EndpointDown.because(f"was unreachable for {waited // 60} minutes") from None
            print(f"infrastructure error; waiting {WAIT_S // 60} minutes", flush=True)
            time.sleep(WAIT_S)
            waited += WAIT_S
    comp.meta["server"] = "primary"
    _append(path, {"sha": sha, "at": datetime.now(UTC).isoformat(timespec="seconds"), "role": req.role,
                   "model": comp.model_reported or MODEL, "request": body,
                   "response": {"text": comp.text, "tokens_in": comp.tokens_in, "tokens_out": comp.tokens_out,
                                "seconds": comp.seconds, "digest": comp.model_digest,
                                "done_reason": comp.meta.get("done_reason"),
                                "cap_hit": (comp.tokens_out or 0) >= req.max_output_tokens
                                or comp.meta.get("done_reason") == "length"}})
    _STATE["live"] += 1
    return comp


def env_file() -> Path:
    return S.env_file_path()


def install(log_dir: Path, mode: str = "live") -> dict[str, Any]:
    """Route every Ollama call of this process through the log in ``log_dir``. Returns the counters."""
    if mode not in ("live", "replay"):
        raise ValueError("mode must be live or replay")
    first = not _STATE
    _STATE.update(log_dir=Path(log_dir), mode=mode, live=0, replayed=0)
    if not first:
        return _STATE
    original = S.load_settings
    preflight = B.OllamaBackend.preflight

    def checked_preflight(self: Any) -> None:
        if _STATE["mode"] != "replay":  # a replay contacts no server
            preflight(self)

    def load_settings(cli: dict[str, Any] | None = None, env_file: Path | None = None) -> Any:  # noqa: A002
        from pydantic import SecretStr

        if _STATE["mode"] == "replay":
            update = {"ollama_base_url": SecretStr("http://replay.invalid"), "ollama_base_url2": None}
            loaded = original(cli, env_file=Path(os.devnull))
        else:
            loaded = original(cli, env_file=globals()["env_file"]())
            s = loaded.settings
            update = {"ollama_base_url2": None}
            if s.ollama_base_url2 is not None:
                update.update(ollama_base_url=s.ollama_base_url2,
                              ollama_cf_access_client_id=s.ollama_cf_access_client_id2,
                              ollama_cf_access_client_secret=s.ollama_cf_access_client_secret2)
        update.update(repoforge_ollama_model=MODEL, repoforge_ollama_model2=MODEL, repoforge_local_code_model=None,
                      repoforge_ollama_num_ctx=NUM_CTX, repoforge_ollama_think=False,
                      repoforge_ollama_max_call_s=3600.0, repoforge_ollama_timeout_s=900.0)
        new = loaded.settings.model_copy(update=update)
        from repoforge.drafting.redact import Redactor

        _STATE["redact"] = Redactor({**loaded.settings.secret_values(), **new.secret_values()}).redact \
            if hasattr(Redactor, "redact") else (lambda t: "[redacted]")
        return S.LoadedSettings(settings=new, env_file=loaded.env_file, env_file_found=loaded.env_file_found,
                                sources=loaded.sources)

    _STATE["redact"] = lambda t: "[redacted]"
    S.load_settings = load_settings
    B.OllamaBackend.complete = _complete
    B.OllamaBackend.preflight = checked_preflight
    return _STATE


def ask(*, role: str, system: str, prompt: str, schema: Any, max_tokens: int, temperature: float = 0.0,
        seed: int = SEED) -> Completion:
    """One schema-constrained request (``install`` first)."""
    from dataclasses import dataclass

    from repoforge.drafting.base import DraftRequest

    @dataclass(frozen=True)
    class SchemaRequest(DraftRequest):
        schema: Any = None

        def json_schema(self) -> Any:
            return self.schema

    backend = _STATE.get("backend")
    if backend is None or _STATE.get("backend_mode") != _STATE["mode"]:
        backend = _STATE["backend"] = B.OllamaBackend(S.load_settings().settings)
        _STATE["backend_mode"] = _STATE["mode"]
    req = SchemaRequest(role=role, system=system, prompt=prompt, inputs={}, max_output_tokens=max_tokens,
                        temperature=temperature, think=False, schema=schema)
    return backend.complete(req, seed=seed)
