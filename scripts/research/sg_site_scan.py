"""For each shape that reaches the duplicate filter: the top-3 distinct sites per needed code kind (generator order),
and the best/worst function-level Jaccard over every combination of those sites against existing tasks."""
import itertools
import json
import sys
from pathlib import Path

from repoforge.advisor import create
from repoforge.advisor.run import _site_name, generate
from repoforge.specgen import enumerate as E
from repoforge.specgen import filters as F

K = 3
ctx = F.Context()
verdicts = json.loads(Path("docs/research/specgen/evidence/filter-all-shapes-v1.json").read_text(encoding="utf-8"))
reach = {s for s, v in verdicts.items() if v["rejected_by"] in ("duplicate", None)}
existing = ctx.existing_sites()
cands = {}
for cell in E.all_cells():
    for c in E.enumerate_cell(cell):
        cands.setdefault(c.shape.id, c)
out = {}
for sid in sorted(reach):
    c = cands[sid]
    f = F.feature_of(E.fill(c, E.default_choices(c)))
    index, sites, cl = generate(f, ctx.checkout, ctx.advisor_adapter)
    d = create.declarations(f, ctx.advisor_adapter)
    need = {"new-kwarg": len(d.kwargs), "check-attr": len(d.checks), "transform-attr": len(d.transforms),
            "help-append": len(getattr(d, "helps", []) or [])}
    opts = {}
    for kind, n in need.items():
        if not n:
            continue
        seen = []
        for x in cl:
            if x.template == kind:
                s = f"{getattr(x, 'path', '')}::{_site_name(x, sites, index)}"
                if s not in seen:
                    seen.append(s)
            if len(seen) == (1 if kind == "new-kwarg" else K):
                break
        opts[kind] = seen
    scores = []
    for combo in itertools.product(*opts.values()):
        st = set(combo)
        scores.append(max(((F.jaccard(st, e), n) for n, e in existing.items()), default=(0, "")) + (sorted(st),))
    best, worst = min(scores), max(scores)
    out[sid] = {"opts": opts, "best": best[:2], "best_sites": best[2], "worst": worst[:2],
                "structure": verdicts[sid]["duplicate"]["structure"] if verdicts[sid]["duplicate"] else None}
    print(f"{sid:55s} best {best[0]:.3f} ({best[1]})  worst {worst[0]:.3f} ({worst[1]})", flush=True)
Path(sys.argv[1]).write_text(json.dumps(out, indent=1), encoding="utf-8")
