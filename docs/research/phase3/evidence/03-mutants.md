# Stage 3: model-written wrong solutions for spec mutants

For each non-equivalent spec mutant, the model gets the mutated spec's instruction, the mutated spec and the source *with the reference patch applied*. It edits that source to implement the mutant, in at most 3 rounds with the same counterexample loop.

A patch is **accepted** iff it passes the mutated spec's interpreter-derived tests **and** fails at least one original test. Both checks run code (`llm_mutant.mutant_patch`). The model is never asked whether anything is correct.

Where a binding or search compiles the mutant, that deterministic patch goes through the same two checks, and the agreement is recorded.

Code: `scripts/research/p3_mutants.py` (modes `tasks` and `dev`). Tally: `scripts/research/p3_tally03.py`, output in `03/tally.json` and `03/tally-dev.json`. Records: `03/tasks/<task>/<mutant>.json`, `03/dev/<sha8>/<mutant>.json`, with `.model.diff` and `.det.diff`.

## Result: the 12 Phase 0–2 tasks (83 non-equivalent mutants, format 2)
| | accepted | rate |
|---|---|---|
| **model-written** | **22** | **26.5%** |
| deterministic (binding or search compiled: 68) | 58 | 69.9% |
| either | 61 | 73.5% |
| both | 19 | – |
| model only (no deterministic wrong patch) | 3 | – |
| deterministic only | 39 | – |
| byte-identical patches, model and deterministic | 3 | – |

**Target: at least 90% of mutants get an accepted model-written wrong patch. Missed: 26.5%.**

Model rounds, when accepted: 1 ×13, 2 ×7, 3 ×2.

Model cost: 195 calls, 3,848,227 / 429,035 tokens in/out. That is **8.9 calls per accepted model patch**.

| task | mutants | model | deterministic |
|---|---|---|---|
| all-or-none | 5 | 1 | 5 |
| conflicts-with | 9 | 2 | 7 |
| count-range | 4 | 1 | 2 |
| default-context | 5 | 1 | 2 |
| duration | 13 | 6 | 13 |
| env-presence | 5 | 1 | 2 |
| envvar-default | 8 | 1 | 3 |
| envvar-first | 3 | 1 | 2 |
| key-value | 5 | 3 | 5 |
| max-uses | 9 | 1 | 9 |
| option-example | 12 | 3 | 3 |
| together-with | 5 | 1 | 5 |

By mutant kind (model / deterministic, of n):

| kind | n | model | deterministic |
|---|---|---|---|
| flip-precedence | 19 | 1 | 6 |
| alter-error-field | 18 | 4 | 17 |
| alter-grammar | 6 | 4 | 6 |
| flip-activate-env | 6 | 1 | 2 |
| narrow-sources | 6 | 0 | 6 |
| alter-help-template | 5 | 4 | 2 |
| drop-help-fragment | 5 | 0 | 2 |
| drop-validate | 4 | 0 | 3 |
| shift-boundary | 4 | 3 | 4 |
| widen-sources | 3 | 3 | 3 |
| alter-pass-ctx | 2 | 1 | 2 |
| drop-declare-check | 2 | 0 | 2 |
| drop-keyword-effect, flip-range-help, one-way-conflict | 1 each | 1, 0, 0 | 1, 1, 1 |

The model does well on local edits to a literal or a template: shift-boundary, widen-sources, alter-grammar, alter-help-template. Those are also where it adds wrong patches no binding produced (option-example m8 and m10, help templates). It almost never manages a source-precedence flip (1 of 19). That needs restructuring of click's value resolution, the same kind of multi-site edit that failed the golden tasks in Stage 2.

Round outcomes over all 83 runs:
- tests failed: 64;
- did not apply: 50;
- malformed: 53 (8 marked cut at the output cap: only the post-resume runs record the mark, P3-D20);
- accepted by the mutant tests: 28;
- repeated prompt: 11.

Of the 28 rounds that passed the mutant tests, 6 patches also passed every original test, so they were not accepted. The model had produced a patch that behaves like the reference on both suites, for example by keeping the validation the mutant drops.

## Result: Stage 2 dev specs (10 mutants)
For each of the 10 dev specs whose model-only patch was accepted in Stage 2, its first non-equivalent mutant was run from that accepted patch at the parent.
- **Model 0/10.**
- Deterministic: 1 compiled, 0 accepted.

Seven of the ten first mutants are flip-precedence, the kind the model fails on above. Model cost: 27 calls; 10 of the 12 malformed rounds stopped at the output cap.

## Combined
| | mutants | model accepted |
|---|---|---|
| tasks | 83 | 22 |
| dev specs | 10 | 0 |
| **all** | **93** | **22 (23.7%)** |

## History and fixes
- Earlier runs:
  - an earlier partial run in edit format 1 is kept in `03-format1-partial/` (13 of 43 accepted before it was stopped for format 2, P3-D12);
  - format 2 (`03/tasks/`) ran until task `envvar-first`, where a model edit left `core.py` unparseable and the next round's context selection crashed.
- Fix, P3-D19: such an edit is now rejected as "does not parse" and is not kept.
- Also added, P3-D20: an answer cut at the output cap is named in the feedback.
- The run resumed from the first unfinished mutant (the "RESUME" line in `03/tasks.log`). The 66 mutants finished before the crash keep their records. The 17 after it (and the dev mode) ran with both changes.

## What it means for the factory
The deterministic mutant patches remain the main source of wrong solutions: 58 of 83 accepted, against the model's 22. The model rung adds wrong patches where no binding exists, here 3 mutants (option-example's two help templates, and one env-presence activation flip the search patch got wrong). That is the use Stage 7 makes of it.
