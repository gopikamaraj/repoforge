"""Step 3c: before/after tables for local-flow runs on the same cells (Markdown on stdout).

Usage: python scripts/step3c_compare.py LABEL=drafts/<run>[@N] [LABEL=drafts/<run>[@N] ...]

``@N`` keeps only attempts a01..aN (and their calls), so a stopped run compares with the same attempts of
another run.
"""

from __future__ import annotations

import collections
import json
import re
import sys
from pathlib import Path

from repoforge.drafting.local_flow.run import load_step_logs, step_table

OLD_FAULTS = [
    ("non-literal expected value", lambda p: "Python literal" in p),
    ("call case without expr", lambda p: "a call case needs 'expr'" in p),
    ("TypeError the pin also raises", lambda p: "also what the current code raises" in p),
    ("duplicate inputs (rejected)", lambda p: "same input" in p),
    ("cli case without a cli command", lambda p: "top-level name `cli`" in p or "a cli case needs 'command'" in p),
    ("mocks the code under test", lambda p: "do not patch or mock" in p),
]
C3_STEPS = ("C3-cases", "C3-guards", "C3-gap", "C3a-pattern", "C3b-values", "C3b-one", "C3b-fill")


def summarise(label: str, run: Path, upto: int | None = None) -> dict:
    keep = (lambda aid: int(str(aid).lstrip("a")) <= upto) if upto else (lambda aid: True)  # noqa: E731
    attempts = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(run.glob("a[0-9]*/attempt.json"))
                if keep(p.parent.name)]
    logs = [e for e in load_step_logs(run) if e.get("attempt") is None or keep(e["attempt"])]
    accepted = [a for a in attempts if a["verdict"] == "ACCEPTED"]
    calls = sum(1 for p in run.glob("a*/*.json") if p.name not in ("brief.json", "attempt.json") and keep(p.parent.name))
    minutes = sum((a.get("stage_seconds") or {}).get("total", 0) for a in attempts) / 60
    stops = collections.Counter()
    for a in attempts:
        for t in a.get("tried", []):
            stops[t.get("step") or ("ACCEPTED" if a["verdict"] == "ACCEPTED" and t["idea"].get("name") == a.get("task_id")
                                    else "?")] += 1
    faults = collections.Counter()
    for e in logs:
        if e.get("step") in C3_STEPS and not e.get("ok"):
            for p in e.get("problems", []):
                for name, test in OLD_FAULTS:
                    if test(p):
                        faults[name] += 1
    load = sum(e.get("load_s") or 0 for e in logs)
    runaways = sum(1 for e in logs if e.get("think_runaway"))
    capped = sum(1 for e in logs if e.get("think_capped"))
    infra = sum(1 for e in logs if e.get("infra_retry"))
    servers = collections.Counter(e.get("server") for e in logs if e.get("server"))
    extra = collections.Counter()
    for a in attempts:
        for t in a.get("tried", []):
            extra["arbitrations"] += len(t.get("arbitrations", []))
            extra["gap fills"] += len(t.get("gap_fills", []))
            extra["dropped cases"] += len(t.get("dropped", []))
            extra["duplicates dropped by code"] += t.get("deduped", 0)
            extra["boundary inputs by code"] += t.get("boundary_by_code", 0)
            extra["pin-check repairs"] += len(t.get("pin_repairs", []))
            extra["E3 replacements"] += sum(1 for r in t.get("replaced", []) if r.get("replaced"))
    return {"label": label, "run": run.as_posix(), "attempts": len(attempts), "accepted": len(accepted),
            "accepted_ids": [a["task_id"] for a in accepted], "calls": calls, "minutes": round(minutes, 1),
            "logs": logs, "stops": stops, "faults": faults, "load_s": round(load, 1), "runaways": runaways,
            "capped": capped, "infra": infra, "servers": dict(servers), "extra": extra, "attempt_rows": attempts}


def main() -> int:
    runs = []
    for arg in sys.argv[1:]:
        label, _, spec = arg.partition("=")
        path, _, upto = spec.partition("@")
        runs.append(summarise(label, Path(path), int(upto) if upto else None))
    out = ["## Before and after on the same cells", "",
           "| Run | Attempts | ACCEPTED | Model calls | Calls per accepted | Minutes | Minutes per accepted | Accepted tasks |",
           "|---|---|---|---|---|---|---|---|"]
    for r in runs:
        per = lambda x: f"{x / r['accepted']:.0f}" if r["accepted"] else "n/a"  # noqa: E731
        out.append(f"| {r['label']} (`{Path(r['run']).name}`) | {r['attempts']} | **{r['accepted']}** | {r['calls']} | "
                   f"{per(r['calls'])} | {r['minutes']} | {per(r['minutes'])} | "
                   f"{', '.join(f'`{t}`' for t in r['accepted_ids']) or '-'} |")
    out += ["", "## Where ideas stopped", "", "| Stopped at | " + " | ".join(r["label"] for r in runs) + " |",
            "|---|" + "---|" * len(runs)]
    keys = sorted({k for r in runs for k in r["stops"]}, key=lambda k: (k == "ACCEPTED", k))
    for k in keys:
        out.append(f"| {k} | " + " | ".join(str(r["stops"].get(k, 0)) for r in runs) + " |")
    out += ["", "## The Step 3b C3 fault types (failed C3 checks, all retries)", "",
            "| Fault | " + " | ".join(r["label"] for r in runs) + " |", "|---|" + "---|" * len(runs)]
    for name, _ in OLD_FAULTS:
        out.append(f"| {name} | " + " | ".join(str(r["faults"].get(name, 0)) for r in runs) + " |")
    out += ["", "## Calls, loading, thinking", "", "| | " + " | ".join(r["label"] for r in runs) + " |",
            "|---|" + "---|" * len(runs)]
    for key, name in (("load_s", "model-load seconds (total)"), ("runaways", "thinking runaways (retried without)"),
                      ("capped", "of which stopped by the thinking cap"), ("infra", "infrastructure re-sends")):
        out.append(f"| {name} | " + " | ".join(str(r[key]) for r in runs) + " |")
    out.append("| calls per server | " + " | ".join(", ".join(f"{k} {v}" for k, v in sorted(r["servers"].items()))
                                                 or "-" for r in runs) + " |")
    out += ["", "## Case handling", "", "| | " + " | ".join(r["label"] for r in runs) + " |", "|---|" + "---|" * len(runs)]
    for k in ("arbitrations", "gap fills", "dropped cases", "duplicates dropped by code", "boundary inputs by code",
              "pin-check repairs", "E3 replacements"):
        out.append(f"| {k} | " + " | ".join(str(r["extra"].get(k, 0)) for r in runs) + " |")
    for r in runs:
        out += ["", f"## Per step: {r['label']}", "", *step_table(r["logs"])]
    out += ["", "## Per attempt", ""]
    for r in runs:
        out += [f"**{r['label']}**", "", "| Attempt | Cell | Verdict | Ended at | Ideas tried | Minutes |", "|---|---|---|---|---|---|"]
        for a in r["attempt_rows"]:
            c = a["brief"]["cell"]
            out.append(f"| {a['attempt_id']} | {c['task_type']}/{c['area']}/{c['rule_kind']}/{c['api_surface']}/{c['rule_count']} | "
                       f"{a['verdict']} | {a.get('stage')} | {len(a.get('tried', []))} | "
                       f"{round((a.get('stage_seconds') or {}).get('total', 0) / 60, 1)} |")
        out.append("")
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
