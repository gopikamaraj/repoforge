"""Round 2, Stage 2 development trial: chosen shapes through the captured spec-compiled flow without Harbor, with
the heuristic ranker (no model calls). It checks the new surfaces end to end (code rung, tests, mutants, Lean);
it is not a counted run.

    python scripts/research/sg2_trial.py <shape id> [<shape id> ...]
"""

from __future__ import annotations

import json
import sys

from repoforge.specgen import enumerate as E
from repoforge.specgen.run import Run


def main() -> None:
    want = sys.argv[1:]
    run = Run(count=0, seed=E.SEED, ranker="heuristic", max_attempts=0, call_budget=0, validate=False, tag="trial")
    for n, sid in enumerate(want, 1):
        cell, cand = next((cell, c) for cell in E.all_cells() for c in E.enumerate_cell(cell) if c.shape.id == sid)
        v = run.verdict(cand)  # same filters and novelty pruning as a run
        rec = run.attempt(n, cell, [cand])
        rec["filter"] = {"rejected_by": v.rejected_by, "reason": v.reason}
        run.attempts.append(rec)
        run.write()
        print(json.dumps({k: rec.get(k) for k in ("n", "shape", "choices", "replay_identical", "verdict", "failed_at",
                                                  "lean", "code_found", "session")}), flush=True)


if __name__ == "__main__":
    main()
