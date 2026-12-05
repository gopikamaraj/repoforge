"""Phase 4: is the known fix itself a candidate? For each item, the known patch (E1: the binding's; E2: upstream) is
applied to the parent; a candidate counts as the fix when its module equals the patched module up to formatting
(``ast.dump``). Single-file fixes only (a candidate edits one file). No oracle, no model: classifies failures into
"the fix is generated (rank r in the generator's order; rank among its site's candidates)" and "the fix is not
generated (missing template, fill or multi-site)".

Usage: python scripts/research/p4_exact.py <E1|E2> <dev|heldout> [id ...]
Writes docs/research/phase4/evidence/01/exact-<set>-<split>.json.
"""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts" / "research"))

from p4_combo import apply_patch_files  # noqa: E402
from repoforge.adapters.click_bindings import advisor as A  # noqa: E402
from repoforge.advisor.candidates import Index, list_sites  # noqa: E402
from repoforge.advisor.templates import enumerate_candidates, materialize  # noqa: E402
from repoforge.advisor.truth import sites_of_diff, old_reader  # noqa: E402,F401
from repoforge.ir import load_feature  # noqa: E402
from repoforge.synth import replay as R  # noqa: E402

EV = ROOT / "docs" / "research" / "phase4" / "evidence" / "01"


def norm(src: str) -> str | None:
    try:
        return ast.dump(ast.parse(src))
    except SyntaxError:
        return None


def main(argv: list[str]) -> int:
    which, split = argv[0], argv[1]
    sets = json.loads((ROOT / "docs" / "research" / "phase4" / "sets.json").read_text(encoding="utf-8"))["sets"]
    rows = []
    for item_id in argv[2:] or sets[which][split]:
        f = load_feature(ROOT / sets[which]["items"][item_id]["spec"])
        co = R.checkout(R.parent(R.full_sha(f.repo.commit)))
        tr = json.loads((EV / "truth" / which / f"{item_id}.json").read_text(encoding="utf-8"))
        known = (tr.get("binding") or {}).get("patch") or (tr.get("upstream_diff") if which == "E2" else None)
        row: dict = {"id": item_id}
        if not known:
            row["status"] = "no known patch"
            rows.append(row)
            print(json.dumps(row), flush=True)
            continue
        files = A.package_files(co)
        kf = {p: s for p, s in apply_patch_files(co, known, files).items() if p.startswith("src/")}
        row["files_changed"] = len(kf)
        idx = Index(files)
        ents, always = A.entries(f)
        terms = A.terms(f)
        sites = list_sites(idx, ents, terms, limit=50, always=always)
        qn = {s.id: s.qualname for s in sites}
        key = "binding" if which == "E1" else "upstream"
        truth_sites = {s["qualname"] for s in (tr.get("truth") or {}).get(key, []) if not s.get("imports_only")}
        row["truth_sites"] = sorted(truth_sites)
        if len(kf) != 1:
            row["status"] = "multi-file fix (not a single candidate)"
            rows.append(row)
            print(json.dumps(row), flush=True)
            continue
        (path, text), = kf.items()
        target = norm(text)
        cands = enumerate_candidates(idx, sites, f, terms, A.raise_fills(f))
        hit = None
        per_site: dict[str, int] = {}
        for i, c in enumerate(cands):
            per_site[c.site] = per_site.get(c.site, 0) + 1
            if c.path != path or (truth_sites and qn[c.site] not in truth_sites):
                continue
            m = materialize(idx, c)
            if m is not None and norm(m.new_source) == target:
                hit = {"rank": i + 1, "site": qn[c.site], "site_rank": next(k for k, s in enumerate(sites)
                                                                         if s.id == c.site) + 1,
                       "rank_in_site": per_site[c.site], "template": c.template, "fills": c.fills}
                break
        row.update(candidates=len(cands), generated=hit is not None, hit=hit,
                   status="generated" if hit else "not generated")
        rows.append(row)
        print(json.dumps(row), flush=True)
    out = EV / f"exact-{which}-{split}.json"
    out.write_text(json.dumps({"rows": rows}, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
