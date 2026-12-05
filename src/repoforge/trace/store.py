"""Trace storage: one JSONL event file per run, artefacts by content hash.

Layout (``root`` is ``.repoforge/traces`` by default)::

    <root>/<run_id>/events.jsonl      one JSON object per line, in emission order
    <root>/_artifacts/<sha256>        artefact bytes (redacted), shared by all runs
    <root>/index.sqlite               derived; rebuilt from the JSONL files (repoforge.trace.index)

Event types: ``run``, ``unit``, ``step``, ``artifact``, ``model_call``, ``fact``. A later ``run`` event for the same
run updates the earlier one (live runs emit one at start and one at the end). Everything written passes through
:mod:`repoforge.trace.redact` first, and the writer counts the redactions.
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any

from repoforge.core.hashing import sha256_bytes
from repoforge.trace import redact as _redact

DEFAULT_ROOT = Path(".repoforge") / "traces"
MAX_ARTIFACT_BYTES = 4 * 1024 * 1024
TEXT_KINDS = {"spec", "ir", "patch", "test", "case_table", "instruction", "prompt", "response", "json", "log", "text"}


def trace_root(root: Path | str | None = None) -> Path:
    if root is not None:
        return Path(root)
    env = os.environ.get("REPOFORGE_TRACE_DIR")
    return Path(env) if env else DEFAULT_ROOT


def _dump(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str)


class Writer:
    """Appends events for one run. Thread-safe; artefact writes are idempotent by content hash."""

    def __init__(self, run_id: str, root: Path | str | None = None, *, fresh: bool = False) -> None:
        self.run_id = run_id
        self.root = trace_root(root)
        self.dir = self.root / run_id
        self.art_dir = self.root / "_artifacts"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.art_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.dir / "events.jsonl"
        if fresh and self.path.exists():
            self.path.unlink()
        self.redactions = 0
        self._seq = 0
        self._seen_art: set[str] = set()
        self._lock = threading.Lock()

    # -- events ----------------------------------------------------------------------------------------

    def next_id(self, prefix: str) -> str:
        with self._lock:
            self._seq += 1
            return f"{self.run_id}:{prefix}{self._seq:06d}"

    def emit(self, type_: str, **fields: Any) -> dict[str, Any]:
        event, n = _redact.redact_obj({"type": type_, "run_id": self.run_id, **fields})
        with self._lock:
            self.redactions += n
            with self.path.open("a", encoding="utf-8", newline="\n") as fh:
                fh.write(_dump(event) + "\n")
        return event

    # -- artefacts -------------------------------------------------------------------------------------

    def artifact(self, data: bytes | str | Path, kind: str = "text", original_path: str | None = None,
                 name: str | None = None) -> dict[str, Any]:
        """Store ``data`` (bytes, text, or a file path) by content hash and return its reference.

        Text is redacted before hashing, so the hash names exactly the stored bytes. Files over 4 MB keep their
        first 4 MB (``truncated``)."""
        if isinstance(data, Path):
            original_path = original_path or data.as_posix()
            if _redact.secret_named(data.name):
                raise ValueError(f"refusing to store a file whose name suggests secrets: {data.name}")
            raw = data.read_bytes()
        elif isinstance(data, str):
            raw = data.encode("utf-8")
        else:
            raw = bytes(data)
        truncated = len(raw) > MAX_ARTIFACT_BYTES
        if truncated:
            raw = raw[:MAX_ARTIFACT_BYTES]
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = None
        if text is not None:
            text, n = _redact.redact_text(text)
            with self._lock:
                self.redactions += n
            raw = text.encode("utf-8")
        sha = sha256_bytes(raw)
        target = self.art_dir / sha
        if not target.exists():
            tmp = target.with_suffix(f".tmp{os.getpid()}{threading.get_ident()}")
            tmp.write_bytes(raw)
            os.replace(tmp, target)
        ref = {"sha256": sha, "kind": kind, "name": name or (Path(original_path).name if original_path else kind)}
        if sha not in self._seen_art:
            self._seen_art.add(sha)
            self.emit("artifact", sha256=sha, kind=kind, original_path=original_path, size=len(raw),
                      truncated=truncated, binary=text is None)
        return ref


def read_events(path: Path) -> list[dict[str, Any]]:
    out = []
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def run_dirs(root: Path | str | None = None) -> list[Path]:
    r = trace_root(root)
    if not r.is_dir():
        return []
    return sorted(p for p in r.iterdir() if p.is_dir() and not p.name.startswith("_") and (p / "events.jsonl").is_file())


def artifact_bytes(sha: str, root: Path | str | None = None) -> bytes | None:
    p = trace_root(root) / "_artifacts" / sha
    if len(sha) != 64 or not all(c in "0123456789abcdef" for c in sha) or not p.is_file():
        return None
    return p.read_bytes()
