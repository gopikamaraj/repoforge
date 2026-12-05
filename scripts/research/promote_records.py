"""Write ``promote/records.json`` from real runs: the op's law and unit-test run (pytest) and the Lean results
(the build's axiom report and the cross-check file). No model, no network.

Usage: python scripts/research/promote_records.py
"""

from __future__ import annotations

import json
import re
import subprocess
import sys

from repoforge.promote import paths as P
from repoforge.world.schema import canonical_json

GROUP = "g:text-layout:call"


def main() -> int:
    p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                        "tests/research/test_promote_wrap.py"], cwd=P.ROOT, capture_output=True, text=True)
    last = [ln for ln in p.stdout.splitlines() if ln.strip()][-1]
    passed = int(m.group(1)) if (m := re.search(r"(\d+) passed", last)) else 0
    failed = int(m.group(1)) if (m := re.search(r"(\d+) failed", last)) else 0
    ax = (P.EVIDENCE / "04-lean-axioms.txt").read_text(encoding="utf-8").splitlines()
    proved = {"render_deterministic", "render_append", "lines_fit", "lines_words", "render_nil"}
    names = {ln.split("'")[1].split(".")[-1] for ln in ax if ln.startswith("'")}
    standard = all(set(re.findall(r"\b(\w[\w.]*)\b", ln.split(":", 1)[1])) <= {"propext", "Quot", "sound",
                                                                               "Quot.sound", "Classical.choice"}
                   for ln in ax if "depends on axioms" in ln)
    laws_done = sum(1 for law in ("L1", "L2", "L3", "L4", "L5", "L6") if {
        "L1": "render_deterministic" in names, "L2": "render_append" in names, "L3": "lines_fit" in names,
        "L4": "lines_words" in names, "L5": {"fits_one_line", "over_two_lines"} <= names,
        "L6": "render_nil" in names}[law])
    cc = json.loads((P.DATA / "lean" / "crosscheck.json").read_text(encoding="utf-8"))
    rec = {GROUP: {
        "laws": {"passed": passed, "failed": failed, "run": last.strip()},
        "lean": {"status": "pass" if laws_done == 6 and standard and cc["disagreements"] == 0 else "fail",
                 "laws": 6, "proved": laws_done, "standard_axioms_only": standard, "inputs": cc["inputs"],
                 "disagreements": cc["disagreements"], "theorems": sorted(names & (proved | {"fits_one_line",
                                                                                           "over_two_lines"}))},
        "hybrid": {"status": "skipped", "why": "Gate A failed: nothing promoted (BLOCKERS P2)"}}}
    (P.DATA / "records.json").write_text(canonical_json(rec), encoding="utf-8", newline="\n")
    print(json.dumps(rec, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
