"""v2.0 Stage 5.3: prune ``world/cache/`` (the VM's daily cron), keeping every file a world version references.

A cache file is referenced when any version's ``cache-index.json`` (or the working one) names it as an entry's
``local`` path: those are the documents behind the world's verified quotes, so they are never pruned, whatever
their age. Only ``repos/`` (fetched documents) is pruned by default; ``http/`` (API and README responses) is kept
unless ``include_http`` is set, because replays of recorded runs read it. A dry run is the default.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from repoforge.world.versions import Store


def referenced(store: Store) -> set[str]:
    """Cache-relative paths named by any version's cache index, or by the working one."""
    keep: set[str] = set()
    blobs = []
    for n in store.numbers():
        sha = store.manifest(n)["files"].get("cache-index.json")
        if sha:
            blobs.append((store.objects / sha).read_bytes())
    work = store.root / "cache-index.json"
    if work.is_file():
        blobs.append(work.read_bytes())
    for b in blobs:
        for e in json.loads(b.decode("utf-8")).get("entries", {}).values():
            if e.get("local"):
                keep.add(str(e["local"]))
    return keep


def prune(store: Store, *, cache: Path | None = None, days: int = 30, apply: bool = False,
          include_http: bool = False, now: float | None = None) -> dict[str, Any]:
    if days < 1:
        raise ValueError("days must be at least 1")
    cache = cache or store.root / "cache"
    keep = referenced(store)
    cutoff = (now if now is not None else time.time()) - days * 86400
    parts = ["repos"] + (["http"] if include_http else [])
    out: dict[str, Any] = {"days": days, "applied": apply, "parts": parts, "referenced": len(keep), "kept_referenced": 0,
                           "kept_recent": 0, "pruned": 0, "pruned_bytes": 0, "examples": []}
    for part in parts:
        top = cache / part
        if not top.is_dir():
            continue
        for p in sorted(top.rglob("*")):
            if p.is_symlink() or not p.is_file():
                continue
            rel = p.relative_to(cache).as_posix()
            if rel in keep:
                out["kept_referenced"] += 1
                continue
            st = p.stat()
            if st.st_mtime >= cutoff:
                out["kept_recent"] += 1
                continue
            out["pruned"] += 1
            out["pruned_bytes"] += st.st_size
            if len(out["examples"]) < 10:
                out["examples"].append(rel)
            if apply:
                p.unlink()
        if apply:  # remove the folders the prune emptied, deepest first
            for d in sorted((d for d in top.rglob("*") if d.is_dir() and not d.is_symlink()),
                            key=lambda d: len(d.parts), reverse=True):
                if not any(d.iterdir()):
                    d.rmdir()
    return out
