# Pre-registration: intent synthesis against two baselines

Written Fri 4 Dec 2026, before any evaluation run. Committed before the first one starts.

## Question
Does intent synthesis (a model choosing from code-built lists, with code verifying) deliver more varied, grounded and
validated tasks from the same repository pin than (b) the spec enumerator or (c) free-form model proposals?

## Sources (30 candidates each)
- **(a) intent**: `factory run --repo click --ideas 30 --run-id eval-intent`. `gemma4:31b`, temperature 0, seed
  20261201, three rounds of 10.
- **(b) enumerator**: the 30 specs of round 1's no-model enumerator (`docs/research/ir-loop/funnel/click/enum/`),
  `--source enumerator --run-id eval-enum`.
- **(c) free-form**: round 1's free-form model proposals in their best variant, the 30 repaired specs
  (`funnel/click/llm-repair/`), `--source freeform --run-id eval-freeform`. Round 1's primary free-form run produced
  no spec at all; it is reported beside (c) from round 1's logs, not re-run.

## Same chain, same budget
valid, grounded, novel, distinct, certified (`intent/verify.py`), then the portfolio (at most 8 chosen, at most 2 per
surface), then the code ladder (binding, search, advisor, writer of at most 6 rounds), the strict gate on the real
patch (below 0.5), and the build (guardrails, wrong solutions, two byte-identical builds, Harbor).

One difference, stated now: grounding does not gate (b), which cites no gap by construction. It is still counted.

## Metrics
1. candidates alive after every funnel step;
2. coverage cells and families not occupied by the counted tasks, among certified and among validated;
3. mean IR distance to the counted set (certified and validated);
4. share of candidates grounded in peer evidence;
5. validated packages (Harbor ACCEPTED: nop 0.0, oracle 1.0, every wrong solution below 1.0, oracle repeat equal);
6. model calls and wall time per validated package (calls from the logs; time from `stage-timings.json`).

A source with no validated package has no per-package figure; its totals are reported.

## Also
- Replay: `factory run --replay eval-intent` must be byte-identical in records, specs, patches and packages.
- zod: `factory run --repo zod --ideas 10 --through portfolio --run-id eval-zod`; report how far it gets.
- A second pass at temperature 0.7 is not part of this evaluation.

## Seen before this was written (development, not evaluation)
- Round 1's results, including the enumerator's: 1 of 30 certified under round 1's chain.
- `runs/smoke` (10 ideas, 6 certified) and `runs/dev2` (4 ideas, an end-to-end shake-down).
- One no-model run of source (b) up to the portfolio: 1 of 30 certified. It was deleted; the evaluation re-runs it.
- The proposal lists were shaped using development results (decisions IS-D3, IS-D5). The 30 evaluation ideas are not
  held out from the *kind* of target the filters were built on, so (a)'s funnel is a measure of the system as built,
  not of the model's unaided skill.

## What would count against intent synthesis
No more validated packages than (b), or no more new cells than (b). Either will be reported as it is.

Changes after seeing evaluation results go to a "Deviations" section in `INTENT_RESULTS.md` and are reported
separately.
