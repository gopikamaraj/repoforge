"""Specgen Stage 4: shape recall of the 27 encodable dev specs (real click commits) against the enumerator.

Shape = filters.structure (labelled rule nodes, their edges, the domain they act on), names and values ignored.
For each dev spec: is its shape among the enumerated shapes of any cell (before filters), and among the shapes
that pass the filters; the rank of a found shape under the heuristic within its cell's list; and, for a miss,
the reason (an op or op kind outside the enumerator's catalogue, more rules than the size bound, a task type or
API surface the enumerator does not produce, or a filter). No model call.

Usage: python scripts/research/sg_recall.py <out.json>
"""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

from repoforge.ir.validation import load_feature
from repoforge.specgen import choose as C
from repoforge.specgen import enumerate as E
from repoforge.specgen import filters as F

ROOT = Path(__file__).resolve().parents[2]
REPLAY = ROOT / "docs/research/phase3/evidence/00-baseline-replay"
CATALOGUE = {"validate:range", "validate:length", "validate:regex", "transform:lower", "transform:strip",
             "transform:clamp", "help:extra:attr"}


def main(out: Path) -> int:
    dev = []
    for p in sorted(REPLAY.glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        if d.get("verdict") == "encodable":
            dev.append((p.stem, ROOT / d["spec"]))
    filtered = json.loads((ROOT / ".repoforge/specgen-filter-all.json").read_text(encoding="utf-8"))
    enum: dict[frozenset, list[tuple[str, object]]] = collections.defaultdict(list)
    for cell in E.all_cells():
        for cand in E.enumerate_cell(cell):
            st = frozenset(F.structure(F.feature_of(E.fill(cand, E.default_choices(cand)))))
            enum[st].append((cand.shape.id, cell))
    h = C.Heuristic()
    rows = []
    for cid, spec in dev:
        f = load_feature(spec)
        st = frozenset(F.structure(f))
        labels = {s for s in st if "->" not in s and "@" not in s}
        hits = enum.get(st, [])
        passed = [(sid, cell) for sid, cell in hits if (filtered.get(sid) or {}).get("rejected_by") is None]
        row = {"commit": cid, "spec": spec.relative_to(ROOT).as_posix(), "kind": f.kind,
               "api": bool(f.api), "rules": len(F.rule_nodes(f)), "labels": sorted(labels),
               "enumerated": bool(hits), "passes_filters": bool(passed), "shapes": sorted({s for s, _ in hits})}
        if passed:
            sid, cell = passed[0]
            listed = [c for c in E.enumerate_cell(cell)
                      if (filtered.get(c.shape.id) or {}).get("rejected_by") is None]
            row["heuristic_rank"] = h.rank_shapes(listed).index(sid) + 1
            row["of"] = len(listed)
        elif hits:
            row["miss"] = "filtered: " + ", ".join(sorted({f"{(filtered.get(s) or {}).get('rejected_by')}"
                                                          for s, _ in hits}))
        else:
            reasons = []
            if f.kind != "feature":
                reasons.append(f"task type {f.kind}")
            if not f.api or not any(a.kind == "new_parameter" for a in f.api):
                reasons.append("no new keyword (changed behaviour)")
            missing = sorted(labels - CATALOGUE)
            if missing:
                reasons.append("ops outside the catalogue: " + ", ".join(missing))
            if len(F.rule_nodes(f)) > 3:
                reasons.append(f"{len(F.rule_nodes(f))} rules > size bound 3")
            if not reasons:
                reasons.append("same ops, different composition or parameter domain")
            row["miss"] = "; ".join(reasons)
        rows.append(row)
    found = sum(r["enumerated"] for r in rows)
    kept = sum(r["passes_filters"] for r in rows)
    res = {"dev_specs": len(rows), "enumerated": found, "passes_filters": kept,
           "recall_enumerated": round(found / len(rows), 3), "recall_filtered": round(kept / len(rows), 3),
           "rows": rows,
           "miss_reasons": collections.Counter(r.get("miss", "").split(":")[0] for r in rows if r.get("miss"))}
    out.write_text(json.dumps(res, indent=1, default=str) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "rows"}, indent=1, default=str))
    for r in rows:
        print(r["commit"], r["kind"], "api" if r["api"] else "-", r["rules"], r["labels"], "->",
              "FOUND" if r["enumerated"] else r.get("miss"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1])))
