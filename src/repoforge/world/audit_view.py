"""Corrected wording of old audit lines (C3). The audit log is append-only: no line is ever edited. A correction that
concerns audit wording is a spec in ``docs/v20/evidence/correction-C*.json`` with an ``audit`` block; the Versions page
renders the log through those specs, and the correction itself is recorded by one appended audit line.

An ``audit`` block selects lines by ``action``, ``session``, ``runs`` and a ``reason_contains`` text, and replaces
``replace.from`` with ``replace.to`` in their ``reason``. A rendered line keeps its original reason in
``original_reason`` and names the correction in ``corrected``.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from repoforge.world import paths as P

SPECS = P.ROOT / "docs" / "v20" / "evidence"


@lru_cache(maxsize=4)
def _load(folder: str) -> tuple[dict[str, Any], ...]:
    out = []
    for f in sorted(Path(folder).glob("correction-C*.json")):
        spec = json.loads(f.read_text(encoding="utf-8"))
        if spec.get("audit"):
            out.append(spec)
    return tuple(out)


def corrections(folder: Path | None = None) -> tuple[dict[str, Any], ...]:
    return _load(str(folder or SPECS))


def matches(entry: dict[str, Any], sel: dict[str, Any]) -> bool:
    return (entry.get("action") == sel["action"] and entry.get("session") == sel["session"]
            and entry.get("run") in sel["runs"] and sel["reason_contains"] in str(entry.get("reason", "")))


def selected(entries: list[dict[str, Any]], spec: dict[str, Any]) -> list[dict[str, Any]]:
    return [e for e in entries if matches(e, spec["audit"]["select"])]


def render(entries: list[dict[str, Any]], specs: tuple[dict[str, Any], ...] | None = None) -> list[dict[str, Any]]:
    """The entries as the page shows them: each one an audit correction selects gets the corrected wording."""
    specs = corrections() if specs is None else specs
    out = []
    for e in entries:
        for spec in specs:
            a = spec["audit"]
            if matches(e, a["select"]):
                e = {**e, "reason": str(e["reason"]).replace(a["replace"]["from"], a["replace"]["to"]),
                     "original_reason": e["reason"], "corrected": spec["id"]}
                break
        out.append(e)
    return out
