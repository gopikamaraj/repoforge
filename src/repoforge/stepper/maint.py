"""Session storage: how much each run uses (``du``), tags, and garbage collection (``gc``).

Layout: each session's own folder (state values by hash, checkpoints, capture trees, logs, gate calls, and the
output folders a debug session writes) plus the shared content store ``_blobs/`` (file contents, command output,
prompts and responses; deduplicated across sessions, zlib-compressed). A blob is referenced by the hashes in a
session's capture trees.

``gc`` keeps the newest N sessions, every tagged session (``--keep-tagged``) and every running one; it deletes the
other session folders and then every blob no kept session references. It is a dry run unless ``apply=True``.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any

from repoforge.stepper.store import SessionStore, list_sessions, sessions_root, valid_sid

_SHA = re.compile(r'"sha": "([0-9a-f]{64})"')


def dir_size(d: Path) -> int:
    return sum(p.stat().st_size for p in d.rglob("*") if p.is_file()) if d.is_dir() else 0


def blob_refs(sdir: Path) -> set[str]:
    out: set[str] = set()
    for sub in ("capture",):
        d = sdir / sub
        for p in d.glob("*.json") if d.is_dir() else []:
            out.update(_SHA.findall(p.read_text(encoding="utf-8", errors="replace")))
    return out


def _blob_sizes(root: Path) -> dict[str, int]:
    b = root / "_blobs"
    return {p.name[:-2]: p.stat().st_size for p in b.rglob("*.z")} if b.is_dir() else {}


def run_type(meta: dict[str, Any]) -> str:
    e = meta.get("entry") or {}
    if e.get("kind") == "cli":
        return "cli " + str(e.get("command"))
    if e.get("kind") == "script":
        return "script " + Path(str(e.get("path"))).name
    return f"debug {meta.get('flow')}"


def du(root: Path | str | None = None) -> dict[str, Any]:
    r = sessions_root(root)
    sizes = _blob_sizes(r)
    refs: dict[str, set[str]] = {}
    rows = []
    for m in list_sessions(r):
        sid = m["sid"]
        refs[sid] = {s for s in blob_refs(r / sid) if s in sizes}
    count: dict[str, int] = {}
    for s in refs.values():
        for h in s:
            count[h] = count.get(h, 0) + 1
    for m in list_sessions(r):
        sid = m["sid"]
        own = dir_size(r / sid)
        ref = sum(sizes[h] for h in refs[sid])
        uniq = sum(sizes[h] for h in refs[sid] if count[h] == 1)
        rows.append({"sid": sid, "type": run_type(m), "tags": m.get("tags") or [], "status": m.get("status"),
                     "own_bytes": own, "blob_bytes": ref, "unique_blob_bytes": uniq,
                     "steps": len(list((r / sid / "checkpoints").glob("*"))) if (r / sid / "checkpoints").is_dir() else 0})
    by_type: dict[str, dict[str, Any]] = {}
    for x in rows:
        t = by_type.setdefault(x["type"], {"sessions": 0, "own_bytes": 0, "unique_blob_bytes": 0})
        t["sessions"] += 1
        t["own_bytes"] += x["own_bytes"]
        t["unique_blob_bytes"] += x["unique_blob_bytes"]
    referenced = set().union(*refs.values()) if refs else set()
    return {"root": str(r), "sessions": rows, "by_type": by_type, "blobs": {
        "count": len(sizes), "bytes": sum(sizes.values()),
        "unreferenced": len(set(sizes) - referenced),
        "unreferenced_bytes": sum(v for k, v in sizes.items() if k not in referenced)},
        "total_bytes": sum(x["own_bytes"] for x in rows) + sum(sizes.values())}


def tag(sid: str, add: list[str], remove: list[str], root: Path | str | None = None) -> list[str]:
    st = SessionStore(sid, root)
    meta = st.meta()
    if not meta:
        raise ValueError("no such session")
    tags = [t for t in (meta.get("tags") or []) if t not in remove]
    for t in add:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,40}", t):
            raise ValueError(f"bad tag {t!r}")
        if t not in tags:
            tags.append(t)
    meta["tags"] = tags
    st.write_meta(meta)
    return tags


def gc(*, keep_last: int, keep_tagged: bool, apply: bool = False,
       root: Path | str | None = None) -> dict[str, Any]:
    r = sessions_root(root)
    metas = sorted(list_sessions(r), key=lambda m: str(m.get("created") or m["sid"]), reverse=True)
    keep, drop = [], []
    for i, m in enumerate(metas):
        why = None
        if i < keep_last:
            why = "newest"
        elif keep_tagged and m.get("tags"):
            why = "tagged " + ",".join(m["tags"])
        elif m.get("status") == "running":
            why = "running"
        (keep if why else drop).append({"sid": m["sid"], "why": why, "type": run_type(m)})
    kept_refs: set[str] = set()
    for k in keep:
        kept_refs |= blob_refs(r / k["sid"])
    sizes = _blob_sizes(r)
    dead = [h for h in sizes if h not in kept_refs]
    freed = sum(dir_size(r / d["sid"]) for d in drop) + sum(sizes[h] for h in dead)
    if apply:
        for d in drop:
            if valid_sid(d["sid"]) and (r / d["sid"] / "session.json").is_file():
                shutil.rmtree(r / d["sid"], ignore_errors=True)
        for h in dead:
            p = r / "_blobs" / h[:2] / f"{h}.z"
            if p.is_file():
                p.unlink()
    return {"applied": apply, "keep": keep, "delete": drop, "blobs_deleted": len(dead), "bytes_freed": freed,
            "policy": {"keep_last": keep_last, "keep_tagged": keep_tagged, "running": "always kept"}}


def show(sid: str, root: Path | str | None = None) -> dict[str, Any]:
    st = SessionStore(sid, root)
    meta = st.meta()
    if not meta:
        raise ValueError("no such session")
    cps = st.checkpoints()
    return {"meta": meta, "steps": [{"checkpoint": c["name"], "flow": c.get("flow"), "scope": c.get("scope"),
                                     "step": c.get("step"), "status": (c.get("result") or {}).get("status"),
                                     "reason": (c.get("result") or {}).get("reason_code"),
                                     "seconds": (c.get("result") or {}).get("seconds"),
                                     "rerun": (c.get("rerun") or {}).get("cli")}
                                    for c in cps if c.get("step")],
            "verify": json.loads((st.dir / "verify.json").read_text(encoding="utf-8"))["summary"]
            if (st.dir / "verify.json").is_file() else None}
