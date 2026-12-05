"""Release Stage 2: the strict duplicate score of every task against every accepted contract, on current references.

For each contract under ``contracts/**`` (the factory's inputs, after the release rebuild), and each other contract:
the function-level Jaccard of the functions the two references touch (``packaging.variation.measure``), and the
changed-line Jaccard with fresh identifiers normalised (``scripts/research/p2_d7.py``), exactly as the round-2 strict
gate computes them (SG2-D16). ``S_site = max`` of the two; a pair is a strict duplicate when ``S_site >= 0.5``.
Where both tasks have an IR spec, the pre-registered S_struct and S_behav are added for information (PREREG.md).

    python scripts/release/nearest.py <out.json>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from repoforge.contracts.loader import load_contract
from repoforge.ir import load_feature
from repoforge.packaging.variation import jaccard, measure
from repoforge.specgen import similarity as SIM
from repoforge.specgen.run import ROOT, THRESHOLD, _p2_d7

PIN = ROOT / "workspace" / "click-pin"


def main() -> None:
    d7 = _p2_d7()
    dirs = sorted({c.parent for c in ROOT.glob("contracts/**/contract.toml")
                   if not c.parent.name.endswith(".prev")})  # a rebuild's temporary backup is not a contract
    facts = {}
    for c in dirs:
        name = c.relative_to(ROOT / "contracts").as_posix()
        ct = load_contract(c)
        diff = ct.read(ct.contract.reference_patch).decode("utf-8")
        spec = c / "spec.ir.yaml"
        facts[name] = {"fns": set(measure([c], PIN)[0].functions), "lines": d7.line_elements(diff, ct.contract.repo.commit),
                       "feature": load_feature(spec) if spec.is_file() else None}
    out = {"threshold": THRESHOLD, "tasks": {}}
    for a, fa in facts.items():
        rows = []
        for b, fb in facts.items():
            if a == b:
                continue
            f, ln = jaccard(fa["fns"], fb["fns"]), jaccard(fa["lines"], fb["lines"])
            row = {"against": b, "function_level": round(f, 3), "changed_line": round(ln, 3),
                   "s_site": round(max(f, ln), 3), "strict_duplicate": max(f, ln) >= THRESHOLD}
            if fa["feature"] is not None and fb["feature"] is not None:
                sc = SIM.score(max(f, ln), fa["feature"], fb["feature"])
                row.update(s_struct=None if sc.s_struct is None else round(sc.s_struct, 3),
                           s_behav=None if sc.s_behav is None else round(sc.s_behav, 3))
            rows.append(row)
        rows.sort(key=lambda r: (-r["s_site"], -(r.get("s_behav") or 0), r["against"]))
        out["tasks"][a] = {"functions": sorted(fa["fns"]), "nearest": rows[0] if rows else None,
                           "strict_duplicates": [r["against"] for r in rows if r["strict_duplicate"]],
                           "max_s_struct": max((r.get("s_struct") or 0 for r in rows), default=0),
                           "max_s_behav": max((r.get("s_behav") or 0 for r in rows), default=0),
                           "rows": rows}
    Path(sys.argv[1]).write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    for a, t in out["tasks"].items():
        n = t["nearest"]
        print(f"{a:45s} nearest {n['against']:45s} s_site {n['s_site']:.3f} dups={t['strict_duplicates']}")


if __name__ == "__main__":
    main()
