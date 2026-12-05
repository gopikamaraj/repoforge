"""Phase 1 Stage 3.3: is a commit behaviour-preserving? (mechanical; no spec needed)

A commit C (parent P) is recorded ``behaviour-preserving`` when both hold:
  1. C's fail-to-pass set is empty: no test in the files C added or changed under tests/ passes at C and fails
     at P with C's test files overlaid (vacuously empty when C changes no tests);
  2. P's whole suite, run against C's code, passes exactly where it passes at P (nothing C breaks).
Otherwise ``behaviour-changing`` with the evidence. Writes docs/research/phase1/evidence/replay/<sha8>.json.

Usage: python scripts/research/p1_preserving.py <sha> [<sha> ...]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from repoforge.synth.replay import changed_test_files, file_at, full_sha, git, parent, run, test_modules

OUT = Path(__file__).resolve().parents[2] / "docs" / "research" / "phase1" / "evidence" / "replay"


def check(sha: str) -> dict:
    c = full_sha(sha)
    p = parent(c)
    changed = changed_test_files(p, c)
    py = [x for x in changed if x.endswith(".py") and x.rsplit("/", 1)[-1].startswith("test_")]
    f2p: list[str] = []
    if py:
        overlay = {x: file_at(c, x) for x in changed}
        c_own, p_own = run(c, targets=py), run(p, overlay=overlay, targets=py)
        f2p = sorted(k for k in c_own.passed() if p_own.outcomes.get(k) != "passed")
    p_overlay = {x: file_at(p, x) for x in git("ls-tree", "-r", "--name-only", p, "--", "tests/").splitlines()}
    base = run(p, targets=["tests"])
    at_c = run(c, overlay=p_overlay, targets=test_modules(p))
    broke = sorted(k for k in base.passed() if at_c.outcomes.get(k) != "passed")
    verdict = "behaviour-preserving" if not f2p and not broke else "behaviour-changing"
    return {"commit": c, "parent": p, "verdict": verdict, "check": "p1_preserving",
            "changed_test_files": changed, "fail_to_pass": f2p,
            "parent_suite": {"at_parent": base.counts(), "parent_tests_at_commit": at_c.counts(),
                             "broken_by_commit": broke}}


def main(argv: list[str]) -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for sha in argv:
        rec = check(sha)
        (OUT / f"{rec['commit'][:8]}.json").write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8",
                                                       newline="\n")
        print(rec["commit"][:8], rec["verdict"], "f2p", len(rec["fail_to_pass"]), "broken",
              len(rec["parent_suite"]["broken_by_commit"]), rec["parent_suite"]["at_parent"], flush=True)
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
