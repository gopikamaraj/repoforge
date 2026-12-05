"""Stage 7.1: map the top gaps of a target onto IR shapes (LLM-Modulo) and rank the catalogue gaps.

Usage: world_map.py <target> [--top N] [--replay]
Writes world/mappings/<target>.json.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from repoforge.specgen import enumerate as E  # noqa: E402
from repoforge.world import mapping as M  # noqa: E402
from repoforge.world import paths as P  # noqa: E402
from repoforge.world.schema import WorldGraph, canonical_json  # noqa: E402


def main() -> None:
    args = sys.argv[1:]
    target = args[0]
    top = int(args[args.index("--top") + 1]) if "--top" in args else 20
    m = P.model("replay" if "--replay" in args else "live")
    g = WorldGraph.load(P.GRAPH)
    caps = {c.id: c for c in g.capabilities}
    gaps = json.loads((P.WORLD / "gaps" / f"{target}.json").read_text(encoding="utf-8"))
    chosen = [x for x in gaps["gaps"] if x["novel"] and "upstream_later" not in x["flags"]][:top]
    rows, bad = [], 0
    for x in chosen:
        mp, b = M.map_capability(m, caps[x["capability"]], E, target)
        bad += b
        rows.append({"capability": mp.capability, "name": x["name"], "family": x["family"], "gap_rank": x["rank"],
                     "accepted": mp.accepted, "target": mp.target, "rules": mp.rules, "probes": mp.probes,
                     "results": mp.results, "missing": mp.missing, "reasons": mp.reasons})
    blocked = Counter(r["missing"] for r in rows if not r["accepted"] and r["missing"])
    out = {"target": target, "gaps_considered": len(chosen), "accepted": sum(r["accepted"] for r in rows),
           "invalid_answers": bad, "mappings": rows,
           "catalogue_gaps": [{"missing": k, "blocks": v,
                               "capabilities": [r["name"] for r in rows if r["missing"] == k and not r["accepted"]]}
                              for k, v in sorted(blocked.items(), key=lambda kv: (-kv[1], kv[0]))]}
    (P.WORLD / "mappings").mkdir(parents=True, exist_ok=True)
    (P.WORLD / "mappings" / f"{target}.json").write_text(canonical_json(out), encoding="utf-8", newline="\n")
    print(json.dumps({k: out[k] for k in ("gaps_considered", "accepted", "invalid_answers")}),
          [(r["name"][:40], r["accepted"], r["target"], r["rules"], r["missing"]) for r in rows])


if __name__ == "__main__":
    main()
