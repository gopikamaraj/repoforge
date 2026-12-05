"""Stage 6(c): the model classifier over free text (capability descriptions, scenarios), next to the deterministic
filter. Anything either one flags goes to world/review/ and never into a task. This is a filter, not a proof."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from repoforge.world import guard as G  # noqa: E402
from repoforge.world import paths as P  # noqa: E402
from repoforge.world.schema import WorldGraph, canonical_json  # noqa: E402


def main() -> None:
    m = P.model("replay" if "--replay" in sys.argv else "live")
    pol = G.load_policy(P.WORLD / "policy.toml")
    labels = pol["freetext"]["labels"]
    g = WorldGraph.load(P.GRAPH)
    items: list[tuple[str, str, str]] = []  # (id, kind, text)
    for c in sorted(g.capabilities, key=lambda c: c.id):
        items.append((c.id, "capability", f"{c.name}. {c.description}"))
    for t in ("click", "zod", "blind-entity-framework-core"):
        d = json.loads((P.WORLD / "gaps" / f"{t}.json").read_text(encoding="utf-8"))
        for x in d["gaps"]:
            if x.get("scenario"):
                items.append((x["scenario"]["id"], "scenario", x["scenario"]["text"]))
    out, bad = [], 0
    for i in range(0, len(items), 10):
        chunk = items[i:i + 10]
        keyed = [(f"t{j + 1}", t) for j, (_, _, t) in enumerate(chunk)]
        ans, b = G.classify(m, keyed, labels, f"{i // 10:03d}")
        bad += b
        for j, (iid, kind, text) in enumerate(chunk):
            lab = ans.get(f"t{j + 1}", "unanswered")
            out.append({"id": iid, "kind": kind, "label": lab, "filter": G.filter_text(text, pol), "text": text[:300]})
    flagged = [o for o in out if o["label"] != "ok" or o["filter"]]
    (P.WORLD / "review").mkdir(exist_ok=True)
    (P.WORLD / "review" / "freetext.json").write_text(canonical_json(flagged), encoding="utf-8", newline="\n")
    from collections import Counter

    s = {"texts": len(out), "by_kind": dict(Counter(o["kind"] for o in out)),
         "labels": dict(sorted(Counter(o["label"] for o in out).items())),
         "filter_flagged": sum(1 for o in out if o["filter"]), "classifier_flagged": sum(1 for o in out if o["label"] != "ok"),
         "flagged_either": len(flagged), "invalid_answers": bad}
    (P.WORLD / "review" / "freetext-summary.json").write_text(canonical_json(s), encoding="utf-8", newline="\n")
    print(json.dumps(s))


if __name__ == "__main__":
    main()
