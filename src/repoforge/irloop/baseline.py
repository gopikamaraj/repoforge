"""Stage 5: the next candidates of the existing spec enumerator (no world knowledge, no model) for the same funnel.

Order: the specgen planner's cells (least covered first, seed 20261201), one shape per cell per pass, skipping shapes
an earlier specgen run already chose. Each shape takes the enumerator's default options after its own name-novelty
pruning. No other pre-filter: the funnel judges.
"""

from __future__ import annotations

import json
from typing import Any

from repoforge.irloop import common as K

SEED = 20261201


def used_shapes() -> set[str]:
    out: set[str] = set()
    for p in (K.ROOT / "docs" / "research").glob("specgen*/runs/*/attempts.json"):
        out.update(r["shape"] for r in json.loads(p.read_text(encoding="utf-8")) if r.get("shape"))
    return out


def candidates(repo: str, n: int = 30) -> list[dict[str, Any]]:
    import tempfile
    from pathlib import Path

    from repoforge.specgen import enumerate as E
    from repoforge.specgen import filters as F
    from repoforge.specgen.run import Run

    if repo != E.PIN["adapter"]:
        raise SystemExit(f"the enumerator is bound to {E.PIN['adapter']} (its study.json)")
    ctx = F.Context()
    with tempfile.TemporaryDirectory() as tmp:
        plan = Run(count=1, seed=SEED, ranker="heuristic", max_attempts=1, call_budget=0,
                   runs_root=Path(tmp)).plan()
    taken = used_shapes()
    out: list[dict[str, Any]] = []
    ids: set[str] = set()
    while len(out) < n:
        added = False
        for cell in plan:
            if len(out) >= n:
                break
            for cand in E.enumerate_cell(cell):
                if cand.shape.id in taken:
                    continue
                taken.add(cand.shape.id)
                ok, _, _ = F.f_novelty(ctx, cand)
                if not ok:
                    continue
                spec = E.fill(cand, E.default_choices(cand))
                pid = f"{repo}-enum-{len(out) + 1:02d}"
                if spec["id"] in ids:
                    spec["id"] = f"{spec['id']}-e{len(out) + 1:02d}"
                ids.add(spec["id"])
                out.append({"pid": pid, "kind": "spec", "spec": spec, "gap_ids": [],
                            "note": {"shape": cand.shape.id, "title": spec["title"]}})
                added = True
                break
        if not added:
            break
    return out
