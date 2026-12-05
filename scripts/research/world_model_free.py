"""Rebuild every model-free output of the world engine from the cache and the decision log (no model, no network).

Stage 2 (replay), Stage 3 (partial replay), Stage 4 (mechanical fits), Stage 5 (gap ranking, no scenarios),
Stage 6(c) (deterministic free-text filter) and the Stage 8 proxy. Used by Stage 9 to show byte-identical rebuilds.
"""

from __future__ import annotations

import json
import random
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from repoforge.world import fit as FT  # noqa: E402
from repoforge.world import gaps as GP  # noqa: E402
from repoforge.world import guard as G  # noqa: E402
from repoforge.world import stage2, stage3, stage5  # noqa: E402
from repoforge.world.schema import WorldGraph, canonical_json  # noqa: E402
from repoforge.world.stage4 import quotes_of  # noqa: E402

W = ROOT / "world"
CLICK = ROOT / "workspace" / "click-full"


def stage6_filter() -> None:
    pol = G.load_policy(W / "policy.toml")
    g = WorldGraph.load(W / "graph")
    flagged, n, eff = [], 0, {}
    for c in g.capabilities:
        texts = {"name": c.name, "description": c.description,
                 "rule": f"{c.rule.given} | {c.rule.when} | {c.rule.then}",
                 "examples": " | ".join(x.input + " -> " + x.outcome for x in c.examples)}
        for k, t in texts.items():
            n += 1
            h = G.filter_text(t, pol)
            if h:
                flagged.append({"capability": c.id, "field": k, "text": t[:300], "hits": h})
        for t in c.effect_tags:
            eff[t] = eff.get(t, 0) + 1
    rej = [c.id for c in g.capabilities if G.reject_reason(c.effect_tags, pol)]
    s6 = {"texts_checked": n, "flagged": len(flagged), "by_hit": {}, "effect_tag_counts": dict(sorted(eff.items())),
          "capabilities_rejected_by_effect": len(rej), "capabilities": len(g.capabilities), "classifier": "not run (model paused)"}
    for f in flagged:
        for h in f["hits"]:
            s6["by_hit"][h] = s6["by_hit"].get(h, 0) + 1
    (W / "review").mkdir(exist_ok=True)
    (W / "review" / "capabilities.json").write_text(canonical_json(flagged), encoding="utf-8", newline="\n")
    (W / "review" / "summary.json").write_text(canonical_json(s6), encoding="utf-8", newline="\n")


def stage8_proxy() -> None:
    g = WorldGraph.load(W / "graph")
    fit = json.loads((W / "fits" / "click-7.1.2.json").read_text(encoding="utf-8"))
    gp = json.loads((W / "gaps" / "click-7.1.2.json").read_text(encoding="utf-8"))
    caps = [c for c in g.capabilities if c.domain_id in fit["domains"]]
    later = {c.id: GP.upstream_later(CLICK, fit["pin"], FT.terms_for(c, quotes_of(g, c)), ["src/click"]).get("later",
                                                                                                          False)
             for c in caps}
    order = [x["capability"] for x in gp["gaps"]]
    res = {"pin": fit["pin"], "domain_capabilities": len(caps), "flagged_later_among_all": sum(later.values()),
           "base_rate": round(sum(later.values()) / len(later), 4), "gaps_ranked": len(order)}
    rnd = sorted(later)
    random.Random(20261201).shuffle(rnd)
    for k in (10, 30):
        res[f"engine_top{k}"] = {"later": sum(later[c] for c in order[:k]), "of": len(order[:k])}
        res[f"random_top{k}"] = {"later": sum(later[c] for c in rnd[:k]), "of": len(rnd[:k])}
    res["later_capabilities"] = sorted(c for c, v in later.items() if v)
    (W / "realism-proxy.json").write_text(canonical_json(res), encoding="utf-8", newline="\n")


def main() -> None:
    stage2.run("replay")
    stage3.run("replay", 5, partial=True)
    subprocess.run([sys.executable, str(ROOT / "scripts" / "research" / "world_fits.py")], check=True, cwd=ROOT)
    for t, ad, full, src in [("click", "click", CLICK, ["src/click"]), ("zod", None, None, []),
                             ("blind-entity-framework-core", None, None, []),
                             ("click-7.1.2", "click", CLICK, ["src/click"])]:
        stage5.run(t, mode="replay", full_clone=full, src_paths=src, scenarios=0, adapter=ad, fit_name=t)
    stage6_filter()
    stage8_proxy()


if __name__ == "__main__":
    main()
