# Step 3c results: tuning the local flow

**Branch:** `step3c-localflow-tuning` (worktree `../repoforge-localflow`, from `step3b-local-flow`). Not pushed.
**Brief:** make `factory generate --flow local` accept more, on Ollama only, unattended.

## Result in one paragraph

On the same 11 cells, Step 3c accepted **1**, the same task Step 3b accepted (`click-format-help-list`). It used **529 model calls and 163 min**, against **475 calls and 126 min** for Step 3b. So acceptance did not improve, and the cost per accepted task went up.
- **What did improve.** The structured cases removed five of Step 3b's six mechanical C3 fault types completely: 72 failed checks became 0. The sixth fell from 21 to 12. E3 now replaces a dropped case once instead of failing the idea, and E3 stops fell from 8 to 2.
- **Why no more tasks were accepted.**
  - C3 now fails ideas in new ways. 9 ideas stopped because the model's case values left out a required case kind, and 4 because a case filled slots the pattern does not have. C3 stops went from 13 to 15.
  - D, the reference code, stopped 7 of the 10 ideas that cleared C3. Step 3b stopped 7 of 18.
  - Repair from the best D draft fixed 0 of 33 tries.
- **Model loading** cost 21 min of the run, against under 1 min in Step 3b. That came from other clients sharing both GPUs, not from our settings (see below).

The run was stopped at its 3.5-hour time box after 11 of the 15 attempts. There is no ablation (DECISIONS 10).

## What was measured

- **Before:** Step 3b's counted run `drafts/20261125T153113Z-generate-0bb11d`: seed 5, `--tuning none` (the Step 3b code), with validation.
- **After:** `drafts/20261126T132954Z-generate-079ead`. Command, from the worktree:
  ```
  REPOFORGE_OLLAMA_MODEL2=gemma4:31b repoforge factory generate --flow local --tuning all --adapter click \
    --clone workspace/click --contracts workspace/measure-contracts \
    --plan-from drafts/20261125T153113Z-generate-0bb11d --seed 5 --count 4 --max-attempts 15 \
    --out tasks/step3c-generated --evidence-dir docs/evidence/step3c/validations \
    --report docs/evidence/step3c/measure-all-report.md --progress docs/evidence/step3c/measure-all-progress.md
  ```
  - The run was detached and its console went to `measure-all.log`.
  - It started at 13:29:49 UTC and was stopped at 16:15:30 UTC, during a12.
  - a12's partial calls are left out of every table.
- **Context.** `--plan-from` replays the same 15 cells in the same order. `--contracts workspace/measure-contracts` gives the same existing contracts as at the counted run's start (DECISIONS 3).
- **Tables.** All numbers come from `scripts/step3c_compare.py`, and the full output is in `compare-before-after.md`. `@11` keeps attempts a01-a11 of a run.

## Before and after on the same cells (a01-a11)

| Run | Attempts | ACCEPTED | Model calls | Calls per accepted | Minutes | Minutes per accepted |
|---|---|---|---|---|---|---|
| Step 3b, a01-a11 | 11 | **1** | 475 | 475 | 125.5 | 126 |
| **Step 3c `all`, a01-a11** | 11 | **1** | 529 | 529 | 162.8 | 163 |
| Step 3b, all 15 (for reference) | 15 | 1 | 709 | 709 | 181.1 | 181 |

| Attempt | Cell | Step 3b ended at | Step 3c ended at |
|---|---|---|---|
| a01 | change/termui/cross-command/new-parameter/2 | C3 | C3 |
| a02 | feature/shell-completion/parsing/new-function/2 | E3 | D |
| a03 | change/types/cross-command/changed-behaviour/1 | D | D |
| a04 | feature/help-formatting/state/new-function/2 | **ACCEPTED** | **ACCEPTED** |
| a05 | change/testing/compatibility/new-parameter/1 | E3 | C1 |
| a06 | feature/termui/boundary/new-type/2 | C3 | D |
| a07 | change/core-context/cross-parameter/changed-behaviour/1 | E3 | C3 |
| a08 | feature/core-parsing/parsing/new-type/3 | C3 | C3 |
| a09 | change/decorators/output-format/new-parameter/2 | C3 | D |
| a10 | feature/shell-completion/boundary/new-function/1 | F | C3 |
| a11 | change/core-parsing/parsing/new-parameter/1 | C3 | C1 |

### Where ideas stopped (a01-a11, up to 3 ideas per attempt)

| Stopped at | Step 3b | Step 3c |
|---|---|---|
| C1 (API) | 2 | 5 |
| C2 (rules) | 0 | 2 |
| C3 (cases) | 13 | 15 |
| D (reference) | 7 | 7 |
| E3 (arbitration and drops) | 8 | 2 |
| F (wrong patches) | 2 | 0 |
| ACCEPTED | 1 | 1 |
| *ideas that cleared C1-C3* | *18 of 33* | *10 of 32* |

- **B made different ideas.** B's first try now runs at temperature 0.2, so the ideas differ from Step 3b's. That changes what C1 and C2 see.
- **C1 is unchanged code**, but it stopped more ideas: 5 against 2. All 3 of a11's ideas wrote `click.Argument`'s signature without the new parameter, and a05's idea put constructor parameters in a class line.

### Per step: first-try and after-retry pass rates (a01-a11)

Pass means the step's own check passed, and a gap is one question to the model (`step_table`).

| Step | Step 3b first try | Step 3b after retries | Step 3c first try | Step 3c after retries | Avg tries 3b, 3c |
|---|---|---|---|---|---|
| B-idea | 75/88 (85%) | 88/88 (100%) | 69/88 (78%) | 86/88 (98%) | 1.20, 1.33 |
| C1-api | 31/33 (94%) | 31/33 (94%) | 24/32 (75%) | 27/32 (84%) | 1.12, 1.41 |
| C2-rules | 24/31 (77%) | 31/31 (100%) | 21/27 (78%) | 25/27 (93%) | 1.26, 1.30 |
| C3-cases (3b) / C3b-values (3c) | 27/44 (61%) | 33/44 (75%) | 26/42 (62%) | 29/42 (69%) | 1.68, 1.69 |
| C3-guards (3b) / C3a-pattern (3c) | 9/13 (69%) | 11/13 (85%) | 38/44 (86%) | 42/44 (95%) | 1.46, 1.18 |
| C3b-one (3c: single-case repair) | - | - | 23/27 (85%) | 23/27 (85%) | -, 1.30 |
| C3b-fill (3c: boundary results) | - | - | 4/4 | 4/4 | -, 1.00 |
| E3-arbitrate | 29/33 (88%) | 32/33 (97%) | 52/54 (96%) | 54/54 (100%) | 1.15, 1.06 |
| F1-wrong | 2/6 | 3/6 | 2/2 | 2/2 | 1.33, 1.00 |

**D is not comparable row for row.** In Step 3b, one D gap was a draft plus up to 4 retries. In Step 3c, D is 6 independent samples, then up to 5 repairs from the best sample. Counting each draft's public-case outcome in Step 3c (`steps.jsonl`, `gap == "D"`):
- **Samples:** 24 of 78 passed every public case (31%).
- **Repairs from the best:** 0 of 33 passed.
- So every D success in Step 3c came from sampling. The repair loop, with visible whitespace and the first differing position, fixed nothing. Step 3b's D passed 40 of 63 gaps after retries, but that number includes re-drafts after arbitration.

## The old C3 fault counts now

These are failed C3 checks over all retries, a01-a11.

| Step 3b fault type | Step 3b | Step 3c |
|---|---|---|
| non-literal expected value | 13 | **0** |
| call case without `expr` | 19 | **0** |
| `TypeError` the pin also raises | 21 | 12 |
| duplicate inputs | 15 | **0** (code drops them; 1 dropped) |
| CLI case without a `cli` command | 18 | **0** |
| mocks the code under test | 7 | **0** |

The structured format makes five of these impossible: code renders the expression, the expected value and the CLI command, and it drops duplicates. The sixth fault is about meaning, not format, and it remains. It is a case whose expected `TypeError` is also what the unchanged code raises.

**The new C3 stops** (15 ideas) are also mechanical:
- 9: `cover every required kind ... missing [...]`. C3b-values left out a required kind (mostly `interaction`, sometimes `boundary` or `invalid`) on every try. The check runs inside C3b-values, so the single-case fill (C3b-one), which could write the one missing case, never gets the chance.
- 4: slot discipline. A pattern declared slots it did not use, or a case filled a slot the pattern does not have, such as `nl` or `required`.
- 2: the pattern's Python did not parse.

## Case handling (a01-a11)

| | Step 3b | Step 3c |
|---|---|---|
| arbitrations | 9 | 16 |
| gap fills (F) | 3 | 0 |
| dropped cases | 2 | 2 |
| duplicates dropped by code | - | 1 |
| boundary inputs chosen by code | - | 9 |
| pin-check repairs (C3b-one, at most 2 per case) | - | 20 |
| E3 replacements | - | 7 |

## Calls, loading, thinking (a01-a11)

| | Step 3b | Step 3c |
|---|---|---|
| model-load seconds, total | **49.5** | **1261.8** |
| of which on the primary (calls with a load over 5 s) | 25.3 (1 of 431) | 525.0 (45 of 480) |
| of which on the secondary (calls with a load over 5 s) | 24.2 (0 of 44) | 736.8 (45 of 49) |
| thinking runaways (retried without thinking) | 17 | 16 |
| of which stopped by the thinking cap | 0 | 13 |
| calls per server | primary 431, secondary 44 | primary 480, secondary 49 |

**Model loading got worse, and our settings are not the cause.**
- Step 3c sends `keep_alive: 30m` on every request, and the per-request `num_ctx` was unset in this run.
- At 15:35 UTC, the secondary held another client's `qwen2.5:14b`. Our `gemma4:31b` was reloaded for 45 of its 49 calls there.
- The primary reloaded our model 45 times, against once in Step 3b. Other clients' models were loaded there during the day.
- The counted run ran overnight on a quieter GPU. So this row measures the shared GPU's load, not `keep_alive` (DECISIONS 7, 9).
- After the run, our model was unloaded with `keep_alive: 0`; see `unload-after-measure.txt`.

**Thinking.** The cap (10,500 tokens, counted at 3.3 characters per token) stopped 13 runaway thinking streams that Step 3b would have let run to the output budget. The number of runaways was about the same (17 against 16), so temperature 0.2 did not reduce them.

## D model comparison (Stage 3.4, `d-side-test.md`)

Recorded D inputs from two Step 3b cells were replayed through the Step 3c D:

| Cell | `gemma4:26b` | `qwen2.5-coder:32b` |
|---|---|---|
| a04 `format-help-list` | **passed**, 4 calls, 0.6 min | failed (dropped the bullet on a wrapped line), 8 calls, 2.7 min |
| a13 `secret-type` | failed (never added the new class) | failed (same), 17.6 min |

D stays on `gemma4:26b`. The coding model was never better, and it was much slower, because it only partly fits in VRAM.

## Ablation

Not run. The `--tuning cases` measurement (Stages 1-2 only) would need about 2.5 more hours, beyond the Stage 5 time box (DECISIONS 10). Without it, the effects of the case changes and the D changes cannot be separated by measurement. What can be said from the data:
- E3 stops fell from 8 to 2, through the E3 replacements (Stage 2).
- D stops stayed at 7, with every D success coming from sampling (Stage 3).

## Accepted task

`click-format-help-list` (a04).
- Contract: `contracts/click/generated-step3c/format-help-list/`. Package: `tasks/step3c-generated/click-format-help-list/`.
- It is the same idea Step 3b accepted on this cell, now with 10 behaviour tests against Step 3b's 6.

Harbor 0.25.0 validation `20261126T145359Z-6d2c00` (`validations/click-format-help-list/.../summary.md`), 560 s:

| Run | Patch | Reward | Feature tests | Regression pass / fail |
|---|---|---|---|---|
| oracle | reference | **1** | behaviour 10/10 | 2434 / 0 |
| nop | none | **0** | behaviour 0/10 | 2434 / 0 |
| wrong-w1-targeted-r1 | wrapped lines indented by 1 space, not 2 | **0** | behaviour 7/10 | 2434 / 0 |
| wrong-w2-targeted-r2 | bullet without its trailing space | **0** | behaviour 2/10 | 2434 / 0 |
| wrong-w3-mechanical-any | `return None` | **0** | behaviour 0/10 | 2434 / 0 |
| wrong-w4-mechanical-any | item line removed | **0** | behaviour 2/10 | 2434 / 0 |
| oracle-repeat | reference | **1** | behaviour 10/10 | 2434 / 0 |

## Surprises

- **Removing a fault class does not raise acceptance.** The structured cases did what they were built for: five fault types went to zero. But the ideas they let through then stopped at the next strict check, C3 kind coverage, or at D.
- **The kind-coverage check sits in front of the repair built for it.** C3b-one can write a single case for a (rule, kind) pair, but the "every required kind" check fails C3b-values before C3b-one is asked. That cost 9 ideas, more than any other C3 cause.
- **Repair from the best D sample never worked**: 0 of 33. Six samples at temperature > 0 found every passing reference. The feedback with visible whitespace did not turn one failure into a pass.
- **A D failure can be a wrong case.** In a02 the best D sample returned `[args, 'partial']` where the case expected `args`, and the idea stopped at D. Its stop reason does not say that arbitration kept the case, so it is not clear from the reason alone whether arbitration ran. The call records for a02 are in the run directory.
- **Model loading dominated the extra time**, through other clients on the shared GPUs. Step 3b's counted run ran overnight with almost no loads.
- **Live fixes before the measurement.** The shakedowns found five bugs, each fixed in code with a commit:
  - the thinking cap was too low (`570f470`);
  - a body indented one level too deep (`60dbaca`);
  - a quoted Python string inside JSON (`896bcc8`);
  - a tuple compared with a JSON list, found on the superseded first start (`0b4d309`).

## Limitations

- **One seed (5), one cell plan, 11 of 15 cells.** One accepted task on each side cannot show a difference. Even 0 or 2 accepted would have been within noise.
- **The code was tuned on cells it was then measured on.** The shakedowns and the superseded first start used a01 and a02 of this plan.
- **The model mix changed.** About 9% of calls went to the secondary's `gemma4:31b` in both runs, but under more GPU contention in Step 3c. Time and load numbers depend on other users.
- **B ideas differ between the runs** because of temperature 0.2. So per-cell comparisons after B compare different ideas.
- **Tuples are compared as lists in structured cases** (`json_like`). A function that returns a list where a tuple is required passes.
- **No ablation**, so the effect of each stage is not separated.

## Next (not done, not measured)

1. Move kind coverage out of C3b-values into a fill step. A missing (rule, kind) gets one C3b-one call, the way E3 replacements do.
2. Code drops declared-but-unused slots, and asks again only for a case with an unknown slot.
3. Spend D's repair budget on more samples, or stop D early, and send a case that fails every sample identically to arbitration.
4. Measure again on a quiet GPU, or with a dedicated server, so time and load numbers mean something. Then run the `cases` ablation.

## Evidence index

- `00-environment.txt`: tools, the redacted config check, servers, and the full suite before any change.
- `PROGRESS.md`, `DECISIONS.md`, `BLOCKERS.md`.
- `d-side-test.md` and `.log`: the D model comparison.
- `dev-shakedown-*`: the shakedown reports. The superseded first start is `drafts/dev/20261126T124106Z-generate-92c8bf-superseded-tuples`.
- `measure-all.log`, `measure-all-report.md`, `measure-all-progress.md`: the measurement. The call records are in `drafts/20261126T132954Z-generate-079ead/`.
- `compare-before-after.md`: all comparison tables.
- `validations/click-format-help-list/`: Harbor evidence.
- `unload-after-measure.txt`: the model unload.
- `test-suite-final.txt`: the full test suite at the end. **385 passed, 1 skipped (network tests off), 1 xfailed (KL-1), in 853 s.** Before any Step 3c change it was 365 passed, 1 skipped, 1 xfailed; the 20 new tests are in `tests/unit/test_local_flow_3c*.py`.
