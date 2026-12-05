"""Run the specgen filter chain over every enumerated shape (each shape once, with its slots' default options).

Writes ``docs/research/specgen/evidence/filter-all-shapes.json`` (per shape: rejected_by, reason, passed filters and
the duplicate detail) and prints the counts per rejecting filter and reason. No model, no Docker.

    python scripts/research/sg_filters.py
"""

from __future__ import annotations

import collections
import json
import time
from pathlib import Path

from repoforge.specgen import enumerate as E
from repoforge.specgen import filters as F

OUT = E.ROOT / "docs" / "research" / "specgen" / "evidence" / "filter-all-shapes.json"


def main() -> None:
    t0 = time.monotonic()
    ctx = F.Context()
    cands: dict[str, E.Candidate] = {}
    enumerated = 0
    for cell in E.all_cells():
        cs = E.enumerate_cell(cell)
        enumerated += len(cs)
        for c in cs:
            cands.setdefault(c.shape.id, c)
    out = {}
    for sid, c in sorted(cands.items()):
        v = F.run_filters(ctx, c)
        out[sid] = {"rejected_by": v.rejected_by, "reason": v.reason, "passed": v.passed,
                    "duplicate": v.detail.get("duplicate"), "feasibility": v.detail.get("feasibility")}
    Path(OUT).write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    by = collections.Counter(v["rejected_by"] or "passed all" for v in out.values())
    why = collections.Counter(v["reason"] or "passed all" for v in out.values())
    print(json.dumps({"cells": len(E.all_cells()), "enumerated (cell, shape) pairs": enumerated,
                      "unique shapes": len(out), "by_filter": dict(by), "by_reason": dict(why),
                      "seconds": round(time.monotonic() - t0)}, indent=1))


if __name__ == "__main__":
    main()
