"""v2.0: immutable world versions, the ``ACTIVE`` pointer and the append-only audit log (Principles 3, 4 and 7).

A version is a manifest (``world/versions/<n>/manifest.json``): every tracked file of the world, by path, with the
SHA-256 of its bytes. The bytes live once in a content-addressed store (``world/store/<sha256>``); git keeps identical
bytes as one blob, so version 1 adds no new content to the repository. The working files under ``world/`` (what the
fits, gaps and chooser menus read) are always the materialisation of the active version.

Nothing is ever edited or deleted: a new world is a new version; revert, adopt and reset move the pointer and rewrite
the working files from the store; each is one line in ``world/AUDIT.jsonl`` and can be undone by another revert.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from repoforge.world import paths

#: never part of a version: the version machinery itself, fetched sources, experiments and live model output
UNTRACKED = ("versions/", "store/", "cache/", "experiments/", "runs/", "ACTIVE", "AUDIT.jsonl", "DEMO_BASE")


class VersionError(RuntimeError):
    pass


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _dumps(obj: Any) -> str:
    return json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass(frozen=True)
class Store:
    """One world root (``world/`` normally; a temporary folder in tests and experiments)."""

    root: Path

    @property
    def versions(self) -> Path:
        return self.root / "versions"

    @property
    def objects(self) -> Path:
        return self.root / "store"

    @property
    def audit_path(self) -> Path:
        return self.root / "AUDIT.jsonl"

    # --- the working files ---------------------------------------------------------------------------------------

    def tracked(self) -> dict[str, str]:
        """Path (relative, posix) -> SHA-256 of every tracked working file."""
        out: dict[str, str] = {}
        for p in sorted(self.root.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(self.root).as_posix()
            if rel.startswith(UNTRACKED) or rel in UNTRACKED:
                continue
            out[rel] = _sha(p.read_bytes())
        return out

    def _put(self, rel: str) -> str:
        data = (self.root / rel).read_bytes()
        sha = _sha(data)
        obj = self.objects / sha
        if not obj.exists():
            obj.parent.mkdir(parents=True, exist_ok=True)
            obj.write_bytes(data)
        return sha

    # --- versions ------------------------------------------------------------------------------------------------

    def numbers(self) -> list[int]:
        if not self.versions.is_dir():
            return []
        return sorted(int(p.name) for p in self.versions.iterdir() if p.is_dir() and p.name.isdigit())

    def manifest(self, n: int) -> dict[str, Any]:
        path = self.versions / str(n) / "manifest.json"
        if not path.is_file():
            raise VersionError(f"no world version {n}")
        return json.loads(path.read_text(encoding="utf-8"))

    def active(self) -> int | None:
        p = self.root / "ACTIVE"
        return int(p.read_text(encoding="utf-8").strip()) if p.is_file() else None

    def snapshot(self, *, by: str, reason: str, source: dict[str, Any] | None = None, session: str = "cli") -> int:
        """The working files as a new version n+1 (parent: the active version), made active."""
        files = {rel: self._put(rel) for rel in self.tracked()}
        n = self._write(files, parent=self.active(), by=by, reason=reason, source=source)
        self._set_active(n)
        self.audit("snapshot", f"version {n}", reason, session=session, before=self.manifest(n)["parent"], after=n)
        return n

    def snapshot_from(self, src: Path, *, by: str, reason: str, source: dict[str, Any], activate: bool,
                      session: str = "cli", supersedes: int | None = None) -> int:
        """A sandbox folder (an update or an experiment) as a new version; its parent is the version it started
        from (``source["base"]``). ``activate``: also move ACTIVE and rewrite the working files (refused if they hold
        unsaved changes, in which case the version is still recorded and stays inactive)."""
        other = Store(src)
        files = {}
        for rel, sha in other.tracked().items():
            obj = self.objects / sha
            if not obj.exists():
                obj.parent.mkdir(parents=True, exist_ok=True)
                obj.write_bytes((src / rel).read_bytes())
            files[rel] = sha
        parent = source.get("base", self.active())
        n = self._write(files, parent=parent, by=by, reason=reason, source=source)
        self.audit(by, f"version {n}", reason, session=session, before=self.active(), after=n if activate else None,
                   run=source.get("run"))
        if activate and self.active() not in (parent, supersedes):
            self.audit("not-activated", f"version {n}", f"ACTIVE moved from {parent} to {self.active()} while this "
                       "ran; adopt it explicitly if wanted", session=session, before=self.active(), after=None)
            return n
        if activate:
            self.check_clean()
            before = self.active()
            self.materialise(n)
            self._set_active(n)
            self.audit("activate", f"version {n}", reason, session=session, before=before, after=n)
        return n

    def _write(self, files: dict[str, str], *, parent: int | None, by: str, reason: str,
               source: dict[str, Any] | None) -> int:
        if parent is not None and self.manifest(parent)["files"] == files:
            raise VersionError(f"nothing changed since version {parent}")
        n = (self.numbers() or [0])[-1] + 1
        man = {"version": n, "parent": parent, "created": _now(), "by": by, "reason": reason,
               "source": source or {}, "files": files}
        folder = self.versions / str(n)
        folder.mkdir(parents=True, exist_ok=False)
        (folder / "manifest.json").write_text(_dumps(man), encoding="utf-8", newline="\n")
        diff = files_diff(self.manifest(parent)["files"] if parent is not None else {}, files)
        (folder / "diff.json").write_text(_dumps({"from": parent, "to": n, **diff}), encoding="utf-8", newline="\n")
        return n

    def check_clean(self) -> None:
        """The working files are exactly the active version (nothing would be lost by moving the pointer)."""
        n = self.active()
        if n is None:
            raise VersionError("no active version: run `repoforge world versions --init` first")
        now, want = self.tracked(), self.manifest(n)["files"]
        if now != want:
            d = files_diff(want, now)
            raise VersionError(f"the working world differs from version {n} (added {len(d['added'])}, changed "
                               f"{len(d['changed'])}, removed {len(d['removed'])}); snapshot it or restore it first")

    def materialise(self, n: int) -> None:
        """Rewrite the tracked working files as version ``n`` (bytes from the store)."""
        want = self.manifest(n)["files"]
        for rel, sha in want.items():
            obj = self.objects / sha
            if not obj.is_file():
                raise VersionError(f"version {n}: object {sha[:12]} for {rel} is missing from the store")
        for rel in self.tracked():
            if rel not in want:
                (self.root / rel).unlink()
        for rel, sha in want.items():
            target = self.root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            data = (self.objects / sha).read_bytes()
            if not target.is_file() or target.read_bytes() != data:
                target.write_bytes(data)
        if self.tracked() != want:
            raise VersionError(f"materialising version {n} did not reproduce its manifest")

    def revert(self, to: int, *, reason: str, session: str = "cli") -> dict[str, Any]:
        """Move ``ACTIVE`` to version ``to`` (back or forward) and rewrite the working files to match it."""
        self.check_clean()
        before = self.active()
        self.manifest(to)  # exists
        self.materialise(to)
        self._set_active(to)
        self.audit("revert", f"version {to}", reason, session=session, before=before, after=to)
        return {"from": before, "to": to}

    def _set_active(self, n: int) -> None:
        tmp = self.root / "ACTIVE.tmp"
        tmp.write_text(f"{n}\n", encoding="utf-8", newline="\n")
        os.replace(tmp, self.root / "ACTIVE")

    # --- the audit log -------------------------------------------------------------------------------------------

    def audit(self, action: str, target: str, reason: str, *, session: str, **extra: Any) -> dict[str, Any]:
        entry = {"time": _now(), "session": session, "action": action, "target": target,
                 "reason": str(reason)[:500], **extra}
        self.audit_path.parent.mkdir(parents=True, exist_ok=True)
        with self.audit_path.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(entry, sort_keys=True, ensure_ascii=False) + "\n")
        return entry

    def audit_log(self) -> list[dict[str, Any]]:
        if not self.audit_path.is_file():
            return []
        return [json.loads(line) for line in self.audit_path.read_text(encoding="utf-8").splitlines() if line.strip()]

    # --- version 1 -----------------------------------------------------------------------------------------------

    def init(self, *, reason: str = "today's world, as committed (v2.0 Principle 4: byte-identical)") -> int:
        if self.numbers():
            raise VersionError(f"versions already exist: {self.numbers()}")
        return self.snapshot(by="code", reason=reason, source={"kind": "existing world"})


def files_diff(old: dict[str, str], new: dict[str, str]) -> dict[str, list[str]]:
    return {"added": sorted(set(new) - set(old)), "removed": sorted(set(old) - set(new)),
            "changed": sorted(k for k in set(old) & set(new) if old[k] != new[k])}


def default() -> Store:
    return Store(paths.WORLD)
