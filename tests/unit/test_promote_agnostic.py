"""Tier promotion's code is repo-agnostic: no module under ``src/repoforge/promote`` or the new operation's package
names a target repository, an inventory application or a domain (the same check as the world engine's)."""

from __future__ import annotations

import re
from pathlib import Path

from tests.unit.test_world_agnostic import forbidden, texts

ROOT = Path(__file__).resolve().parents[2]
DIRS = [ROOT / "src" / "repoforge" / "promote", ROOT / "src" / "repoforge" / "ir" / "extensions" / "wrap_bulleted_list"]
FILES = [ROOT / "src" / "repoforge" / "ir" / "function.py"]


def test_promotion_code_names_no_repository_application_or_domain() -> None:
    words, phrases = forbidden()
    hits = []
    for f in sorted(p for d in DIRS for p in d.rglob("*.py")) + FILES:
        for line, t in texts(f):
            low = t.lower()
            hits += [f"{f.relative_to(ROOT)}:{line}: {w!r}" for w in words
                     if re.search(r"(?<![a-z0-9])" + re.escape(w) + r"(?![a-z0-9])", low)]
            hits += [f"{f.relative_to(ROOT)}:{line}: domain {p!r}" for p in phrases if p in low]
    assert not hits, "\n".join(hits)
