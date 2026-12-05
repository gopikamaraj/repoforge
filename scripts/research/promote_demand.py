"""Stage 1 driver: collect demand items, propose groups, let the model choose merges by id, score, choose, split.

Usage: python scripts/research/promote_demand.py [--live | --replay]

Writes ``promote/demand/{items,groups,choice}.json``. Example values and case tables are read only to compute their
shapes; no value is written or printed. The held-out item's id is the only thing recorded about it.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from repoforge.promote import demand as D
from repoforge.promote import paths as P
from repoforge.world import paths as WP
from repoforge.world.extract import effect_tags, load_lexicon
from repoforge.world.schema import WorldGraph, canonical_json

# Model-led tasks: local-flow tasks ACCEPTED in Harbor (Step 3b, Step 3c), read with `git show` only.
LOCAL_FLOW = [
    {"id": "task:step3b:format-help-list", "branch": "step3b-local-flow",
     "contract": "contracts/click/generated/format-help-list",
     "validation": "docs/evidence/step3b/validations/click-format-help-list/20261125T162936Z-81b3be/summary.md"},
    {"id": "task:step3c:format-help-list", "branch": "step3c-localflow-tuning",
     "contract": "contracts/click/generated-step3c/format-help-list",
     "validation": "docs/evidence/step3c/validations/click-format-help-list/20261126T145359Z-6d2c00/summary.md"},
]


def show(branch: str, path: str) -> str:
    return subprocess.run(["git", "show", f"{branch}:{path}"], cwd=P.ROOT, capture_output=True, text=True,
                          encoding="utf-8", check=True).stdout


def world_items(eff: dict) -> list[dict]:
    g = WorldGraph.load(WP.GRAPH)
    caps = {c.id: c for c in g.capabilities}
    m = json.loads((P.ROOT / "world" / "mappings" / "click.json").read_text(encoding="utf-8"))
    out = []
    for r in m["mappings"]:
        c = caps[r["capability"]]
        attempted = bool(r.get("rules")) or r.get("target") not in (None, "", "none")
        text = f"{c.name}. given {c.rule.given}; when {c.rule.when}; then {c.rule.then}"
        out.append({"id": "world:" + c.id, "source": "world-rejected" if attempted else "world-gap",
                    "name": c.name, "text": text, "effects": sorted(set(c.effect_tags)), "verified": False,
                    "world_missing_label": r.get("missing"), "world_gap_rank": r.get("gap_rank"),
                    "ref": {"graph": "world/graph", "capability": c.id},
                    "shape": D.shape_of([(e.input, e.outcome) for e in c.examples])})
    return out


def task_items(eff: dict) -> list[dict]:
    out = []
    for t in LOCAL_FLOW:
        lf = json.loads(show(t["branch"], t["contract"] + "/local_flow.json"))
        head = show(t["branch"], t["validation"]).splitlines()[0]
        api = lf["api"][0]
        rules = " ".join(f"given {r['given']}; when {r['when']}; then {r['then']}" for r in lf["rules"])
        text = f"{lf['idea']['title']}. {api.get('summary', '')}. {rules}"
        ex = [(c["expr"], json.dumps(c["expect"])) for c in lf["cases"]]
        out.append({"id": t["id"], "source": "model-led-task", "name": lf["idea"]["title"], "text": text,
                    "effects": sorted(effect_tags(text, [], eff)), "verified": "ACCEPTED" in head,
                    "verdict_line": head, "ref": t, "shape": D.shape_of(ex), "cases": len(lf["cases"])})
    return out


MERGE_SYSTEM = ("You group missing behaviours of a software library. Answer with one JSON object that matches the "
                "schema, nothing else. Use only the group ids listed.")


def ask_merges(groups: list[dict], items: dict, mode: str) -> list[list[str]]:
    m = P.model(mode)
    lines = []
    for g in groups:
        names = "; ".join(items[i]["name"] for i in g["items"])
        lines.append(f"{g['id']} ({g['class']}, input {g['input']}): {names}")
    prompt = ("These groups of missing behaviours were proposed by code. Choose merges only where two or more "
              "groups describe the same missing behaviour, so that one new operation would serve all of them. "
              "Answer an empty list if none should merge.\n\n" + "\n".join(lines))
    ids = [g["id"] for g in groups]
    schema = {"type": "object", "required": ["merges"], "additionalProperties": False, "properties": {
        "merges": {"type": "array", "maxItems": 5, "items": {"type": "array", "minItems": 2, "maxItems": 4,
                                                              "items": {"type": "string", "enum": ids}}}}}
    a = m.ask(stage="s1", purpose="demand:merges", system=MERGE_SYSTEM, prompt=prompt, schema=schema,
              check=lambda d: None, max_tokens=300)
    return a.data["merges"] if a.ok else []


def main() -> int:
    mode = "replay" if "--replay" in sys.argv else "live"
    lex = load_lexicon(P.DATA / "lexicon.json")
    eff = load_lexicon(P.ROOT / "world" / "effects.json")
    items = world_items(eff) + task_items(eff)
    by_id = {it["id"]: it for it in items}
    groups = D.propose_groups(items, lex)
    merges = ask_merges(groups, by_id, mode)
    groups2, merge_log = D.apply_merges(groups, merges)
    for g in groups2:
        g["score"] = D.score(g, by_id, lex)
    # Reference only: the world engine's own missing-behaviour labels as groups (the model's loose labels).
    label_groups = {}
    for it in items:
        if it["source"].startswith("world"):
            label_groups.setdefault(it["world_missing_label"], []).append(it["id"])
    ref = [{"id": f"label:{k}", "items": sorted(v)} for k, v in sorted(label_groups.items())]
    for g in ref:
        g["score"] = D.score(g, by_id, lex)
    chosen, single = D.choose(groups2)
    held = D.held_out(chosen)
    out = P.DATA / "demand"
    out.mkdir(parents=True, exist_ok=True)
    (out / "items.json").write_text(canonical_json(items), encoding="utf-8", newline="\n")
    (out / "groups.json").write_text(canonical_json({"proposed": groups, "model_merges": merges,
                                                     "merge_log": merge_log, "groups": groups2,
                                                     "reference_label_groups": ref,
                                                     "weights": {"items": D.W_ITEMS, "verified": D.W_VERIFIED,
                                                                 "size": D.W_SIZE, "lean": D.W_LEAN}}),
                                     encoding="utf-8", newline="\n")
    (out / "choice.json").write_text(canonical_json({"group": chosen["id"], "single_item_exception": single,
                                                     "held_out": held, "seed": D.SEED,
                                                     "items": chosen["items"], "score": chosen["score"]}),
                                     encoding="utf-8", newline="\n")
    for g in sorted(groups2, key=lambda g: -g["score"]["score"]):
        print(g["id"], g["score"], len(g["items"]))
    print("reference label groups:")
    for g in ref:
        print(" ", g["id"], g["score"])
    print("merges:", merge_log)
    print("CHOSEN:", chosen["id"], "single-item exception:" if single else "", "held-out:", held)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
