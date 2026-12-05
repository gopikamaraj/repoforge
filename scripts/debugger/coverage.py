"""The coverage matrix of COVERAGE.md, from verify reports: pipeline x step x {captured, re-runnable, reproducible}.

Usage: python scripts/debugger/coverage.py <out.md> <label>=<sessions dir>:<sid> [...]

Each argument names one verified run (a session with ``verify.json``, written by ``repoforge sessions verify``).
Rows come only from those reports; nothing is typed by hand. Per step it also lists the sub-step kinds its capture
tree holds (commands, model calls, decisions, tests, sub-steps), so the matrix shows what was captured inside.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from repoforge.stepper.store import SessionStore  # noqa: E402
from repoforge.stepper.verify import walk  # noqa: E402


def kinds(tree: dict | None) -> str:
    if not tree:
        return "–"
    c: Counter = Counter()
    for n in walk(tree):
        for e in n.get("events") or []:
            if "events" in e and "kind" in e:
                c[f"sub-step {e['kind']}"] += 1
            elif e.get("type") == "decision":
                c[f"decision {e.get('kind')}"] += 1
            else:
                c[str(e.get("type"))] += 1
    c["reads"] = sum(len(n.get("reads") or []) for n in walk(tree))
    c["writes"] = sum(len(n.get("writes") or []) for n in walk(tree))
    return ", ".join(f"{v} {k}" for k, v in sorted(c.items()) if v)


def main(argv: list[str]) -> int:
    out = Path(argv[0])
    lines = ["| pipeline (run) | step | kind | captured | re-runnable | reproducible | what the capture holds |",
             "|---|---|---|---|---|---|---|"]
    totals = []
    for arg in argv[1:]:
        label, _, rest = arg.partition("=")
        root, _, sid = rest.rpartition(":")
        st = SessionStore(sid, Path(root))
        rep = json.loads((st.dir / "verify.json").read_text(encoding="utf-8"))
        s = rep["summary"]
        totals.append(f"| {label} | {s['steps']} | {s['captured']} | {s['rerunnable']} | {s['reproducible']} | "
                      f"{s['not_checked']} |")
        for r in rep["steps"]:
            step = (f"{r['flow']}.{r['step']}" if r["flow"] not in ("entry", rep.get("flow")) else r["step"]) + (
                f" ({r['scope']})" if r.get("scope") else "")
            cap = "yes" if r["captured"] else "no: " + "; ".join(r["missing"])[:120]
            lines.append(f"| {label} | {step} | {r['kind']} | {cap} | {r.get('rerunnable')} | {r.get('reproducible')} "
                         f"| {kinds(st.capture(r['checkpoint']))} |")
    head = ["| pipeline (run) | steps | captured | re-runnable | reproducible | not checked |", "|---|---|---|---|---|---|"]
    out.write_text("\n".join(head + totals) + "\n\n" + "\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(head + totals))
    return 0


if __name__ == "__main__":  # a tool: it starts and verifies other sessions, so it is not one itself
    raise SystemExit(main(sys.argv[1:]))
