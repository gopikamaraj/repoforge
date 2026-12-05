"""Write docs/research/world/evidence/03-capabilities.md from world/extraction/ and world/graph/ (no model)."""

from __future__ import annotations

import json
import random
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
W = ROOT / "world"


def main() -> None:
    ex = W / "extraction"
    kept = json.loads((ex / "kept.json").read_text(encoding="utf-8"))
    dropped = json.loads((ex / "dropped.json").read_text(encoding="utf-8"))
    merges = json.loads((ex / "merges.json").read_text(encoding="utf-8"))
    rep = json.loads((ex / "report.json").read_text(encoding="utf-8"))
    secs = json.loads((ex / "sections.json").read_text(encoding="utf-8"))
    caps = json.loads((W / "graph" / "capabilities.json").read_text(encoding="utf-8"))
    edges = json.loads((W / "graph" / "edges.json").read_text(encoding="utf-8"))
    inv = json.loads((W / "inventory.json").read_text(encoding="utf-8"))
    evs = {e["id"]: e for e in json.loads((W / "graph" / "evidence.json").read_text(encoding="utf-8"))}
    doms = {d["id"]: d["name"] for d in inv["domains"]}
    has = defaultdict(set)
    for e in edges:
        if e["kind"] == "has":
            has[e["capability"]].add(e["application"])
    L = ["# Stage 3 — capabilities, backed by evidence", "",
         "**Extraction was model-driven. The quotes are verified against the cache by code; the interpretation of "
         "each quote (the capability's name, rule and examples) is the model's and is not verified.**", "",
         f"- Sections read: {sum(len(v) for v in secs.values())} across {len(secs)} applications (at most 5 each, "
         "picked by code: behaviour-dense sections first, at most half from one file).",
         f"- Per-application capabilities returned by the model: {len(kept) + sum(1 for d in dropped if d.get('dropped') != 'INVALID_ANSWER')}; "
         f"kept {len(kept)}, dropped {sum(1 for d in dropped if d.get('dropped') != 'INVALID_ANSWER')}.",
         f"- Sections whose answer was invalid twice: {sum(1 for d in dropped if d.get('dropped') == 'INVALID_ANSWER')}.",
         f"- Canonical capabilities after merging: {rep['canonical']}; evidence quotes: {rep['evidence']}.",
         f"- **Quotes that match the cache verbatim at their offset: {rep['quotes_verified']} of "
         f"{rep['quotes_verified'] + rep['quotes_failed']}** (re-read from the cache after the graph was written).",
         f"- Quotes located only after collapsing whitespace (stored as the exact cached slice): "
         f"{sum(1 for e in kept for q in e['quotes'] if q['how'] == 'whitespace')} of {sum(len(e['quotes']) for e in kept)}.",
         f"- Validator errors on the graph: {len(rep['validator_errors'])}. Invalid model answers (retried): {rep['invalid_answers']}.",
         "", "## Drops by reason code", "", "| Reason | Count |", "|---|---|"]
    for k, v in Counter(d["dropped"] for d in dropped).most_common():
        L.append(f"| {k} | {v} |")
    acc = sum(1 for m in merges if len(m["accepted"]) > 1)
    rej = sum(len(m["rejected"]) for m in merges)
    if rep.get("partial"):
        L[3:3] = ["", f"**Partial: model calls were paused by the owner after 192 extraction calls.** "
                      f"{rep['sections_unread']} of {sum(len(v) for v in secs.values())} picked sections were never "
                      "read, and the merge step (which needs the model) was not run: code's merge candidates are "
                      "recorded, nothing was merged. This graph was rebuilt from the decision log with no model "
                      "(`stage3.run('replay', 5, partial=True)`)."]
    L += ["", "## Merges", "",
          f"- Merge candidate groups proposed by code: {len(merges)}"
          + (" (not shown to the model: paused)." if rep.get("partial") else " groups answered by the model.") +
          " Candidates are components of the token-similarity graph (Jaccard ≥ 0.15, at most 10 members, members from "
          "different applications).",
          f"- Groups the model formed and code accepted (≥ 2 members): {acc}; members code refused because their rule "
          f"kind (error vs value) differed from the representative's: {rej}.",
          f"- Per-application capabilities merged into another: {sum(len(c['sources']) - 1 for c in caps)}.", "",
          "## Capabilities per domain", "", "| Domain | Canonical | With ≥ 2 applications | Families (top 4) |",
          "|---|---|---|---|"]
    by_dom = defaultdict(list)
    for c in caps:
        by_dom[c["domain_id"]].append(c)
    for d in sorted(by_dom):
        cs = by_dom[d]
        fam = Counter(c["family"] for c in cs).most_common(4)
        L.append(f"| {doms.get(d, d)} | {len(cs)} | {sum(1 for c in cs if len(has[c['id']]) >= 2)} | "
                 + ", ".join(f"{f} {n}" for f, n in fam) + " |")
    L += ["", "## Capabilities per application", "", "| Application | Kept | Canonical it has |", "|---|---|---|"]
    per_app = Counter(e["app"] for e in kept)
    has_app = Counter(a for v in has.values() for a in v)
    for a in sorted(x["id"] for x in inv["applications"]):
        L.append(f"| {a} | {per_app.get(a, 0)} | {has_app.get(a, 0)} |")
    L += ["", "## Five random capabilities, in full (seed 20261201)", ""]
    for c in random.Random(20261201).sample(sorted(caps, key=lambda c: c["id"]), min(5, len(caps))):
        L.append(f"### `{c['id']}`")
        L.append(f"- domain `{c['domain_id']}`, family `{c['family']}`, effects {c['effect_tags']}")
        L.append(f"- {c['description']}")
        L.append(f"- given {c['rule']['given']}; when {c['rule']['when']}; then {c['rule']['then']}")
        for x in c["examples"]:
            L.append(f"  - example: `{x['input']}` → `{x['outcome']}`")
        for a in sorted(has[c["id"]]):
            for e in edges:
                if e["kind"] == "has" and e["capability"] == c["id"] and e["application"] == a:
                    for x in e["evidence_ids"]:
                        q = evs[x]
                        L.append(f"  - evidence ({a}): `{q['cache_entry']}` @ {q['offset']}: \"{q['excerpt'][:200]}\"")
        L.append("")
    (ROOT / "docs" / "research" / "world" / "evidence" / "03-capabilities.md").write_text("\n".join(L) + "\n",
                                                                                         encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
