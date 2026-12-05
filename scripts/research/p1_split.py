"""Phase 1 Stage 1.6: dev / held-out split of the in-scope behaviour-changing RQ1 commits.

Deterministic (seed 20261126). Population: Phase 0's RQ1 annotations minus the 4 commits with no behaviour
change and minus the 2 out-of-scope commits (command-dispatch 831c8f09, completion f2e579ab) = 44.
The two harness-validation commits (Phase 0's only `encodable` ones) are forced into dev.

Stratification by Phase 0's `missing` column. Held-out size 14. Allocation:
  * a stratum with n >= 2 commits gets max(1, round(14 * n / 42)) held-out commits (42 = pool without the
    two forced-dev commits);
  * the single-commit strata are pooled into one 'singletons' stratum that gets the remainder.
Within each stratum commits are drawn with random.Random(seed).sample over the stratum sorted by SHA.

Usage: python scripts/research/p1_split.py  -> docs/research/phase1/evidence/split.json
"""

from __future__ import annotations

import json
import random
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
P0 = ROOT / "docs" / "research" / "phase0" / "evidence" / "07"
OUT = ROOT / "docs" / "research" / "phase1" / "evidence" / "split.json"
SEED = 20261126
HELD = 14
OUT_OF_SCOPE = {"831c8f09": "command-dispatch (not input handling)", "f2e579ab": "completion (not input handling)"}
FORCED_DEV = {"4271fe28": "harness validation (Phase 0 encodable)", "b36e3ede": "harness validation (Phase 0 encodable)"}


def main() -> int:
    ann = json.loads((P0 / "annotations.json").read_text(encoding="utf-8"))
    full = {p["sha"][:8]: p["sha"] for p in json.loads((P0 / "selection.json").read_text(encoding="utf-8"))["picked"]}
    pop = [a for a in ann if a["verdict"] != "no behaviour change" and a["sha"] not in OUT_OF_SCOPE]
    assert len(pop) == 44, len(pop)
    pool = [a for a in pop if a["sha"] not in FORCED_DEV]
    strata: dict[str, list[dict]] = defaultdict(list)
    for a in pool:
        strata[a["missing"]].append(a)
    big = {k: v for k, v in strata.items() if len(v) >= 2}
    singles = [a for k, v in strata.items() if len(v) < 2 for a in v]
    alloc = {k: max(1, round(HELD * len(v) / len(pool))) for k, v in sorted(big.items())}
    alloc["singletons"] = HELD - sum(alloc.values())
    groups = {**{k: v for k, v in big.items()}, "singletons": singles}
    rng = random.Random(SEED)
    held: list[str] = []
    for k in sorted(groups):
        members = sorted(a["sha"] for a in groups[k])
        held += sorted(rng.sample(members, alloc[k]))
    by = {a["sha"]: a for a in pop}
    rows = []
    for a in pop:
        rows.append({"sha": a["sha"], "full": full[a["sha"]], "date": a["date"], "subject": a["subject"],
                     "phase0_verdict": a["verdict"], "missing": a["missing"],
                     "set": "held-out" if a["sha"] in held else "dev",
                     "why_dev": FORCED_DEV.get(a["sha"], "")})
    data = {
        "seed": SEED, "held_out_size": HELD, "population": len(pop),
        "excluded_out_of_scope": OUT_OF_SCOPE,
        "excluded_no_behaviour_change": [a["sha"] for a in ann if a["verdict"] == "no behaviour change"],
        "forced_dev": FORCED_DEV,
        "allocation": alloc,
        "held_out": sorted(held, key=lambda s: [r["sha"] for r in rows].index(s)),
        "dev": [r["sha"] for r in rows if r["set"] == "dev"],
        "commits": rows,
    }
    assert len(held) == HELD and all(h in by for h in held)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8", newline="\n")
    print("allocation", alloc)
    print("held-out", data["held_out"])
    print("dev", len(data["dev"]))
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
