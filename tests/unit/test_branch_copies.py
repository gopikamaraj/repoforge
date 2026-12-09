"""A public clone has no research branches: the UI reads the committed copies (docs/branch-copies) instead."""

import hashlib
import json
import re
import subprocess
from pathlib import Path

import pytest

from repoforge.ui import sources as S

ROOT = Path(__file__).resolve().parents[2]
SRC = re.compile(r"\b((?:research|release|ui|demo|tools)/[A-Za-z0-9._-]+):([A-Za-z0-9_./-]+\.[A-Za-z0-9]+)")


def _ui_sources() -> set[tuple[str, str]]:
    out: set[tuple[str, str]] = set()
    for f in (ROOT / "src" / "repoforge" / "ui").rglob("*"):
        if f.suffix in (".py", ".js", ".yaml", ".md") and "__pycache__" not in f.parts:
            out |= set(SRC.findall(f.read_text(encoding="utf-8")))
    return out


def test_every_branch_source_the_ui_reads_has_a_committed_copy():
    man = {r["source"]: r for r in json.loads((ROOT / S.BRANCH_COPIES / "MANIFEST.json").read_text())["files"]}
    for ref, path in _ui_sources():
        f = ROOT / S.BRANCH_COPIES / ref / path
        assert f.is_file(), f"{ref}:{path} has no copy (run scripts/post/branch_copies.py)"
        assert hashlib.sha256(f.read_bytes()).hexdigest() == man[f"{ref}:{path}"]["sha256"]


def test_copies_equal_the_branch_where_the_branch_exists():
    for ref, path in _ui_sources():
        r = subprocess.run(["git", "-C", str(ROOT), "show", f"{ref}:{path}"], capture_output=True, check=False)
        if r.returncode != 0:
            pytest.skip(f"{ref} is not in this clone")
        assert r.stdout == (ROOT / S.BRANCH_COPIES / ref / path).read_bytes()


def test_a_clone_without_the_branch_reads_the_copy(monkeypatch):
    monkeypatch.setattr(S, "branch_exists", lambda ref: False)
    monkeypatch.setattr(S, "_git", lambda *a: None)
    S.read_bytes.cache_clear()
    S._ls_tree.cache_clear()
    try:
        src = "research/phase5:docs/research/phase5/PHASE5_RESULTS.md"
        assert S.read_text(src) and "## Next phase" in S.read_text(src)
        assert S.exists("research/phase5:docs/research/phase5/evidence/04/d7/d7.json")
        assert S.read_bytes("research/phase5:docs/research/phase5/NOT_THERE.md") is None
    finally:
        S.read_bytes.cache_clear()
        S._ls_tree.cache_clear()
