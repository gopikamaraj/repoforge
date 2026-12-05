"""Phase 4 Stage 1: candidate-site recall, no model.

For each item with a ground-truth file (p4_truth.py), list the candidate sites at the commit's parent and check which
true sites are in the list. Site = (path, qualname). Recall is reported per true site (micro) and per item (every true
site of the item listed). Each miss gets a cause: not reachable from the entries, reachable but ranked out of the list,
a class body or module level the walk does not reach, a new file.

Usage: python scripts/research/p4_recall.py <E1|E2> <dev|heldout> [--limit 50] [--depth 3] [--truth upstream|binding|any]
Writes docs/research/phase4/evidence/01/recall-<set>-<split>.json.
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from repoforge.adapters.click_bindings import advisor as A  # noqa: E402
from repoforge.advisor.candidates import Index, list_sites  # noqa: E402
from repoforge.ir import load_feature  # noqa: E402
from repoforge.synth import replay as R  # noqa: E402

EV = ROOT / "docs" / "research" / "phase4" / "evidence" / "01"


def opt(argv: list[str], name: str, default: str) -> str:
    return argv[argv.index(name) + 1] if name in argv else default


def true_sites(rec: dict, which: str) -> list[dict]:
    t = rec["truth"]
    if which == "any":
        order = ["binding", "upstream"] if rec["set"] == "E1" else ["upstream"]
        for k in order:
            if t.get(k):
                return t[k]
        return []
    return t.get(which) or []


def main(argv: list[str]) -> int:
    which, split = argv[0], argv[1]
    limit, depth = int(opt(argv, "--limit", "50")), int(opt(argv, "--depth", "3"))
    truth_kind = opt(argv, "--truth", "binding" if which == "E1" else "upstream")
    sets = json.loads((ROOT / "docs" / "research" / "phase4" / "sets.json").read_text(encoding="utf-8"))["sets"]
    rows = []
    for sid_ in sets[which][split]:
        tf = EV / "truth" / which / f"{sid_}.json"
        if not tf.is_file():
            rows.append({"id": sid_, "error": "no truth file"})
            continue
        rec = json.loads(tf.read_text(encoding="utf-8"))
        raw = true_sites(rec, truth_kind)
        imports = [s for s in raw if s.get("imports_only")]
        truth, seen = [], set()
        for s in raw:  # a nested def is located by its enclosing indexed function; imports are added by templates
            if s["qualname"] == "<new file>" or s.get("imports_only"):
                continue
            q = s["qualname"].split(".<locals>.")[0]
            if (s["path"], q) not in seen:
                seen.add((s["path"], q))
                truth.append({**s, "qualname": q})
        f = load_feature(ROOT / rec["spec"])
        co = R.checkout(rec["parent"])
        idx = Index(A.package_files(co))
        ents, always = A.entries(f)
        terms = A.terms(f)
        full = list_sites(idx, ents, terms, depth=depth, limit=10 ** 6, always=always)
        listed = full[:max(limit, len(always))] if limit else full
        lkeys = {s.key for s in listed}
        fkeys = {s.key: i for i, s in enumerate(full)}
        hits, misses = [], []
        for t in truth:
            key = f"{t['path']}::{t['qualname']}"
            if key in lkeys:
                hits.append({"site": t["qualname"], "rank": fkeys[key] + 1})
            else:
                cause = ("ranked out (rank %d of %d reachable)" % (fkeys[key] + 1, len(full))) if key in fkeys else \
                    ("module level (imports / constants)" if t["qualname"] == "<module>" else
                     "class body not reached" if "." not in t["qualname"] and key in idx.funcs and
                     idx.funcs[key].kind == "class" else
                     "not reachable from the entries" if key in idx.funcs else "not in the index")
                misses.append({"site": t["qualname"], "path": t["path"], "cause": cause})
        rows.append({"id": sid_, "truth": [t["qualname"] for t in truth], "imports_only": len(imports),
                     "hits": hits, "misses": misses,
                     "listed": len(listed), "reachable": len(full), "entries": ents, "always": always,
                     "all_covered": not misses and bool(truth)})
        print(sid_, f"{len(hits)}/{len(truth)}", "listed", len(listed), "reachable", len(full),
              [m["site"] + ": " + m["cause"] for m in misses], flush=True)
    n_true = sum(len(r.get("truth", [])) for r in rows)
    n_hit = sum(len(r.get("hits", [])) for r in rows)
    sizes = [r["listed"] for r in rows if "listed" in r]
    summ = {"set": which, "split": split, "truth": truth_kind, "limit": limit, "depth": depth,
            "site_recall": round(n_hit / n_true, 3) if n_true else None, "true_sites": n_true, "hit": n_hit,
            "items_all_covered": sum(1 for r in rows if r.get("all_covered")), "items": len(rows),
            "list_median": statistics.median(sizes) if sizes else None,
            "list_p90": sorted(sizes)[int(0.9 * (len(sizes) - 1))] if sizes else None}
    print(json.dumps(summ))
    (EV / f"recall-{which}-{split}.json").write_text(json.dumps({"summary": summ, "rows": rows}, indent=1) + "\n",
                                                    encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script

    raise SystemExit(run_script(__file__, main))
