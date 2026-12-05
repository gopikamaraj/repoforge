# Stage 9: final regression (deterministic rungs, no model)

`sh scripts/research/p3_final_regress.sh 09/regression 09-regress-specs.txt` ran on code e1f0b4d (all Phase 3 changes, including P3-D19–D23), with no foreign containers at the start. Output: `09/regression/`.

| check | Phase 2 final / Stage 0 | Phase 3 final | same? |
|---|---|---|---|
| calibration (conflicts-with 91 + duration 81 IR tests on the hand-written references) | 172/172 | **172/172** | yes |
| golden synthesis, Step 2 hand tests | conflicts-with 27/27, duration 27/29 | 27/27, 27/29 | yes |
| mutant tables: 6 Phase 0 and 4 Phase 1 pipelines (78 mutants) | `phase2/evidence/10/regression` | 73 identical | 5 differ, all in option-example (below) |
| mutant tables: the 2 Phase 2 extension tasks (count-range, default-context) | `phase2/evidence/07/tasks/*/pipeline.json` | identical outcomes and counts | yes |
| dev replays (35 specs of the Stage 0 baseline) | 27 encodable / 5 faithful-only / 3 not-yet | **27 / 5 / 3, every verdict identical** | yes |
| Stage 6 family specs, no model | – | 5/5 faithful-only (the code is for the model rung) | – |

**option-example** is the one expected change. P3-D13 gave int parameters numeric samples, so its module has 87 tests instead of 81:
- all its killed mutants still fail the same number of tests or more;
- `m1-flip-precedence-timeout-src`, which the equivalence filter dropped in Phase 2 because no sample told the two specs apart, is now killed (17 failing tests).

The binding and search rungs, the oracle, the tests and the mutant semantics are otherwise unchanged by Phase 3.
