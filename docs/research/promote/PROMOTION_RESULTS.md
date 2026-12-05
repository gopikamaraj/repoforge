# Tier promotion — results

Branch `research/promote`, from `research/world` at `ce5f119`. Decisions: `DECISIONS.md` (PR-D1..PR-D9). Blockers: `BLOCKERS.md` (P1 resolved, P2 open). Architecture: ADR-R10. Demo: `PROMOTION_DEMO.md`.

## In one paragraph

**No behaviour was promoted from model-led to hybrid. Gate A ran end to end and failed, and the evidence for that verdict is strong.**
- **The demand:** the deterministic demand score chose a group of two Harbor-ACCEPTED model-led tasks for the same behaviour, a function that renders a list as wrapped, bulleted text.
- **The operation:** `wrap_bulleted_list` was built for it, with an interface drafted by the local model from the calibration task alone. Its 6 laws pass in Python and are proved in Lean, with standard axioms only.
- **Calibration:** after one fix (F1, text concatenation), the operation reproduced every case of the calibration task: 4 of 10 cases before the fix, 10 of 10 after.
- **Confirmation:** frozen, it reproduced **5 of the held-out task's 6 cases**. The miss: the held-out task indents continuation lines by an integer argument (`bullet + " " * indent`), and the frozen operation can only join texts. The wrapping rule itself was right on all 6 cases; only the prefix language did not generalise.
- **The limits of this evidence:**
  - both demand items are drafts of one idea from the same local-flow plan, so the recurrence is weak;
  - this session had seen the held-out task before the split (PR-D5);
  - the session's own draft question narrowed the value language (PR-D8).

The gate's refusal to promote on 5/6 is the result the method is for.

## Demand (Stage 1, `evidence/01-demand.md`)
| Source | Items |
|---|---|
| Model-led tasks: local-flow tasks Harbor-ACCEPTED, with verified case tables (Step 3b, Step 3c) | 2 |
| World catalogue gaps: no mapping proposed | 10 |
| World candidates rejected for a missing operation | 3 |

**Grouping:**
- **Code grouping:** by behaviour class (a fixed lexicon over the rule text) and example shape (input form). It produced 11 groups.
- **Model merges:** the model, shown the groups by id, proposed none.
- **Score, fixed before scoring (PR-D4):** `2·items + 3·verified − 2·size + 2·lean`.

| Group | Items | Verified | Size | Lean | Score |
|---|---|---|---|---|---|
| **`g:text-layout:call`** (chosen) | 2 | 2 | 1 | yes | **10** |
| `g:value-set:cli` | 2 | 0 | 1 | yes | 4 |
| `g:docs-render:call` | 3 | 0 | 3 | no | 0 |
| 4 single-item groups (error report, inheritance, presence, suggestion) | 1 each | 0 | 1 | yes | 2 |
| 4 single-item groups (completion ×2, default, validator combination) | 1 each | 0 | 2 | no | −2 |
| *reference: the world's label `source:file-or-config`* | 6 | 0 | 3 | no | 6 |

**Why `source:file-or-config` did not win.** The prompt expected it to win. It did not, for two reasons:
- Its 6 items fall into 4 unrelated classes under code grouping: docs rendering 3, completion 1, presence 1, inheritance 1. The world engine's label joined them loosely.
- Even scored as one group, it ranks below the chosen group, at 6 against 10. With equal weights it would be 3 against 4.

**The choice:**
- **Chosen group:** `g:text-layout:call`, with `task:step3c:format-help-list` (calibration) and `task:step3b:format-help-list` (held-out).
- **Held-out split:** `random.Random(20261201)`.
- **Stopping rule:** 2 items, so no single-item exception.

## The operation (Stage 2, `evidence/02-operation.md`)
**Where it lives:**
- `src/repoforge/ir/extensions/wrap_bulleted_list/`: schema, semantics, deriver (11 boundary calls), 3 mutation operators (each observed), laws, PROPOSAL;
- a new function surface, `src/repoforge/ir/function.py`: `FunctionSpec` with Python's argument binding.

**Python laws and unit tests:** 11 of 11 pass, with no model.
- **Laws:** L1 determinism, L2 blocks (items concatenate and permute), L3 width, L4 words preserved, L5 boundary, L6 empty.
- **Unit tests:** the deriver, the mutants, argument binding, F1, and package completeness (no target import).

## Gate A (Stage 3, `evidence/03-gate-a.md`)
| Item | Role | Before fixes | After triage / frozen |
|---|---|---|---|
| `task:step3c:format-help-list` (10 cases) | calibration | 4/10 | **10/10** |
| `task:step3b:format-help-list` (6 cases) | held-out | – | **5/6**, with no change to the operation |

**Calibration triage:**
- **The disagreements:** 6 of 10 cases (bullets `*` and `+`).
- **Their class:** an operation bug. A text value could not join an argument and a literal.
- **The fix:** F1, concatenation in text values, applied before the freeze. It was the only fix.
- **Case errors:** none.
- **Spec ambiguity:** one, which causes no disagreement. Step 3c's continuation indent can be read as a fixed `"  "` or as a hang the width of the bullet. Every case has a one-character bullet, so both readings agree.

**Freeze:** commit `55ae2bc`, code digest `625afa91…` (PR-D9).

**Held-out:**
- **The miss:** `R2-interaction-1` (`indent=3`). Expected `'* line one\n*   line two'`; the frozen operation gives `'* line one\n*  line two'`.
- **Its class:** missing expressiveness in the operation. It is not a case error.
- **The best re-expression under the frozen op gets 5/6.** The alternatives get 4/6, 3/6 and 0/6.
- **Post hoc, not counted:** with the reference's prefixes and the frozen wrapping rule, all 6 agree.

**Verdict: FAIL.** Calibration is 100%, but the held-out item is not reproduced.

## Hybrid task and Lean (Stage 4, `evidence/04-lean.md`)
- **Hybrid task: skipped.** Nothing was promoted (BLOCKERS P2). The pipeline would also need a click checkout, which needs web access (PR-D7).
- **Lean: done.**
  - **The port:** `lean/RepoForgeIR/Ops/Wrap.lean` (the greedy fill on code points, with `str.split()`'s whole whitespace set).
  - **Laws:** all 6 proved ∀ inputs in `Laws/Wrap.lean`, with standard axioms only (at most `propext`, `Quot.sound`), and no `sorry`, `admit` or `native_decide`.
  - **Cross-check:** the `wrapeval` executable against the Python interpreter gave **0 disagreements on 2,016 inputs**: the 16 cases of both items, plus 2,000 seeded random inputs that include non-ASCII letters and Unicode whitespace.

## Demo commands (Stage 5, `PROMOTION_DEMO.md`)
- `repoforge promote status [--group g:text-layout:call]`:
  - one screen (≤ 20 lines, ≤ 80 columns, tested): the items, 6 gates and the key numbers;
  - 1.1–2.4 s, no model.
- `repoforge promote calibrate --group g:text-layout:call`:
  - re-runs Gate A from committed files, re-checks the frozen digest, and prints the same verdict;
  - about 1.2 s, exit code 1 on FAIL;
  - a test checks that it reproduces the recorded verdict.

## What Gate B (bindings) would need
Gate B is not attempted in this step. It would need:
1. **A target binding for the function surface.** An adapter part that renders a `FunctionSpec` as library code: where the function lives (the module export the spec names), and how the op's semantics become code. It is the counterpart of `click_bindings/extensions/<op>.py` for CLI ops, which has no function-surface equivalent today.
2. **Test rendering for function specs.** The deriver's calls, with the interpreter's return values as expected outcomes, rendered as feature tests, and the mutants rendered as wrong solutions. The existing renderer only knows command invocations.
3. **A replay criterion.** The binding's generated code must reproduce every case of a verified task's table, and every derived case, in Docker, with no model.
4. **For this group in particular:** first a Gate A pass. That means F2 (a repeat part, `{"repeat": " ", "times": {"arg": "indent"}}`) and a **new** held-out item from new demand, because this one is used up.

## Final suite (Stage 6, `evidence/06-suite-final.txt`)
The suite ran with no model endpoint and no network (`pytest -m "not docker and not network"`): **795 passed, 1 failed, 5 skipped** in 7 min 21 s.
- **Against the baseline:** the baseline was 778 passed, 1 failed, 5 skipped. The 17 new tests all pass: 11 for the operation, 5 for the gate, the scorer and the CLI, and 1 for repo-agnosticism.
- **The one failure** is the baseline's: `test_specgen.py::test_novelty_removes_names_the_library_has` needs a click checkout in `workspace/`, which this worktree does not have (PR-D7).
- **The 5 skips:** 4 need the same checkouts and 1 needs a local `.env`.
- **An earlier run under memory pressure is not counted** (BLOCKERS P3).

## Limitations
- **Weak recurrence.** Both demand items are drafts of one idea (the `feature/help-formatting/state/new-function` cell) from the same local-flow plan. They are two verified tasks, but not two independent sightings of a need. No other group had a verified task.
- **The held-out check is weaker than intended.**
  - This session read the held-out task's tests before the split (PR-D5).
  - The countermeasure: the operation's interface was drafted by a model that never saw it (PR-D6), and every later change had to be forced by a calibration case.
  - The countermeasure did not tilt the result toward a pass: the gate failed on the held-out item.
- **The session shaped the draft (PR-D8).** The draft question limited values to "a literal or one argument", and its form check rejected the model's first answer, which used a template. F1 restored concatenation.
- **How much the model drafted:** the operation's interface (4 parameters and the wrapping rule), in 2 calls. All code, laws, deriver, mutants, the surface, and the Lean port are human-authored, and the model decided nothing about correctness.
- **Which model:** `gemma4:31b` on the owner's endpoint (PR-D1; the endpoint has no `gemma4:26b`). **4 of 300 calls** were used: 1 check, 1 merge question, 2 for the draft.
- **The behaviour is odd.** The held-out task's continuation lines repeat the bullet, an artefact of the model that drafted the task. Harbor accepted it because its tests match its reference. Promotion re-expresses tasks as accepted; it does not judge whether they are good features.
- **Lean covers the op only.** It does not cover argument binding or F1. It proves nothing about click's code, and the Python/Lean agreement is measured, not proved.
- **Baseline suite in this worktree** (PR-D7): 1 failing test and 4 skips need a click checkout in `workspace/`, which this step could not make.
