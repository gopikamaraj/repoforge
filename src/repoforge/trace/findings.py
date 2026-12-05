"""First findings from the trace index, as Markdown (``repoforge trace findings``). Every number is a query over the
index; the same views exist in the UI (links given as ``#/view?...`` routes)."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from repoforge.trace import index as tindex
from repoforge.trace import steps as S
from repoforge.ui import api


def _pct(a: float, b: float) -> str:
    return f"{100 * a / b:.0f}%" if b else "-"


def findings(trace_dir: Path | str | None = None, flows: list[str] | None = None) -> str:
    db = tindex.default_path(trace_dir)
    con = tindex.connect(db)
    ctx = {"trace_root": Path(db).parent}
    q = {"flow": ",".join(flows)} if flows else {}
    out: list[str] = []

    runs = api.runs(con, q, ctx)["runs"]
    out += ["## Reconstruction per run", "",
            "| run | flow | units | model calls | accepted | completeness | what is missing |", "|---|---|---|---|---|---|---|"]
    for r in runs:
        miss = "; ".join(r.get("missing") or []) or "-"
        out.append(f"| `{r['run_id']}` | {r['flow']} | {r['units']} | {r['model_calls']} | {r['accepted']} | "
                   f"{(r['completeness'] or 0):.2f} | {miss} |")

    br = api.breaks(con, q, ctx)
    out += ["", "## Top three failure reasons per step", "",
            "A cell (unit x step) counts once, under the reason of its first failing event. UI: `#/breaks`.", "",
            "| step | units entered | passed | failed | top reasons (units) |", "|---|---|---|---|---|"]
    for f in br["funnel"]:
        top = ", ".join(f"`{r}` {n}" for r, n in f["reasons"][:3]) or "-"
        out.append(f"| {f['step']} | {f['entered']} | {f['passed']} | {f['failed']} | {top} |")

    out += ["", "## Code vs model per step", "",
            "Step events by rung: passed / produced. UI: `#/breaks` (lower table).", "",
            "| step | " + " | ".join(S.RUNGS) + " | model share of events |", "|---|" + "---|" * (len(S.RUNGS) + 1)]
    for f in br["funnel"]:
        cells = []
        tot = sum(v["events"] for v in f["rungs"].values())
        for rg in S.RUNGS:
            x = f["rungs"].get(rg)
            cells.append(f"{x['passed']}/{x['events']} ({_pct(x['passed'], x['events'])})" if x else "-")
        m = (f["rungs"].get("model") or {}).get("events", 0)
        out.append(f"| {f['step']} | " + " | ".join(cells) + f" | {_pct(m, tot)} |")

    # cap-hit rate per step (calls whose cap status is known)
    where, args = api._where(q, {"flow": "r.flow"})
    rows = con.execute(f"SELECT coalesce(c.step, '?'), count(*), sum(c.hit_output_cap = 1), "
                       f"sum(c.hit_output_cap IS NOT NULL), sum(c.accepted = 1), sum(c.accepted IS NOT NULL) "
                       f"FROM model_calls c JOIN runs r ON r.run_id = c.run_id WHERE {where} GROUP BY 1", args).fetchall()
    out += ["", "## Model calls per step: output-cap hits and acceptance", "",
            "Cap = the answer ran into `num_predict` (done_reason `length` or tokens_out >= the cap). Accepted = code "
            "accepted the answer. UI: `#/calls?step=...&cap=1`.", "",
            "| step | calls | cap known | cap hits | cap-hit rate | verdict known | accepted | acceptance |",
            "|---|---|---|---|---|---|---|---|"]
    for st, n, cap, capk, acc, acck in sorted(rows, key=lambda r: S.order(r[0])):
        out.append(f"| {st} | {n} | {capk} | {cap} | {_pct(cap or 0, capk or 0)} | {acck} | {acc} | "
                   f"{_pct(acc or 0, acck or 0)} |")

    tpl = api.templates(con, q, ctx)["templates"]
    tpl = [t for t in tpl if t["judged"]]
    tpl.sort(key=lambda t: (t["role"], t["first_seen"] or ""))
    out += ["", "## Acceptance per prompt template", "",
            "Template = role + system prompt + the user prompt's field tags + its answer-format text, so a template "
            "edit starts a new row. Only templates with at least one judged call. UI: `#/templates`.", "",
            "| role | step | template | flows | calls | acceptance | cap-hit | mean tokens in / out | first seen |",
            "|---|---|---|---|---|---|---|---|---|"]
    for t in tpl:
        out.append(f"| {t['role']} | {t['step'] or '?'} | `{t['template'][:10]}` | {t['flows']} | {t['n']} | "
                   f"{_pct(t['accepted'], t['judged'])} ({t['accepted']}/{t['judged']}) | {_pct(t['capped'], t['n'])} | "
                   f"{t['mean_in']:.0f} / {t['mean_out']:.0f} | {(t['first_seen'] or '')[:16]} |")

    cov = api.coverage(con, q, ctx)
    out += ["", "## What would unlock most (top ten)", "",
            "Missing ops and bindings ranked by the distinct non-encodable commits that name them (latest record per "
            "commit across all research runs). UI: `#/coverage`.", "",
            "| # | kind | item | commits blocked | examples |", "|---|---|---|---|---|"]
    for i, u in enumerate(cov["unlock"][:10], 1):
        out.append(f"| {i} | {u['kind']} | `{u['item']}` | {u['commits']} | {', '.join(u['examples'][:6])} |")
    verdicts = Counter(r.get("verdict") for r in cov["replays"])
    out += ["", f"Replayed or classified commits (latest record each): {len(cov['replays'])}; verdicts: "
            + ", ".join(f"{k} {v}" for k, v in verdicts.most_common()) + "."]
    out += ["", "### Ops x repository", "", "| op | repo | best rung | deterministic | search | model | none | tasks | commits |",
            "|---|---|---|---|---|---|---|---|---|"]
    for m in cov["matrix"]:
        out.append(f"| {m['op']} | {m['repo']} | {m['best']} | {m['deterministic']} | {m['search']} | {m['model']} | "
                   f"{m['none']} | {m['tasks']} | {m['commits']} |")
    con.close()
    return "\n".join(out) + "\n"


def summary_numbers(trace_dir: Path | str | None = None) -> dict[str, Any]:
    db = tindex.default_path(trace_dir)
    con = tindex.connect(db)
    n = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in
         ("runs", "units", "steps", "model_calls", "artifacts", "facts")}
    n["failures"] = con.execute("SELECT count(*) FROM steps WHERE status IN ('fail','error')").fetchone()[0]
    n["unclassified"] = con.execute("SELECT count(*) FROM steps WHERE status IN ('fail','error') AND "
                                    "reason_code='unclassified'").fetchone()[0]
    n["redactions"] = sum(r[0] or 0 for r in con.execute("SELECT redactions FROM runs"))
    by = defaultdict(int)
    for f, c in con.execute("SELECT flow, count(*) FROM runs GROUP BY flow"):
        by[f] = c
    n["runs_by_flow"] = dict(by)
    con.close()
    return json.loads(json.dumps(n))
