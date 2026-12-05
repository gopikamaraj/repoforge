"""A debug session on disk: ``.repoforge/sessions/<sid>/`` (git-ignored with the rest of ``.repoforge/``).

* ``session.json``: what the session is (flow, start source, parent when forked, options, breakpoints).
* ``state/<sha256>.json``: every state value ever checkpointed, stored once by the hash of its JSON (key order kept).
* ``checkpoints/<nnn>-<step>/manifest.json``: after step n, each state key -> the hash of its value, plus the
  step's result and the next step. ``checkpoints/000-start`` is the initial state. Any step can be re-run from the
  checkpoint before it, by this process or a new one.
* ``events.jsonl``: trace events for the session, written with the trace library (one run per session), so the
  trace tool's viewers work on it. Artefacts go to the shared ``.repoforge/sessions/_artifacts``.
* ``calls/<id>.json``: the model gate's calls (prompt, parameters, decision, response).
* ``logs/<n>-<step>.log``: what the step printed (live tail).

Values are redacted (tunnel URLs, tokens, keys) before they are hashed and written, like trace events.
"""

from __future__ import annotations

import json
import re
import shutil
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from repoforge.stepper import codec

DEFAULT_ROOT = Path(".repoforge") / "sessions"
_SID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,80}$")


def sessions_root(root: Path | str | None = None) -> Path:
    return Path(root) if root is not None else DEFAULT_ROOT


def new_sid(flow: str) -> str:
    return f"{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}-{flow}-{uuid.uuid4().hex[:6]}"


def valid_sid(sid: str) -> bool:
    return bool(_SID.match(sid)) and not sid.startswith("_")


class SessionStore:
    def __init__(self, sid: str, root: Path | str | None = None) -> None:
        if not valid_sid(sid):
            raise ValueError(f"bad session id {sid!r}")
        self.sid = sid
        self.root = sessions_root(root)
        self.dir = self.root / sid
        self.state_dir = self.dir / "state"
        self.cp_dir = self.dir / "checkpoints"
        self.log_dir = self.dir / "logs"
        for d in (self.state_dir, self.cp_dir, self.log_dir):
            d.mkdir(parents=True, exist_ok=True)
        self.redactions = 0
        self._writer: Any = None

    # -- meta ---------------------------------------------------------------------------------

    def meta(self) -> dict[str, Any]:
        p = self.dir / "session.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}

    def write_meta(self, meta: dict[str, Any]) -> None:
        tmp = self.dir / "session.json.tmp"
        tmp.write_text(json.dumps(meta, indent=1, sort_keys=True, ensure_ascii=False, default=str) + "\n",
                       encoding="utf-8", newline="\n")
        tmp.replace(self.dir / "session.json")

    # -- values -------------------------------------------------------------------------------

    def put(self, value: Any) -> str:
        from repoforge.trace.redact import redact_obj

        encoded = codec.encode(value)
        clean, n = redact_obj(encoded)
        self.redactions += n
        # key order is kept: a value read back must be the same value (a prompt renders a dict in its own order)
        data = (json.dumps(clean, sort_keys=False, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
        sha = codec.digest(data)
        p = self.state_dir / f"{sha}.json"
        if not p.is_file():
            tmp = p.with_suffix(".tmp")
            tmp.write_bytes(data)
            tmp.replace(p)
        return sha

    def get_raw(self, sha: str) -> Any:
        if not re.fullmatch(r"[0-9a-f]{64}", sha):
            raise ValueError("bad value hash")
        return json.loads((self.state_dir / f"{sha}.json").read_text(encoding="utf-8"))

    def get(self, sha: str) -> Any:
        return codec.decode(self.get_raw(sha))

    # -- checkpoints --------------------------------------------------------------------------

    def checkpoint(self, ex: Any, state: dict[str, Any], position: str | None,
                   extra: dict[str, Any] | None = None) -> str:
        keys: dict[str, str] = {}
        not_stored: dict[str, str] = {}
        for k, v in state.items():
            try:
                keys[k] = self.put(v)
            except (codec.CodecError, TypeError, ValueError) as exc:
                not_stored[k] = str(exc)[:300]
        flow = (extra or {}).get("flow")
        name = f"{ex.n:03d}-{flow}.{ex.step}" if (extra or {}).get("nested") else f"{ex.n:03d}-{ex.step}"
        d = self.cp_dir / name
        d.mkdir(parents=True, exist_ok=True)
        manifest = {"n": ex.n, "step": ex.step, "next": position, "keys": keys, "not_stored": not_stored,
                    "result": {"status": ex.status, "reason_code": ex.reason_code, "reason_text": ex.reason_text,
                               "metrics": ex.metrics, "seconds": ex.seconds, "started": ex.started,
                               "model_seconds": ex.model_seconds, "error_trace": ex.error_trace},
                    "written": datetime.now(UTC).isoformat(timespec="seconds")}
        if extra:
            manifest.update({k: v for k, v in extra.items() if v is not None})
            manifest["rerun"] = {"from": extra.get("from"),
                                 "cli": f"repoforge sessions rerun {self.sid} {name}",
                                 "api": {"POST": "/api/debug/from-here", "sid": self.sid, "checkpoint": name}}
        self._write_json(d / "manifest.json", manifest)
        return name

    def snapshot(self, n: int, label: str, state: dict[str, Any], position: str | None,
                 extra: dict[str, Any] | None = None) -> str:
        """A checkpoint that is not a step's result: a nested flow's initial state (``<n>-<flow>.start``)."""
        keys, not_stored = {}, {}
        for k, v in state.items():
            try:
                keys[k] = self.put(v)
            except (codec.CodecError, TypeError, ValueError) as exc:
                not_stored[k] = str(exc)[:300]
        name = f"{n:03d}-{label}"
        d = self.cp_dir / name
        d.mkdir(parents=True, exist_ok=True)
        self._write_json(d / "manifest.json", {"n": n, "step": None, "label": label, "next": position, "keys": keys,
                                               "not_stored": not_stored, "result": None, **(extra or {}),
                                               "written": datetime.now(UTC).isoformat(timespec="seconds")})
        return name

    # -- capture --------------------------------------------------------------------------------

    def write_capture(self, name: str, tree: dict[str, Any]) -> None:
        d = self.dir / "capture"
        d.mkdir(parents=True, exist_ok=True)
        self._write_json(d / f"{name}.json", tree)

    def capture(self, name: str) -> dict[str, Any] | None:
        if not re.fullmatch(r"\d{3,7}-[A-Za-z0-9_.-]+|session", name):
            raise ValueError("bad capture name")
        p = self.dir / "capture" / f"{name}.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None

    def initial(self, state: dict[str, Any], first: str) -> str:
        keys, not_stored = {}, {}
        for k, v in state.items():
            try:
                keys[k] = self.put(v)
            except (codec.CodecError, TypeError, ValueError) as exc:
                not_stored[k] = str(exc)[:300]
        d = self.cp_dir / "000-start"
        d.mkdir(parents=True, exist_ok=True)
        self._write_json(d / "manifest.json", {"n": 0, "step": None, "next": first, "keys": keys,
                                               "not_stored": not_stored, "result": None,
                                               "written": datetime.now(UTC).isoformat(timespec="seconds")})
        return "000-start"

    def checkpoints(self) -> list[dict[str, Any]]:
        out = []
        for d in self.cp_dir.iterdir() if self.cp_dir.is_dir() else []:
            m = d / "manifest.json"
            if m.is_file():
                out.append({"name": d.name, **json.loads(m.read_text(encoding="utf-8"))})
        return sorted(out, key=lambda c: (int(c.get("n") or 0), c["name"]))

    def manifest(self, name: str) -> dict[str, Any]:
        if not re.fullmatch(r"\d{3,7}-[A-Za-z0-9_.-]+", name):
            raise ValueError("bad checkpoint name")
        return json.loads((self.cp_dir / name / "manifest.json").read_text(encoding="utf-8"))

    def load_state(self, name: str) -> dict[str, Any]:
        m = self.manifest(name)
        return {k: self.get(sha) for k, sha in m["keys"].items()}

    def drop_after(self, n: int) -> None:
        """Forget checkpoints after step n (a re-run replaces them; the values stay in state/)."""
        for d in list(self.cp_dir.iterdir()):
            head = d.name.split("-", 1)[0]
            if head.isdigit() and int(head) > n:
                shutil.rmtree(d, ignore_errors=True)

    # -- logs and events ----------------------------------------------------------------------

    def log_path(self, n: int, step: str) -> Path:
        return self.log_dir / f"{n:03d}-{step}.log"

    def writer(self) -> Any:
        """The trace writer for this session: ``<sessions>/<sid>/events.jsonl``, artefacts shared."""
        if self._writer is None:
            from repoforge.trace.store import Writer

            self._writer = Writer(self.sid, self.root)
            if self._writer.path.is_file():  # reopened in a new process: continue the id sequence
                self._writer._seq = sum(1 for _ in self._writer.path.open(encoding="utf-8"))
        return self._writer

    def events(self, limit: int = 4000) -> list[dict[str, Any]]:
        p = self.dir / "events.jsonl"
        if not p.is_file():
            return []
        lines = p.read_text(encoding="utf-8").splitlines()
        return [json.loads(x) for x in lines[-limit:] if x.strip()]

    @staticmethod
    def _write_json(path: Path, data: Any) -> None:
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=1, sort_keys=True, ensure_ascii=False, default=str) + "\n",
                       encoding="utf-8", newline="\n")
        tmp.replace(path)


def list_sessions(root: Path | str | None = None) -> list[dict[str, Any]]:
    r = sessions_root(root)
    out = []
    for d in sorted(r.iterdir(), reverse=True) if r.is_dir() else []:
        m = d / "session.json"
        if d.is_dir() and valid_sid(d.name) and m.is_file():
            out.append(json.loads(m.read_text(encoding="utf-8")))
    return out
