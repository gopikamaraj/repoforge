"""Stage 8: recall@10/30/100 of click's 27 real 8.0-8.5.1 features among the gaps at 7.1.2, with baselines."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from repoforge.world import paths as P  # noqa: E402
from repoforge.world import realism as R  # noqa: E402
from repoforge.world.schema import WorldGraph, canonical_json  # noqa: E402


def main() -> None:
    m = P.model("replay" if "--replay" in sys.argv else "live")
    g = WorldGraph.load(P.GRAPH)
    fit = json.loads((P.WORLD / "fits" / "click-7.1.2.json").read_text(encoding="utf-8"))
    gp = json.loads((P.WORLD / "gaps" / "click-7.1.2.json").read_text(encoding="utf-8"))
    entries = json.loads((ROOT / "docs" / "research" / "specgen2" / "range" / "entries.json").read_text(encoding="utf-8"))["selected"]
    labels = json.loads((ROOT / "docs" / "research" / "specgen2" / "range" / "labels.json").read_text(encoding="utf-8"))
    caps = sorted((c for c in g.capabilities if c.domain_id in fit["domains"]), key=lambda c: c.id)
    matched, bad = R.match_entries(m, entries, caps, "click-8x")
    order = [x["capability"] for x in gp["gaps"]]
    rank = {c: i + 1 for i, c in enumerate(order)}
    status = {r["capability"]: r["status"] for r in fit["map"]}
    rejected = {r["capability"] for r in gp["rejected_forbidden"]}
    eng = R.recall(order, matched)
    rnd = R.recall(R.random_order([c.id for c in caps], 20261201), matched)
    in_range = {e for e, l in labels.items() if l["verdict"] not in ("out of range", "needs a new op")}
    enum = {f"@{k}": {"hits": 0 if not in_range else len(in_range), "of": len(entries),
                      "recall": round(len(in_range) / len(entries), 4)} for k in (10, 30, 100)}
    ev = {e.id: e for e in g.evidence}
    dated = {}
    for e in g.edges:
        if getattr(e, "kind", "") == "has":
            dated.setdefault(e.capability, []).extend(ev[x].date for x in e.evidence_ids
                                                      if getattr(ev.get(x), "date", None))
    leak = {e: c for e, c in matched.items() if c != "none" and dated.get(c)}
    res = {"pin": fit["pin"], "entries": len(entries), "capabilities_listed": len(caps), "gaps_ranked": len(order),
           "matched": matched, "matched_count": sum(1 for c in matched.values() if c != "none"),
           "engine": eng, "random": rnd, "enumerator": enum,
           "engine_leakage_filtered": R.recall(order, leak), "dated_matches": len(leak),
           "reasons": {k: R.reasons(matched, rank, status, rejected, k) for k in (10, 30, 100)},
           "invalid_answers": bad}
    (P.WORLD / "realism.json").write_text(canonical_json(res), encoding="utf-8", newline="\n")
    print(json.dumps({k: res[k] for k in ("matched_count", "invalid_answers", "dated_matches")}),
          {k: {kk: vv["hits"] for kk, vv in res[k].items()} for k in ("engine", "random", "enumerator")})


if __name__ == "__main__":
    main()
