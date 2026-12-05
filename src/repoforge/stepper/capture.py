"""Complete capture: what every step and sub-step of a run got, decided, called, ran and produced.

On by default for every run (``REPOFORGE_CAPTURE=0`` turns it off, for tests that need that). Each run is a session
(``repoforge.stepper.entry``); while one of its steps runs, a **node** is current (a context variable, plus a
process-wide fallback in batch runs so worker threads are seen too). Everything below attaches to the current node:

* **files**: an audit hook (``sys.addaudithook``) sees every ``open``. A file opened for reading is hashed at once
  and its content stored by hash (deduplicated, compressed); a file opened for writing is hashed when the node
  ends. Code (``src/``, ``scripts/`` ``.py``), the virtualenv, caches, ``.git`` internals and the session store are
  left out. A secret-named file (``.env``, keys, credentials) is recorded by name only and never read here.
  Content outside the workspace folder and the temp folder is hashed but not stored.
* **commands**: ``subprocess.Popen`` is replaced by a subclass that records the command line, working directory,
  the names (never values) of environment overrides, stdin hash, exit code, duration, stdout and stderr (stored
  compressed, redacted) and, for ``docker``, the image id. ``subprocess.run`` and friends all go through it.
* **model calls**: the drafter reports every call record (prompt, parameters, response, parse result, status).
  Checks the step applies to an answer arrive through ``gate.substep`` and are attached to the same node.
* **decisions**: :func:`decision` records the candidates a step considered and why each was kept or rejected.
* **sub-steps**: :func:`substep` opens a child node (rounds, runs, per-case work).

Outside a capture every function here does nothing and returns at once, so instrumented code behaves as before.
Stored text is redacted (tunnel URLs, tokens, keys) with the trace library's redaction before it is written.
"""

from __future__ import annotations

import contextlib
import contextvars
import hashlib
import inspect
import json
import os
import platform
import re
import stat
import subprocess
import sys
import tempfile
import threading
import time
import zlib
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ENV = "REPOFORGE_CAPTURE"
REPO_ROOT = Path(__file__).resolve().parents[3]
MAX_STORE = 64 * 1024 * 1024  # a file or output larger than this is hashed, not stored
INLINE = 1500  # longer strings and JSON values are stored as blobs and referenced by hash

_node: contextvars.ContextVar["Node | None"] = contextvars.ContextVar("repoforge_capture_node", default=None)
_batch: dict[str, Any] = {"node": None, "thread": None}  # batch runs: the innermost node, for other threads
_tls = threading.local()  # .busy: capture's own file and process work is not recorded


def wanted() -> bool:
    return os.environ.get(ENV, "1").strip().lower() not in ("0", "false", "no", "off")


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def _norm(p: str) -> str:
    return os.path.normcase(os.path.abspath(p))


# -- the content store ------------------------------------------------------------------------------------------

class Blobs:
    """``<sessions>/_blobs/<aa>/<sha256>.z``: content by the hash of its original bytes, zlib-compressed. Text that
    holds a secret-like value is stored redacted (the reference says how many values were replaced)."""

    def __init__(self, sessions_root: Path) -> None:
        self.root = Path(sessions_root) / "_blobs"

    def path(self, sha: str) -> Path:
        return self.root / sha[:2] / f"{sha}.z"

    def put(self, data: bytes, *, store: bool = True) -> dict[str, Any]:
        sha = hashlib.sha256(data).hexdigest()
        ref: dict[str, Any] = {"sha": sha, "size": len(data)}
        if not store or len(data) > MAX_STORE:
            ref["stored"] = False
            return ref
        p = self.path(sha)
        if not p.is_file():
            body = data
            try:
                text = data.decode("utf-8")
            except UnicodeDecodeError:
                text = None
            if text is not None:
                from repoforge.trace.redact import redact_text

                clean, n = redact_text(text)
                if n:
                    body = clean.encode("utf-8")
                    ref["redacted"] = n
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_name(f"{p.name}.{os.getpid()}.{threading.get_ident()}.tmp")
            tmp.write_bytes(zlib.compress(body, 6))
            # Phase 5: threads that store the same output at once race here; on Windows the losing os.replace fails
            # (access denied) while the winner's file is open. The blob is content-addressed, so the winner's file is
            # the same content: drop the loser's copy. Before this, the error left the command with no output.
            for attempt in range(20):
                try:
                    os.replace(tmp, p)
                    break
                except PermissionError:
                    if p.is_file():
                        tmp.unlink(missing_ok=True)
                        break
                    time.sleep(0.05 * (attempt + 1))
            else:
                tmp.unlink(missing_ok=True)
                raise OSError(f"could not store blob {sha}")
        return ref

    def get(self, sha: str) -> bytes | None:
        if not re.fullmatch(r"[0-9a-f]{64}", sha):
            raise ValueError("bad blob hash")
        p = self.path(sha)
        return zlib.decompress(p.read_bytes()) if p.is_file() else None


# -- nodes ------------------------------------------------------------------------------------------------------

class Node:
    """One step or sub-step: inputs, outputs, decisions, commands, model calls, files, children, status, timing."""

    def __init__(self, cap: "Capture", kind: str, name: str, parent: "Node | None" = None) -> None:
        self.cap, self.kind, self.name, self.parent = cap, kind, name, parent
        self.started, self._t0 = now(), time.monotonic()
        self.seconds: float | None = None
        self.status, self.reason_code, self.reason_text = "pass", None, None
        self.metrics: dict[str, Any] = {}
        self.inputs: dict[str, Any] = {}
        self.outputs: dict[str, Any] = {}
        self.events: list[Any] = []  # dict records and child Nodes, in order
        self.reads: dict[str, dict[str, Any]] = {}
        self.writes: dict[str, dict[str, Any] | None] = {}
        self.created: set[str] = set()  # written files that did not exist before this node wrote them
        self.versions: dict[str, list[dict[str, Any]]] = {}  # earlier contents of a file written more than once
        self.lock = threading.Lock()
        self.closed = False

    # recording
    def input(self, name: str, value: Any) -> None:
        self.inputs[name] = self.cap.value(value)

    def output(self, name: str, value: Any) -> None:
        self.outputs[name] = self.cap.value(value)

    def set(self, status: str, reason_code: str | None = None, reason_text: str | None = None) -> None:
        self.status, self.reason_code, self.reason_text = status, reason_code, (reason_text or None)

    def fail(self, reason_code: str | None = None, reason_text: str | None = None) -> None:
        self.set("fail", reason_code, reason_text)

    def add(self, rec: Any) -> None:
        with self.lock:
            self.events.append(rec)

    def close(self) -> None:
        if self.closed:
            return
        self.closed = True
        self.seconds = round(time.monotonic() - self._t0, 3)
        for p in list(self.writes):
            ref = self.cap.file_ref(p, fresh=True)
            if ref is None and self.writes[p]:  # written, handed to a command, then deleted: keep what it held
                ref = {**self.writes[p], "deleted": True}
            self.writes[p] = ref

    def snapshot_writes(self) -> None:
        """Hash the files written so far (before a command reads them; a temp file may be gone by the end)."""
        for p, ref in list(self.writes.items()):
            if ref is None:
                self.writes[p] = self.cap.file_ref(p, fresh=True)

    def to_json(self) -> dict[str, Any]:
        from repoforge.trace.redact import redact_obj

        ev = []
        for e in list(self.events):
            ev.append(e.to_json() if isinstance(e, Node) else e)
        d = {"kind": self.kind, "name": self.name, "started": self.started, "seconds": self.seconds,
             "status": self.status, "reason_code": self.reason_code, "reason_text": self.reason_text,
             "metrics": self.metrics, "inputs": self.inputs, "outputs": self.outputs,
             "reads": [{"path": self.cap.rel(p), **r} for p, r in sorted(self.reads.items())],
             "writes": [{"path": self.cap.rel(p), **(r or {"deleted": True}),
                         **({"created": True} if p in self.created else {}),
                         **({"earlier_versions": [v for v in self.versions[p] if v.get("sha") != (r or {}).get("sha")]}
                            if self.versions.get(p) else {})}
                        for p, r in sorted(self.writes.items())],
             "events": ev}
        return redact_obj(d)[0]


class _Null:
    """What :func:`substep` yields outside a capture: accepts anything, records nothing."""

    metrics: dict[str, Any] = {}

    def __getattr__(self, _name: str) -> Any:
        return lambda *a, **k: None


NULL = _Null()


def current() -> Node | None:
    n = _node.get()
    if n is not None:
        return n
    b = _batch["node"]
    return b if b is not None and not getattr(_tls, "busy", False) else None


def active() -> bool:
    return current() is not None


# -- one capture per session --------------------------------------------------------------------------------------

_SKIP_PARTS = ("__pycache__", f"{os.sep}.git{os.sep}", f"{os.sep}.venv{os.sep}", f"{os.sep}site-packages{os.sep}",
               f"{os.sep}.repoforge{os.sep}", f"{os.sep}.pytest_cache{os.sep}", f"{os.sep}node_modules{os.sep}")


_SESSION_INTERNAL = {"state", "checkpoints", "capture", "logs", "calls"}


class Capture:
    def __init__(self, sessions_root: Path, sid: str, *, protect: bool = False) -> None:
        self.sid = sid
        # protect: a re-run from a checkpoint must not change the workspace. Before a file under the workspace
        # folder is first opened for writing, its bytes (or its absence) are kept; restore() puts them back.
        self.protect = protect
        self.backups: dict[str, bytes | None] = {}
        self.sessions_root = Path(sessions_root)
        self.blobs = Blobs(self.sessions_root)
        self._files: dict[tuple[str, int, int], dict[str, Any]] = {}
        self.models: dict[str, Any] = {}
        self.tools: dict[str, str | None] = {}
        self.counts = {"reads": 0, "writes": 0, "commands": 0, "model_calls": 0, "decisions": 0, "substeps": 0}
        root = _norm(str(REPO_ROOT))
        # each root in both spellings Windows may use (8.3 short names such as <USER>, and the long name)
        # (no trailing separator: at a drive root, "c:\" plus a separator would never match anything)
        self._store_roots = [_norm(str(REPO_ROOT.parent)).rstrip(os.sep)] + sorted(
            {_norm(x).rstrip(os.sep) for t in (tempfile.gettempdir(),) for x in (t, os.path.realpath(t))})
        self._code_roots = [os.path.join(root, "src") + os.sep, os.path.join(root, "scripts") + os.sep,
                            os.path.join(root, "tests") + os.sep]
        self._skip_roots = sorted({_norm(x) + os.sep for x in (sys.prefix, sys.base_prefix, sys.exec_prefix)})
        self._sessions = _norm(str(self.sessions_root)) + os.sep

    # values
    def value(self, v: Any) -> Any:
        if v is None or isinstance(v, (bool, int, float)):
            return v
        if isinstance(v, bytes):
            return {"$blob": self.blobs.put(v)}
        if isinstance(v, Path):
            ref = self.file_ref(str(v)) if v.is_file() else None
            return {"$path": self.rel(str(v)), **({"file": ref} if ref else {})}
        if isinstance(v, str):
            return v if len(v) <= INLINE else {"$blob": self.blobs.put(v.encode("utf-8"))}
        try:
            from repoforge.stepper import codec

            enc = codec.encode(v)
        except Exception:  # noqa: BLE001 - not storable: its repr
            enc = repr(v)[:INLINE]
        text = json.dumps(enc, sort_keys=True, ensure_ascii=False, default=str)
        return enc if len(text) <= INLINE else {"$blob": self.blobs.put(text.encode("utf-8")), "$json": True}

    def rel(self, p: str) -> str:
        try:
            return Path(p).resolve().relative_to(REPO_ROOT).as_posix()
        except (ValueError, OSError):
            return Path(p).as_posix()

    # files
    def skip(self, ap: str) -> bool:
        n = _norm(ap)
        if n.startswith(self._sessions):  # a session's own records are not inputs; its output folders are
            parts = n[len(self._sessions):].split(os.sep)
            return parts[0].startswith("_") or len(parts) < 3 or parts[1] in _SESSION_INTERNAL
        if any(n.startswith(r) for r in self._skip_roots) or any(s in n for s in _SKIP_PARTS):
            return True
        if n.endswith((".pyc", ".pyd", ".dll", ".so")):
            return True
        if n.endswith(".py") and any(n.startswith(r) for r in self._code_roots):
            return True  # code: its identity is the git commit (environment)
        return n.startswith(("\\\\.\\", "nul", "con")) or "/dev/" in ap

    def file_ref(self, path: str, *, fresh: bool = False) -> dict[str, Any] | None:
        from repoforge.trace.redact import secret_named

        if secret_named(path):
            return {"secret": True}
        try:
            st = os.stat(path)
        except OSError:
            return None
        if not os.path.isfile(path):
            return {"dir": True} if os.path.isdir(path) else None
        key = (_norm(path), st.st_mtime_ns, st.st_size)
        if not fresh and key in self._files:
            return self._files[key]
        n = key[0]
        store = any(n.startswith(r) for r in self._store_roots)
        prev = getattr(_tls, "busy", False)
        _tls.busy = True
        try:
            if st.st_size > MAX_STORE:
                h = hashlib.sha256()
                with open(path, "rb") as fh:
                    for chunk in iter(lambda: fh.read(1 << 20), b""):
                        h.update(chunk)
                ref: dict[str, Any] = {"sha": h.hexdigest(), "size": st.st_size, "stored": False}
            else:
                with open(path, "rb") as fh:
                    data = fh.read()
                ref = self.blobs.put(data, store=store)
                if not store:
                    ref["outside"] = True
        except OSError:
            return None
        finally:
            _tls.busy = prev
        self._files[key] = ref
        return ref

    def on_open(self, node: Node, path: Any, mode: Any, flags: Any) -> None:
        p = os.fsdecode(path)
        ap = os.path.abspath(p)
        if self.skip(ap):
            return
        if isinstance(mode, str):
            write = any(c in mode for c in "wax+")
        else:
            write = bool(int(flags or 0) & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC))
        if write:
            if self.protect and ap not in self.backups and _norm(ap).startswith(self._store_roots[0] + os.sep):
                try:
                    with open(ap, "rb") as fh:
                        self.backups[ap] = fh.read()
                except FileNotFoundError:
                    self.backups[ap] = None
                except OSError:
                    pass
            if ap not in node.writes:
                self.counts["writes"] += 1
                if not os.path.exists(ap):
                    node.created.add(ap)
            old = node.writes.get(ap)
            if old and old.get("sha") and not any(v.get("sha") == old["sha"] for v in node.versions.get(ap, [])):
                node.versions.setdefault(ap, []).append(old)  # what an earlier command may have read
            node.writes[ap] = None  # (re)written: hashed before the next command and when the node ends
            return
        if ap in node.reads or ap in node.writes:
            return
        ref = self.file_ref(ap)
        if ref is None or ref.get("dir"):
            return
        node.reads[ap] = ref
        self.counts["reads"] += 1

    def hide(self, paths: list[str]) -> None:
        """Before a re-run from a checkpoint: move away the files the original step created, so the re-run sees
        the files as they were before that step (``unhide`` puts them back)."""
        prev = getattr(_tls, "busy", False)
        _tls.busy = True
        self.hidden: dict[str, bytes] = getattr(self, "hidden", {})
        try:
            for ap in paths:
                n = _norm(ap)
                if not any(n.startswith(r + os.sep) for r in self._store_roots) or n.startswith(self._sessions):
                    continue  # only inside the workspace folder or the temp folder, never a session's records
                if os.path.isfile(ap) and ap not in self.hidden:
                    with open(ap, "rb") as fh:
                        self.hidden[ap] = fh.read()
                    self.hidden_modes = getattr(self, "hidden_modes", {})
                    self.hidden_modes[ap] = os.stat(ap).st_mode
                    os.chmod(ap, stat.S_IWRITE | stat.S_IREAD)  # stores keep files read-only
                    os.remove(ap)
                    d = os.path.dirname(ap)
                    while d and os.path.isdir(d) and not os.listdir(d):
                        self.hidden_modes[d] = os.stat(d).st_mode
                        os.chmod(d, stat.S_IWRITE | stat.S_IREAD | stat.S_IEXEC)
                        os.rmdir(d)
                        d = os.path.dirname(d)
        finally:
            _tls.busy = prev

    def unhide(self) -> None:
        prev = getattr(_tls, "busy", False)
        _tls.busy = True
        try:
            for ap, data in list(getattr(self, "hidden", {}).items()):
                os.makedirs(os.path.dirname(ap), exist_ok=True)
                if os.path.exists(ap):  # the re-run wrote it again (and restore() left it): replace it
                    os.chmod(ap, stat.S_IWRITE | stat.S_IREAD)
                    os.remove(ap)
                with open(ap, "wb") as fh:
                    fh.write(data)
                mode = getattr(self, "hidden_modes", {}).get(ap)
                if mode is not None:
                    os.chmod(ap, mode)
            for d, mode in sorted(getattr(self, "hidden_modes", {}).items(), key=lambda kv: -len(kv[0])):
                if os.path.isdir(d):
                    os.chmod(d, mode)
            self.hidden, self.hidden_modes = {}, {}
        finally:
            _tls.busy = prev

    def put_inputs(self, reads: list[dict[str, Any]]) -> dict[str, list[str]]:
        """Before a protected re-run: every file the original step read that has changed since (or is gone) gets
        the recorded content back from the blob store, so the step runs on its own inputs; ``take_inputs`` puts
        the current files back. Only blobs whose bytes still hash to the recorded sha are used (text blobs are
        stored redacted: one that redaction changed is reported, never written)."""
        prev = getattr(_tls, "busy", False)
        _tls.busy = True
        self.inputs_saved: dict[str, tuple[bytes | None, int | None]] = getattr(self, "inputs_saved", {})
        out: dict[str, list[str]] = {"restored": [], "unavailable": []}
        try:
            for r in reads:
                ap, sha = os.path.abspath(r["path"]), r.get("sha")
                n = _norm(ap)
                if not sha or not any(n.startswith(x + os.sep) for x in self._store_roots) \
                        or n.startswith(self._sessions) or ap in self.inputs_saved \
                        or any(n.startswith(x) for x in self._code_roots):  # code: the commit is its identity
                    continue
                try:
                    with open(ap, "rb") as fh:
                        cur: bytes | None = fh.read()
                except FileNotFoundError:
                    cur = None
                except OSError:
                    continue
                if cur is not None and hashlib.sha256(cur).hexdigest() == sha:
                    continue
                data = self.blobs.get(sha) if re.fullmatch(r"[0-9a-f]{64}", sha) else None
                if data is None or hashlib.sha256(data).hexdigest() != sha:
                    out["unavailable"].append(r["path"])
                    continue
                mode = os.stat(ap).st_mode if cur is not None else None
                self.inputs_saved[ap] = (cur, mode)
                os.makedirs(os.path.dirname(ap), exist_ok=True)
                if cur is not None:
                    os.chmod(ap, stat.S_IWRITE | stat.S_IREAD)
                with open(ap, "wb") as fh:
                    fh.write(data)
                out["restored"].append(r["path"])
        finally:
            _tls.busy = prev
        return out

    def take_inputs(self) -> None:
        prev = getattr(_tls, "busy", False)
        _tls.busy = True
        try:
            for ap, (data, mode) in list(getattr(self, "inputs_saved", {}).items()):
                try:
                    if os.path.exists(ap):
                        os.chmod(ap, stat.S_IWRITE | stat.S_IREAD)
                        os.remove(ap)
                    if data is not None:
                        with open(ap, "wb") as fh:
                            fh.write(data)
                        if mode is not None:
                            os.chmod(ap, mode)
                except OSError:
                    continue
            self.inputs_saved = {}
        finally:
            _tls.busy = prev

    def restore(self) -> list[str]:
        """Put back every workspace file a protected re-run wrote (and remove the ones it created)."""
        prev = getattr(_tls, "busy", False)
        _tls.busy = True
        done = []
        try:
            for ap, data in list(self.backups.items()):
                try:
                    if data is None:
                        if os.path.isfile(ap):
                            os.chmod(ap, stat.S_IWRITE | stat.S_IREAD)
                            os.remove(ap)
                            done.append(ap)
                    else:
                        with open(ap, "rb") as fh:
                            same = fh.read() == data
                        if not same:
                            with open(ap, "wb") as fh:
                                fh.write(data)
                            done.append(ap)
                except OSError:
                    continue
            self.backups.clear()
        finally:
            _tls.busy = prev
        return done

    def on_rename(self, node: Node, src: str, dst: str) -> None:
        """A file or folder this run wrote, renamed (a staging folder moved into place): follow it."""
        a, b = os.path.abspath(src), os.path.abspath(dst)
        existed = os.path.exists(b)
        n: Node | None = node
        while n is not None:
            for p in list(n.writes):
                if p == a or p.startswith(a + os.sep):
                    q = b + p[len(a):]
                    n.writes[q] = None
                    n.writes.pop(p, None)
                    if p in n.versions:
                        n.versions[q] = n.versions.pop(p)
                    if p in n.created or not existed:
                        n.created.add(q)
                    n.created.discard(p)
            n = n.parent

    # environment
    def environment(self, entry: dict[str, Any] | None = None) -> dict[str, Any]:
        from importlib import metadata

        prev = getattr(_tls, "busy", False)
        _tls.busy = True
        try:
            env: dict[str, Any] = {"captured_at": now(), "entry": entry,
                                   "repoforge": _git_state(REPO_ROOT),
                                   "targets": {}, "python": sys.version.split()[0],
                                   "implementation": platform.python_implementation(),
                                   "platform": platform.platform(), "cwd": os.getcwd(), "pid": os.getpid()}
            ws = REPO_ROOT / "workspace"
            for d in sorted(ws.iterdir()) if ws.is_dir() else []:
                if (d / ".git").exists():
                    env["targets"][d.name] = _git(d, "rev-parse", "HEAD")
            pk = sorted(f"{x.metadata['Name']}=={x.version}" for x in metadata.distributions()
                        if x.metadata and x.metadata.get("Name"))
            env["packages"] = {"count": len(pk), "list": self.value("\n".join(pk)),
                               "key": {k: _version(k) for k in ("pydantic", "typer", "libcst", "pytest", "hypothesis",
                                                                 "pyyaml", "httpx")}}
            env["env_vars"] = {k: v for k, v in sorted(os.environ.items()) if _safe_env(k)}
            return env
        finally:
            _tls.busy = prev

    def tool_version(self, tool: str) -> str | None:
        if tool not in self.tools:
            prev = getattr(_tls, "busy", False)
            _tls.busy = True
            try:
                out = subprocess.run([tool, "--version"], capture_output=True, text=True, timeout=30, check=False)
                self.tools[tool] = (out.stdout or out.stderr).strip()[:200] or None
            except (OSError, subprocess.SubprocessError):
                self.tools[tool] = None
            finally:
                _tls.busy = prev
        return self.tools[tool]

    def image_id(self, ref: str) -> str | None:
        prev = getattr(_tls, "busy", False)
        _tls.busy = True
        try:
            out = subprocess.run(["docker", "image", "inspect", "--format", "{{.Id}}", ref], capture_output=True,
                                 text=True, timeout=60, check=False)
            return out.stdout.strip() or None if out.returncode == 0 else None
        except (OSError, subprocess.SubprocessError):
            return None
        finally:
            _tls.busy = prev

    # commands
    def command_start(self, node: Node, args: Any, kw: dict[str, Any]) -> dict[str, Any]:
        from repoforge.trace.redact import redact_text

        argv = [os.fsdecode(a) for a in args] if isinstance(args, (list, tuple)) else [os.fsdecode(args)]
        argv = [redact_text(a)[0] for a in argv]
        env = kw.get("env")
        overrides = sorted(k for k, v in env.items() if os.environ.get(k) != v) if isinstance(env, dict) else None

        def mode(x: Any) -> str:
            return {None: "inherited", subprocess.PIPE: "pipe", subprocess.DEVNULL: "devnull",
                    subprocess.STDOUT: "stdout"}.get(x, "file") if not hasattr(x, "write") else "file"

        rec = {"type": "command", "argv": argv, "cwd": self.rel(str(kw.get("cwd"))) if kw.get("cwd") else
               self.rel(os.getcwd()), "env_overrides": overrides, "started": now(), "_t0": time.monotonic(),
               "stdout_mode": mode(kw.get("stdout") if not kw.get("capture_output") else subprocess.PIPE),
               "stderr_mode": mode(kw.get("stderr") if not kw.get("capture_output") else subprocess.PIPE),
               "exit_code": None, "seconds": None}
        self.counts["commands"] += 1
        n: Node | None = node
        while n is not None:  # the command may read what this step wrote: hash it now
            n.snapshot_writes()
            n = n.parent
        node.add(rec)
        return rec

    def command_end(self, rec: dict[str, Any], *, rc: int | None = None, out: Any = None, err: Any = None,
                    error: str | None = None, timed_out: bool = False, inp: Any = None) -> None:
        if rc is not None and rec.get("exit_code") is None:
            rec["exit_code"] = rc
            rec["seconds"] = round(time.monotonic() - rec.pop("_t0", time.monotonic()), 3)
            self._tool_facts(rec)
        if error:
            rec["error"], rec["seconds"] = error, round(time.monotonic() - rec.pop("_t0", time.monotonic()), 3)
        if timed_out:
            rec["timed_out"] = True
        for k, v in (("stdout", out), ("stderr", err), ("stdin", inp)):
            if v is not None and k not in rec:
                data = v if isinstance(v, bytes) else str(v).encode("utf-8", "replace")
                rec[k] = self.blobs.put(data)

    def _tool_facts(self, rec: dict[str, Any]) -> None:
        exe = Path(rec["argv"][0]).name.lower().removesuffix(".exe") if rec["argv"] else ""
        if exe in ("docker", "harbor", "git", "uv"):
            rec["tool_version"] = self.tool_version(exe)
        if exe == "docker":
            img = _docker_image(rec["argv"])
            if img:
                rec["image"] = img
                rec["image_id"] = self.image_id(img)

    # model calls
    def model_call(self, node: Node, record: dict[str, Any], prompt_text: str) -> None:
        self.counts["model_calls"] += 1
        model = record.get("model_reported") or record.get("model_requested")
        if model:
            self.models.setdefault(str(model), record.get("model_digest"))
        rec = {"type": "model_call", "attempt": record.get("attempt_id"), "role": record.get("role"),
               "n": record.get("n"), "status": record.get("status"), "backend": record.get("backend"),
               "model": model, "model_digest": record.get("model_digest"), "prompt_sha256": record.get("prompt_sha256"),
               "prompt": self.blobs.put(prompt_text.encode("utf-8")),
               "response": self.blobs.put(record["raw_response"].encode("utf-8"))
               if isinstance(record.get("raw_response"), str) else None,
               "params": {"temperature": record.get("temperature"), "seed": record.get("seed"),
                          "candidate": record.get("candidate"), "options": record.get("options"),
                          "timeout_s": record.get("timeout_s")},
               "parse": "ok" if record.get("status") == "ok" else
                        ("failed: " + str(record.get("error"))[:600] if record.get("status") == "invalid_output"
                         else None),
               "error": str(record.get("error"))[:600] if record.get("error") else None,
               "tokens_in": record.get("tokens_in"), "tokens_out": record.get("tokens_out"),
               "seconds": record.get("seconds"), "at": now(), "checks": []}
        basis = str(record.get("cost_basis") or "")
        # who answered: the backend (sent), or the gate / a replay from a recorded call (not sent)
        rec["sent"] = not basis.startswith(("not sent", "replayed")) and not str(rec["backend"]).startswith("replay:")
        rec["cost_basis"] = basis or None
        if record.get("context"):
            rec["context"] = record["context"]
        node.add(rec)


# -- process-wide hooks (installed once; inert outside a capture) --------------------------------------------------

_INSTALLED = False
_ORIG_POPEN = subprocess.Popen


def _audit(event: str, args: tuple[Any, ...]) -> None:
    if event in ("os.rename", "os.replace"):
        node = current()
        if node is not None and not getattr(_tls, "busy", False) and not node.closed:
            _tls.busy = True
            try:
                node.cap.on_rename(node, os.fsdecode(args[0]), os.fsdecode(args[1]))
            except Exception:  # noqa: BLE001
                pass
            finally:
                _tls.busy = False
        return
    if event != "open":
        return
    node = current()
    if node is None or getattr(_tls, "busy", False) or node.closed:
        return
    path = args[0] if args else None
    if path is None or isinstance(path, int):
        return
    _tls.busy = True
    try:
        node.cap.on_open(node, path, args[1] if len(args) > 1 else None, args[2] if len(args) > 2 else 0)
    except Exception:  # noqa: BLE001 - capture must never break the code it watches
        pass
    finally:
        _tls.busy = False


class _TeeStream:
    """A child's pipe the caller reads (or writes) itself: what passes through is kept for the command record."""

    _READ = ("read", "read1", "readline", "readlines", "readinto", "__iter__", "__next__")

    def __init__(self, base: Any, buf: list[Any]) -> None:
        self._base, self._buf = base, buf
        self._size = 0

    def _keep(self, data: Any) -> Any:
        if data and self._size < MAX_STORE:
            self._buf.append(data)
            self._size += len(data)
        return data

    def read(self, *a: Any) -> Any:
        return self._keep(self._base.read(*a))

    def read1(self, *a: Any) -> Any:
        return self._keep(self._base.read1(*a))

    def readline(self, *a: Any) -> Any:
        return self._keep(self._base.readline(*a))

    def readlines(self, *a: Any) -> Any:
        lines = self._base.readlines(*a)
        for ln in lines:
            self._keep(ln)
        return lines

    def readinto(self, b: Any) -> Any:
        n = self._base.readinto(b)
        if n:
            self._keep(bytes(b[:n]))
        return n

    def __iter__(self) -> Any:
        return self

    def __next__(self) -> Any:
        line = self._base.readline()
        if not line:
            raise StopIteration
        return self._keep(line)

    def write(self, data: Any) -> Any:
        self._keep(data)
        return self._base.write(data)

    def writelines(self, lines: Any) -> None:
        for ln in lines:
            self.write(ln)

    def __enter__(self) -> Any:
        return self

    def __exit__(self, *exc: Any) -> None:
        self._base.close()

    def __getattr__(self, name: str) -> Any:
        return getattr(self._base, name)


def _joined(buf: list[Any]) -> bytes:
    return b"".join(x if isinstance(x, bytes) else str(x).encode("utf-8", "replace") for x in buf)


class CapturedPopen(_ORIG_POPEN):  # type: ignore[misc,valid-type]
    """``subprocess.Popen`` that records the command into the current capture node (and nothing else)."""

    def __init__(self, args: Any, *a: Any, **kw: Any) -> None:
        node = None if getattr(_tls, "busy", False) else current()
        self._rf: dict[str, Any] | None = None
        self._rf_cap: Capture | None = None
        if node is not None:
            try:
                self._rf = node.cap.command_start(node, args, kw)
                self._rf_cap = node.cap
            except Exception:  # noqa: BLE001
                self._rf = None
        try:
            super().__init__(args, *a, **kw)
        except BaseException as exc:
            if self._rf is not None and self._rf_cap is not None:
                self._rf_cap.command_end(self._rf, error=f"{type(exc).__name__}: {exc}"[:500])
            raise
        self._rf_bufs: dict[str, list[Any]] = {"stdout": [], "stderr": [], "stdin": []}
        self._rf_comm = False
        if self._rf is not None:  # pipes the caller uses directly (streaming): keep what passes through
            for name in ("stdout", "stderr", "stdin"):
                fh = getattr(self, name, None)
                if fh is not None:
                    setattr(self, name, _TeeStream(fh, self._rf_bufs[name]))

    def communicate(self, input: Any = None, timeout: float | None = None) -> Any:  # noqa: A002
        self._rf_comm = True
        for fh in (self.stdout, self.stderr, self.stdin):  # communicate returns the output: no second copy
            if isinstance(fh, _TeeStream):
                fh._size = MAX_STORE
        try:
            out, err = super().communicate(input, timeout)
        except subprocess.TimeoutExpired:
            if self._rf is not None and self._rf_cap is not None:
                self._rf_cap.command_end(self._rf, timed_out=True)
            raise
        if self._rf is not None and self._rf_cap is not None:
            try:
                self._rf_cap.command_end(self._rf, rc=self.returncode, out=out, err=err, inp=input)
            except Exception:  # noqa: BLE001
                pass
        return out, err

    def wait(self, timeout: float | None = None) -> int:
        rc = super().wait(timeout=timeout)
        if getattr(self, "_rf", None) is not None and self._rf_cap is not None:
            try:
                streamed = {} if self._rf_comm else {
                    k: _joined(v) for k, v in self._rf_bufs.items() if v or k != "stdin"}
                self._rf_cap.command_end(self._rf, rc=rc, out=streamed.get("stdout") if self._rf.get("stdout_mode")
                                         == "pipe" else None,
                                         err=streamed.get("stderr") if self._rf.get("stderr_mode") == "pipe" else None,
                                         inp=streamed.get("stdin"))
                if streamed:
                    self._rf["streamed"] = True
            except Exception:  # noqa: BLE001
                pass
        return rc


def install() -> None:
    """Install the audit hook and the Popen subclass (once per process). Inert outside a capture."""
    global _INSTALLED
    if _INSTALLED:
        return
    sys.addaudithook(_audit)
    subprocess.Popen = CapturedPopen  # type: ignore[misc]
    _INSTALLED = True


# -- scopes ---------------------------------------------------------------------------------------------------------

@contextlib.contextmanager
def root(cap: Capture, kind: str, name: str, *, batch: bool) -> Iterator[Node]:
    """A top-level node (one executed step of a session). ``batch``: also current for this process's other threads."""
    install()
    node = Node(cap, kind, name)
    tok = _node.set(node)
    prev = dict(_batch)
    if batch:
        _batch.update(node=node, thread=threading.get_ident())
    try:
        yield node
    except BaseException as exc:
        if node.status == "pass":
            node.set("error", None, f"{type(exc).__name__}: {exc}"[:2000])
        raise
    finally:
        node.close()
        _node.reset(tok)
        if batch:
            _batch.update(prev)


@contextlib.contextmanager
def substep(kind: str, name: str, **inputs: Any) -> Iterator[Any]:
    """A child node of the current one; yields :data:`NULL` outside a capture."""
    parent = current()
    if parent is None:
        yield NULL
        return
    node = Node(parent.cap, kind, name, parent)
    for k, v in inputs.items():
        node.input(k, v)
    parent.add(node)
    parent.cap.counts["substeps"] += 1
    tok = _node.set(node)
    mine = _batch["node"] is parent and _batch["thread"] == threading.get_ident()
    if mine:
        _batch["node"] = node
    try:
        yield node
    except BaseException as exc:
        if node.status == "pass":
            node.set("error", None, f"{type(exc).__name__}: {exc}"[:2000])
        raise
    finally:
        node.close()
        _node.reset(tok)
        if mine:
            _batch["node"] = parent


class Section:
    """A sub-step opened and closed by hand, for code whose sections are not blocks (``close`` ends it)."""

    def __init__(self, kind: str, name: str, **inputs: Any) -> None:
        self._cm = substep(kind, name, **inputs)
        self.node = self._cm.__enter__()

    def close(self, status: str | None = None, reason_code: str | None = None, reason_text: str | None = None,
              **metrics: Any) -> None:
        if self._cm is None:
            return
        if status:
            self.node.set(status, reason_code, reason_text)
        self.node.metrics.update(metrics)
        cm, self._cm = self._cm, None
        cm.__exit__(None, None, None)


def carry(fn: Any) -> Any:
    """``fn`` bound to the current capture context, for a worker thread (``pool.submit(carry(f), ...)``)."""
    ctx = contextvars.copy_context()
    return lambda *a, **k: ctx.run(fn, *a, **k)


def decision(kind: str, *, candidates: list[Any], chosen: Any = None, why: str | None = None, **extra: Any) -> None:
    """The candidates a step considered, each with its verdict (``kept``/``rejected`` and why), and the choice."""
    node = current()
    if node is None:
        return
    cap = node.cap
    cap.counts["decisions"] += 1
    try:
        rec = {**{k: cap.value(v) for k, v in extra.items()}, "type": "decision", "kind": kind, "at": now(),
               "why": why, "candidates": cap.value(candidates), "chosen": cap.value(chosen)}
    except Exception as exc:  # noqa: BLE001
        rec = {"type": "decision", "kind": kind, "at": now(), "why": why, "error": f"not recorded: {exc}"[:300]}
    node.add(rec)


def record(kind: str, /, **data: Any) -> None:
    """Any other fact a step wants on its node (a check result, a loop round)."""
    node = current()
    if node is None:
        return
    try:
        node.add({**{k: node.cap.value(v) for k, v in data.items()}, "type": kind, "at": now()})
    except Exception:  # noqa: BLE001 - capture must never break the code it watches
        pass


def output(name: str, value: Any) -> None:
    node = current()
    if node is not None:
        node.output(name, value)


def input(name: str, value: Any) -> None:  # noqa: A001
    node = current()
    if node is not None:
        node.input(name, value)


def metric(**values: Any) -> None:
    node = current()
    if node is not None:
        node.metrics.update(values)


def file(path: Path | str, role: str = "output") -> None:
    """Attach a file's content (e.g. a JUnit report or reward file produced by a container)."""
    node = current()
    if node is None:
        return
    ref = node.cap.file_ref(str(path), fresh=True)
    node.add({"type": "file", "role": role, "path": node.cap.rel(str(path)), "ref": ref, "at": now()})


def tests(results: dict[str, Any], *, source: str, **extra: Any) -> None:
    """Per-test results (test id -> outcome) from a JUnit report, reward file or pytest output."""
    node = current()
    if node is None:
        return
    counts: dict[str, int] = {}
    for v in results.values():
        k = str(v if not isinstance(v, (list, tuple)) else v[0])
        counts[k] = counts.get(k, 0) + 1
    node.add({"type": "tests", "source": source, "counts": counts, "results": node.cap.value(results),
              "at": now(), **{k: node.cap.value(v) for k, v in extra.items()}})


def image(ref: str, role: str = "image") -> None:
    """A Docker image a step built or ran: its id (digest) at this moment."""
    node = current()
    if node is None:
        return
    node.add({"type": "image", "role": role, "ref": ref, "id": node.cap.image_id(ref), "at": now()})


def model_call(record_: dict[str, Any], prompt_text: str) -> None:
    node = current()
    if node is None:
        return
    try:
        node.cap.model_call(node, record_, prompt_text)
    except Exception:  # noqa: BLE001
        pass


def check(kind: str, data: dict[str, Any]) -> None:
    """A loop round reported through ``gate.substep`` (model tries with their checks, local runs, settle rounds)."""
    node = current()
    if node is None:
        return
    rec = {"type": "check" if kind == "model-try" else kind, "loop": kind, "at": now(),
           **{k: node.cap.value(v) for k, v in data.items()}}
    if kind == "model-try" and data.get("n") is not None:  # attach to the model call it judged
        for e in reversed(node.events[-80:]):
            if isinstance(e, dict) and e.get("type") == "model_call" and e.get("role") == data.get("step") \
                    and e.get("n") == data.get("n"):
                e["checks"].append({"ok": bool(data.get("ok")), "problems": node.cap.value(data.get("problems")),
                                    "public_failures": node.cap.value(data.get("public_failures"))})
                break
    node.add(rec)


def step_version(fn: Any) -> str | None:
    """The identity of a step's code: the hash of its function's source."""
    try:
        return hashlib.sha256(inspect.getsource(fn).encode("utf-8")).hexdigest()[:16]
    except (OSError, TypeError):
        return None


# -- helpers --------------------------------------------------------------------------------------------------------

def _git(d: Path, *args: str) -> str | None:
    try:
        out = subprocess.run(["git", "-C", str(d), *args], capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=30, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.strip() if out.returncode == 0 else None


def _git_state(d: Path) -> dict[str, Any]:
    sha = _git(d, "rev-parse", "HEAD")
    status = _git(d, "status", "--porcelain", "--untracked-files=no") or ""
    diff = _git(d, "diff", "HEAD") or ""
    return {"sha": sha, "branch": _git(d, "rev-parse", "--abbrev-ref", "HEAD"),
            "dirty_files": [ln[3:] for ln in status.splitlines() if ln.strip()][:200],
            "diff_sha256": hashlib.sha256(diff.encode("utf-8")).hexdigest() if diff else None}


def _version(name: str) -> str | None:
    from importlib import metadata

    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


_SECRETISH = re.compile(r"KEY|TOKEN|SECRET|PASS|AUTH|URL|COOKIE|CRED", re.I)


def _safe_env(k: str) -> bool:
    if _SECRETISH.search(k):
        return False
    return k.startswith(("REPOFORGE_", "RESEARCH_", "ADVISOR_", "P4_")) or k in ("PYTHONHASHSEED", "PYTHONIOENCODING",
                                                                              "UV_PYTHON")


_DOCKER_VALUE_FLAGS = {"-v", "--volume", "-e", "--env", "-w", "--workdir", "--name", "--network", "--memory", "-m",
                       "--cpus", "--mount", "--entrypoint", "-u", "--user", "--env-file", "--label", "-l",
                       "--platform", "--pids-limit", "--tmpfs", "--cidfile", "--memory-swap", "--ulimit", "--add-host",
                       "--security-opt", "--cap-drop", "--cap-add", "--stop-timeout", "-h", "--hostname", "--shm-size",
                       "--log-driver", "--restart", "-p", "--publish", "--device", "--gpus", "--ipc", "--pid"}


def _docker_image(argv: list[str]) -> str | None:
    """The image of ``docker run|create`` (first non-option argument) or ``docker build -t``."""
    if len(argv) < 2:
        return None
    sub = argv[1]
    if sub == "build" or (sub == "buildx" and "build" in argv[2:3]):
        for i, a in enumerate(argv):
            if a in ("-t", "--tag") and i + 1 < len(argv):
                return argv[i + 1]
            if a.startswith("--tag="):
                return a.split("=", 1)[1]
        return None
    if sub not in ("run", "create"):
        return None
    i = 2
    while i < len(argv):
        a = argv[i]
        if a.startswith("-"):
            i += 2 if (a in _DOCKER_VALUE_FLAGS and "=" not in a) else 1
            continue
        return a
    return None
