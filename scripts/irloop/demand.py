"""Stage 4 demand (IL-D11): the needs_new_op proposals of the primary pass grouped by purpose (the gap capability they
rest on), scored and split with the promotion code unchanged. The held-out item is fixed here, before any drafting."""

from __future__ import annotations

import json

from repoforge.irloop import common as K
from repoforge.promote import demand as D


def main() -> None:
    lex = K.read_json("promote/lexicon.json")
    rows = K.read_json("docs/research/ir-loop/propose/click-v2/proposals.json")
    effects = {g["capability"]: g["effect_tags"] for g in K.read_json("world/gaps/click.json")["gaps"]}
    items, groups = {}, {}
    for r in rows:
        it = r["item"]
        if it["kind"] != "needs_new_op":
            continue
        cap, op = it["capability_id"], it["new_op"]
        items[r["pid"]] = {"id": r["pid"], "text": op["purpose"] + " " + it["title"],
                           "effects": effects.get(cap, ["pure"]), "verified": False,
                           "shape": D.shape_of([(e["input"], e["output"]) for e in op["examples"]]),
                           "real_gap": bool(it["gap_ids"])}
        groups.setdefault(cap, []).append(r["pid"])
    scored = []
    for cap, ids in sorted(groups.items()):
        g = {"id": "g:" + cap.split(":")[-1], "items": sorted(ids)}
        g["score"] = D.score(g, items, lex)
        scored.append(g)
    biggest = max(len(g["items"]) for g in scored)
    chosen, single = D.choose([g for g in scored if len(g["items"]) == biggest])
    held = D.held_out(chosen)
    out = {"groups": scored, "chosen": chosen["id"], "single_item_exception": single, "held_out": held,
           "calibration": [i for i in chosen["items"] if i != held], "seed": D.SEED}
    K.write(K.RESEARCH / "promotion" / "demand.json", K.dumps(out))
    for g in scored:
        print(g["id"], g["score"])
    print("chosen", chosen["id"], "held-out", held, "calibration", out["calibration"])
    for i in chosen["items"]:
        r = next(x for x in rows if x["pid"] == i)
        print(i, json.dumps(r["item"]["new_op"]))


if __name__ == "__main__":
    main()
