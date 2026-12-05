"""Round 2, Stage 0: give round 1's overwritten specs their own decision logs and re-validate round 1's tasks.

- Attempts 1–4 of round 1's counted run lost their decision logs (SG-D15). For each, the choose step runs again on
  the same cell and the same offered list (round 1's ``survivors``, rebuilt in code with the same novelty pruning),
  with the model ranker and the fixed per-attempt naming. The new spec and its log go to a round-2 run directory.
  A re-run that picks differently keeps the new spec, and the difference is recorded.
- Attempt 6 kept its own log, so its round-1 spec is re-run as is.
- Every spec then runs the full captured spec-compiled flow again with the docstring placement fix (SG2-D1): code
  rung, tests, mutants, instruction, Lean certify, build, the full Harbor matrix, and the duplicate gate.
- Attempt 5 was never ACCEPTED (Docker outage) and is not part of this re-validation.

    python scripts/research/sg2_stage0.py [--no-validate]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from repoforge.specgen import enumerate as E
from repoforge.specgen.replay import _candidates, _cell
from repoforge.specgen.run import ROOT, Run

R1 = ROOT / "docs" / "research" / "specgen" / "runs" / "20261129T102313Z-specgen-model-s20261201"
RELOG = (1, 2, 3, 4)
AS_IS = (6,)


def main() -> None:
    validate = "--no-validate" not in sys.argv
    run = Run(count=0, seed=E.SEED, ranker="model", max_attempts=0, call_budget=60, validate=validate,
              tag="stage0")
    attempts = {a["n"]: a for a in json.loads((R1 / "attempts.json").read_text(encoding="utf-8"))}
    for n in RELOG:
        a = attempts[n]
        cell = _cell(a["cell"])
        cands = _candidates(run.ctx, cell, a["survivors"])
        rec = run.attempt(n, cell, cands)
        rec["round1"] = {"shape": a["shape"], "choices": a["choices"], "session": a["session"]}
        rec["same_choice_as_round1"] = rec["shape"] == a["shape"] and rec["choices"] == a["choices"]
        run.attempts.append(rec)
        run.write()
        print(json.dumps({k: rec.get(k) for k in ("n", "shape", "choices", "same_choice_as_round1", "verdict",
                                                  "failed_at", "session")}), flush=True)
    for n in AS_IS:
        a = attempts[n]
        spec = R1 / "specs" / f"{n:02d}-{a['spec_id']}.ir.yaml"
        rec = {"n": n, "cell": a["cell"], "shape": a["shape"], "choices": a["choices"], "spec_id": a["spec_id"],
               "spec": spec.relative_to(ROOT).as_posix(), "decision_log": f"round 1 {n:02d}-{a['spec_id']}.decisions.json",
               "round1": {"session": a["session"]}, "same_choice_as_round1": True}
        rec.update(run.session_with_retry(spec))
        run.attempts.append(rec)
        run.write()
        print(json.dumps({k: rec.get(k) for k in ("n", "shape", "verdict", "failed_at", "session")}), flush=True)
    run.write()
    print(json.dumps(run.summary(), indent=1))


if __name__ == "__main__":
    main()
