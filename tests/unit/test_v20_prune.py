"""v2.0 Stage 5.3: the cache prune keeps every file a world version references, whatever its age."""

import json
import os
import time

import pytest

from repoforge.world.prune import prune, referenced
from repoforge.world.versions import Store

DAY = 86400


def _index(entries: dict[str, str]) -> str:
    return json.dumps({"schema": "repoforge.world.cache-index/1",
                       "entries": {k: {"local": v, "sha256": "x", "app": "a", "path": "p", "kind": "doc"}
                                   for k, v in entries.items()}}, sort_keys=True)


def _file(p, age_days, now):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("x" * 10, encoding="utf-8")
    os.utime(p, (now - age_days * DAY, now - age_days * DAY))


@pytest.fixture()
def world(tmp_path):
    root = tmp_path / "world"
    (root / "graph").mkdir(parents=True)
    (root / "graph" / "domains.json").write_text("[]", encoding="utf-8")
    (root / "cache-index.json").write_text(_index({"e1": "repos/a/doc1.md"}), encoding="utf-8")
    s = Store(root)
    s.init()
    # version 2 references a second file; the working index then drops e1 (only version 1 still names it)
    (root / "cache-index.json").write_text(_index({"e1": "repos/a/doc1.md", "e2": "repos/b/doc2.md"}), encoding="utf-8")
    snap = tmp_path / "snap"
    snap.mkdir()
    for p in root.rglob("*"):
        if p.is_file() and "store" not in p.parts and "versions" not in p.parts and p.name not in ("ACTIVE",
                                                                                                    "AUDIT.jsonl"):
            t = snap / p.relative_to(root)
            t.parent.mkdir(parents=True, exist_ok=True)
            t.write_bytes(p.read_bytes())
    assert s.snapshot_from(snap, reason="v2", by="test", source={"kind": "test", "base": 1}, activate=False) == 2
    (root / "cache-index.json").write_text(_index({"e2": "repos/b/doc2.md"}), encoding="utf-8")
    return s


def test_referenced_spans_every_version_and_the_working_index(world):
    assert referenced(world) == {"repos/a/doc1.md", "repos/b/doc2.md"}


def test_prune_keeps_referenced_and_recent_files_and_dry_run_deletes_nothing(world):
    now = time.time()
    c = world.root / "cache"
    _file(c / "repos" / "a" / "doc1.md", 400, now)  # old but referenced by version 1 only
    _file(c / "repos" / "b" / "doc2.md", 400, now)  # old but referenced
    _file(c / "repos" / "c" / "old.md", 40, now)  # old, unreferenced: pruned
    _file(c / "repos" / "c" / "new.md", 3, now)  # recent: kept
    _file(c / "http" / "old.json", 400, now)  # http is kept by default (replays read it)
    dry = prune(world, days=30, now=now)
    assert (dry["pruned"], dry["kept_referenced"], dry["kept_recent"]) == (1, 2, 1)
    assert (c / "repos" / "c" / "old.md").is_file()
    res = prune(world, days=30, apply=True, now=now)
    assert res["pruned"] == 1 and not (c / "repos" / "c" / "old.md").exists()
    assert (c / "repos" / "a" / "doc1.md").is_file() and (c / "repos" / "b" / "doc2.md").is_file()
    assert (c / "repos" / "c" / "new.md").is_file() and (c / "http" / "old.json").is_file()
    res = prune(world, days=30, apply=True, include_http=True, now=now)
    assert res["pruned"] == 1 and not (c / "http" / "old.json").exists()
    with pytest.raises(ValueError):
        prune(world, days=0)
