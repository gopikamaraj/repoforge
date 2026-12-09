"""v2.0 Stage 1b: immutable world versions, the ACTIVE pointer and the audit log."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from repoforge.world import paths
from repoforge.world.versions import Store, VersionError


def _world(tmp_path: Path) -> Store:
    root = tmp_path / "world"
    (root / "graph").mkdir(parents=True)
    (root / "graph" / "a.json").write_text('{"a": 1}\n', encoding="utf-8")
    (root / "fits").mkdir()
    (root / "fits" / "click.json").write_text('{"gaps": 3}\n', encoding="utf-8")
    (root / "cache").mkdir()
    (root / "cache" / "doc.md").write_text("fetched, never versioned\n", encoding="utf-8")
    return Store(root)


def test_version_1_is_the_world_byte_for_byte(tmp_path):
    s = _world(tmp_path)
    assert s.init() == 1 and s.active() == 1
    man = s.manifest(1)
    assert set(man["files"]) == {"graph/a.json", "fits/click.json"}  # cache/ is not part of a version
    (s.root / "graph" / "a.json").write_text("changed\n", encoding="utf-8")
    with pytest.raises(VersionError):
        s.check_clean()
    s.materialise(1)
    assert (s.root / "graph" / "a.json").read_text(encoding="utf-8") == '{"a": 1}\n'
    s.check_clean()


def test_revert_forward_and_undo_lose_nothing(tmp_path):
    s = _world(tmp_path)
    s.init()
    (s.root / "graph" / "b.json").write_text('{"b": 2}\n', encoding="utf-8")
    (s.root / "fits" / "click.json").write_text('{"gaps": 5}\n', encoding="utf-8")
    assert s.snapshot(by="code", reason="update") == 2
    diff = json.loads((s.versions / "2" / "diff.json").read_text(encoding="utf-8"))
    assert diff["added"] == ["graph/b.json"] and diff["changed"] == ["fits/click.json"]
    s.revert(1, reason="try the old fit", session="anon-1")
    assert not (s.root / "graph" / "b.json").exists() and s.active() == 1
    assert json.loads((s.root / "fits" / "click.json").read_text(encoding="utf-8")) == {"gaps": 3}
    s.revert(2, reason="move forward again", session="anon-2")
    assert json.loads((s.root / "fits" / "click.json").read_text(encoding="utf-8")) == {"gaps": 5}
    assert s.numbers() == [1, 2]  # nothing deleted
    log = s.audit_log()
    assert [e["action"] for e in log] == ["snapshot", "snapshot", "revert", "revert"]
    assert log[2]["session"] == "anon-1" and log[2]["before"] == 2 and log[2]["after"] == 1


def test_revert_refuses_unsaved_changes_and_unknown_versions(tmp_path):
    s = _world(tmp_path)
    s.init()
    with pytest.raises(VersionError):
        s.revert(7, reason="x")
    (s.root / "graph" / "a.json").write_text("edited by hand\n", encoding="utf-8")
    with pytest.raises(VersionError):
        s.revert(1, reason="would lose the edit")
    with pytest.raises(VersionError):
        s.init()  # once only


def test_snapshot_refuses_when_nothing_changed(tmp_path):
    s = _world(tmp_path)
    s.init()
    with pytest.raises(VersionError):
        s.snapshot(by="code", reason="same")


def test_committed_versions_are_intact_and_the_working_world_is_the_active_one():
    """Principle 4: every version's stored objects hash to their names (version 1, today's world before v2.0, is
    unchanged); the working files are exactly the active version; the committed files are the committed ACTIVE's."""
    import hashlib

    s = Store(paths.WORLD)
    if not s.numbers():
        pytest.skip("version 1 not initialised in this checkout")
    for n in s.numbers():
        for rel, sha in s.manifest(n)["files"].items():
            assert hashlib.sha256((s.objects / sha).read_bytes()).hexdigest() == sha, (n, rel)
    assert s.tracked() == s.manifest(s.active())["files"]
    head = subprocess.run(["git", "show", "HEAD:world/ACTIVE"], capture_output=True, text=True, cwd=paths.ROOT)
    if head.returncode != 0 or int(head.stdout.strip()) != s.active():
        pytest.skip("the active version is not committed yet")
    tracked = subprocess.run(["git", "ls-files", "world"], capture_output=True, text=True, cwd=paths.ROOT).stdout.split()
    from repoforge.world.versions import UNTRACKED  # the store's own list (ACTIVE, AUDIT.jsonl, DEMO_BASE, …)

    committed = {t for t in tracked if not (t[len("world/"):].startswith(UNTRACKED) or t[len("world/"):] in UNTRACKED)}
    assert committed == {f"world/{k}" for k in s.manifest(s.active())["files"]}


def test_store_root_copy_is_independent(tmp_path):
    s = _world(tmp_path)
    s.init()
    other = Store(tmp_path / "copy")
    shutil.copytree(s.root, other.root)
    assert other.active() == 1 and other.manifest(1) == s.manifest(1)


def test_a_stale_update_is_recorded_but_not_activated(tmp_path):
    s = _world(tmp_path)
    s.init()
    a, b = tmp_path / "a", tmp_path / "b"
    for d, val in ((a, "2"), (b, "3")):
        shutil.copytree(s.root, d, ignore=shutil.ignore_patterns("versions", "store", "ACTIVE", "AUDIT.jsonl"))
        (d / "graph" / "a.json").write_text(val + "\n", encoding="utf-8")
    assert s.snapshot_from(a, by="update", reason="first", source={"base": 1}, activate=True) == 2
    assert s.active() == 2
    assert s.snapshot_from(b, by="update", reason="second, from the old base", source={"base": 1},
                           activate=True) == 3
    assert s.active() == 2 and s.audit_log()[-1]["action"] == "not-activated"
