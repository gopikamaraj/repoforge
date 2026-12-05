"""Round 2: score every task that passed the run's strict gate against round 1's generated tasks (rebuilt in Stage 0).

The run's gate compared against the contracts under ``contracts/`` plus the tasks published earlier in the run.
Round 1's five generated tasks are not under ``contracts/`` in this worktree, so this script applies the same two
gates (the strict gate, which binds, and the pre-registered measure at tau = 0.2, information only) against them.

    python scripts/research/sg2_vs_round1.py <stage0 contract dir>... -- <round 2 contract dir>...
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from repoforge.contracts.loader import load_contract
from repoforge.ir import load_feature
from repoforge.packaging.variation import jaccard, measure
from repoforge.specgen import enumerate as E
from repoforge.specgen import similarity as SIM
from repoforge.specgen.run import ROOT, THRESHOLD, _p2_d7

PIN = ROOT / "workspace" / f"{E.PIN['adapter']}-pin"


def facts(c: Path) -> dict:
    d7 = _p2_d7()
    ct = load_contract(c)
    return {"dir": c.resolve(), "fns": set(measure([c], PIN)[0].functions),
            "lines": d7.line_elements(ct.read(ct.contract.reference_patch).decode("utf-8"), ct.contract.repo.commit),
            "feature": load_feature(c / "spec.ir.yaml") if (c / "spec.ir.yaml").is_file() else None}


def main() -> None:
    i = sys.argv.index("--")
    old = [facts(Path(p)) for p in sys.argv[1:i]]
    new = [facts(Path(p)) for p in sys.argv[i + 1:]]
    out = []
    for n in new:
        rows = []
        for o in old:
            if o["dir"] == n["dir"]:
                continue
            f, ln = jaccard(n["fns"], o["fns"]), jaccard(n["lines"], o["lines"])
            sc = SIM.score(max(f, ln), n["feature"], o["feature"])
            rows.append({"against": o["dir"].relative_to(ROOT).as_posix(), "function_level": round(f, 3),
                         "changed_line": round(ln, 3), "strict_duplicate": f >= THRESHOLD or ln >= THRESHOLD,
                         "s_site": round(sc.s_site, 3),
                         "s_struct": None if sc.s_struct is None else round(sc.s_struct, 3),
                         "s_behav": None if sc.s_behav is None else round(sc.s_behav, 3),
                         "prereg_duplicate_tau_0_2": sc.prereg(0.2)})
        out.append({"task": n["dir"].relative_to(ROOT).as_posix(), "functions": sorted(n["fns"]),
                    "strict_passed_vs_round1": not any(r["strict_duplicate"] for r in rows),
                    "prereg_passed_vs_round1": not any(r["prereg_duplicate_tau_0_2"] for r in rows), "rows": rows})
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
