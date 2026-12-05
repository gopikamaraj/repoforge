"""Stage 5: which verified intents to build. Deterministic, no model.

Greedy: at each step take the intent that adds the most (a coverage cell nobody occupies yet, then a family nobody
covers yet, then the largest mean IR distance to the counted tasks), ties by peer support, then interaction count,
then id. At most ``per_surface`` intents per attach point.
"""

from __future__ import annotations

from typing import Any

PER_SURFACE = 2


def facts(model: dict[str, Any], rec: dict[str, Any]) -> dict[str, Any]:
    """The numbers the selector reads for one certified candidate."""
    anchor = (rec.get("idea") or {}).get("anchor") or next(iter(rec.get("grounding", {}).get("ids") or []), "")
    peers: list[str] = []
    if anchor.startswith("extend:"):
        peers = next((c["peers"] for c in model["capabilities"] if c["id"] == anchor[7:]), [])
    else:
        peers = next((g["peers"] for g in model["gaps"] if g["gap_id"] == anchor), [])
    return {"pid": rec["pid"], "family": rec["cell"]["family"], "cell": f"{rec['cell']['family']} x "
            f"{rec['cell']['interacting']}", "interacting": int(rec["cell"]["interacting"].rstrip("+")),
            "surface": (rec.get("idea") or {}).get("target") or rec.get("surface") or "unknown", "anchor": anchor,
            "peers": len(peers), "distance": rec["steps"]["distinct"]["ir_distance_to_counted"]}


def select(model: dict[str, Any], records: list[dict[str, Any]], k: int,
           per_surface: int = PER_SURFACE) -> dict[str, Any]:
    """Records that passed ``certified``, scored and chosen. ``log`` holds every candidate's score at every step."""
    pool = [facts(model, r) for r in records if r["steps"].get("certified", {}).get("ok")]
    cells = set(model["coverage"]["counted_cells"])
    families = {c.rsplit(" x ", 1)[0] for c in cells}
    used: dict[str, int] = {}
    chosen: list[dict[str, Any]] = []
    log: list[dict[str, Any]] = []
    new_cells: set[str] = set()
    new_families: set[str] = set()
    while pool and len(chosen) < k:
        scored = []
        for c in pool:
            if used.get(c["surface"], 0) >= per_surface:
                continue
            score = (int(c["cell"] not in cells), int(c["family"] not in families), c["distance"], c["peers"],
                     c["interacting"])
            scored.append((score, c))
        if not scored:
            break
        scored.sort(key=lambda x: (tuple(-v for v in x[0]), x[1]["pid"]))
        score, best = scored[0]
        log.append({"step": len(chosen) + 1, "scores": {c["pid"]: list(s) for s, c in scored}, "chosen": best["pid"]})
        if best["cell"] not in cells:
            new_cells.add(best["cell"])
        if best["family"] not in families:
            new_families.add(best["family"])
        cells.add(best["cell"])
        families.add(best["family"])
        used[best["surface"]] = used.get(best["surface"], 0) + 1
        chosen.append({**best, "score": list(score)})
        pool = [c for c in pool if c["pid"] != best["pid"]]
    return {"score_fields": ["new_cell", "new_family", "mean_ir_distance_to_counted", "peers", "interacting"],
            "per_surface": per_surface, "budget": k, "chosen": chosen, "not_chosen": [c["pid"] for c in pool],
            "new_cells": sorted(new_cells), "new_families": sorted(new_families), "log": log}
