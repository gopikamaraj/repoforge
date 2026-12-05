"""``evidence/lean/summary.json``: ``lean/certificates/summary.json`` (``repoforge lean summary``), restricted to the
submission set's IR-spec tasks, with totals. Run after ``repoforge lean certify`` on each of them.

    python scripts/release/lean_summary.py <certified_by text>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    src = json.loads((ROOT / "lean" / "certificates" / "summary.json").read_text(encoding="utf-8"))
    items = json.loads((ROOT / "tasks" / "set.json").read_text(encoding="utf-8"))
    ir = [it["task"] for it in items if (ROOT / it["contract"] / "spec.ir.yaml").is_file()]
    by = {t["task"]: t for t in src["tasks"]}
    missing = [t for t in ir if t not in by]
    if missing:
        raise SystemExit(f"no certificate summary for {missing}")
    tasks = [by[t] for t in ir]
    counts = {"certified": 0, "partial": 0, "uncertified": 0}
    for t in tasks:
        counts[t["status"] if t["status"] in counts else "uncertified"] += 1
    out = {"source": "lean/certificates/summary.json (repoforge lean summary), restricted to the submission set's "
                     "spec-compiled tasks",
           "lean_toolchain": src["lean_toolchain"], "standard_axioms": src["standard_axioms"],
           "certified_by": sys.argv[1], "counts": counts,
           "cases": {"certified": sum(t["cases"]["certified"] for t in tasks),
                     "total": sum(t["cases"]["total"] for t in tasks)},
           "mutants": {"certified": sum(t["mutants"]["certified"] for t in tasks),
                       "total": sum(t["mutants"]["total"] for t in tasks)},
           "not_covered": f"the {len(items) - len(ir)} LLM-first-flow packages (5 reference examples, 4 Step 3 tasks) "
                          "have no IR spec, so no Lean certificate",
           "tasks": tasks}
    (ROOT / "evidence" / "lean" / "summary.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8",
                                                             newline="\n")
    print(json.dumps({k: out[k] for k in ("counts", "cases", "mutants")}))


if __name__ == "__main__":
    main()
