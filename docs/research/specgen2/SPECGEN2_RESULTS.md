# Spec generation, round 2: results

Branch `research/specgen2` (from `research/specgen` at `9608874`). Repository: pallets/click 8.5.1 (`cf19179e`).
Pre-registration: `PREREG.md`, frozen at **`fdc26e1`** (Sun 29 Nov 2026, 22:26 IST). Decisions: `DECISIONS.md` (SG2-D1..SG2-D20).

**Headline:**
- **3 counted generated tasks:** a Path option with 3 interacting rules, a Choice option, and a Context setting.
  - Each is Harbor ACCEPTED, fully Lean-certified and strict-distinct against every accepted task.
  - Each was built twice identically and replays from its own decision log with no model.
- **The counted run as it happened counted 2.** Its attempt 1, the Path task, was ACCEPTED, but Lean reported it partial, because a pattern rule was dead in the committed tests.
- **How the 3 were reached:** three generator fixes found after the run (SG2-D17, D19, D20). The run's own specs were then re-run unchanged from their logs.
- No spec, test or package was edited by hand. The run's result as it happened is reported beside the final one throughout.

## Targets

PREREG SHA: `fdc26e1`. "Counted" means ACCEPTED in Harbor, Lean-certified where the ops are covered, and not a duplicate under the strict gate. The strict gate binds because the pre-registered measure failed calibration.

| Measure | Target | Result | Met |
|---|---|---|---|
| **Counted generated tasks** | ≥ 3 | **3** after the re-runs from logs; **2** in the counted run as it happened | yes, with the disclosure above |
| Distinct under the strict gate (S_site < 0.5 against every accepted task) | ≥ 1 | 3: nearest 0.1, 0.0 and 0.0 | yes |
| Counted task with 2–3 interacting rules | ≥ 1 | 1: Path, strip → minimum length → pattern | yes |
| Calibration: known duplicates and synthetic controls flagged | 100% | 68 of 70 at the best τ; 2 renamed-new-class controls missed at every τ | **no**, so the pre-registered measure is information only |
| Lean certification where ops are covered | 100% | 3 of 3 certified (71, 61, 54 certificates, all kernel-checked); 1 of 6 partial in the run as it happened | yes for the counted packages |
| Spec replays from its own decision log | 100% | 11 of 11 sessions of the counted run and Stage 0, byte-identical, with no model (`evidence/run-model-replay.txt`). Each re-run also replays its spec first and stops if it differs (5 of 5 identical). | yes |
| Rebuild twice, identical | 100% | 3 of 3: package files, image file trees and Harbor verdicts | yes. Choice and Context in `build-twice-pre-d20`, Path again after SG2-D20 in `build-twice-path-d20` |
| Manual edits to generated output | 0 | 0 | yes |
| Model calls | ≤ 400 | 119 | yes |

## Calibration of the pre-registered measure (Stage 1)

Calibration set: 31 accepted contracts (465 pairs), 63 synthetic controls, and 16 hand-labelled pairs that the strict gate flags. The labels were committed in `ce3caa9`, before any S_struct or S_behav score existed.

**Confusion table** (rule: duplicate when `S_site ≥ 0.5 AND max(S_struct, S_behav) ≥ τ`):

| Category | Expected | n | τ=0.1 | τ=0.2 | τ=0.25 | τ=0.3 | τ=0.5 | τ=0.6 | τ=0.8 | τ=1.0 | strict gate |
|---|---|---|---|---|---|---|---|---|---|---|---|
| known duplicate (prompt) | duplicate | 2 | 2 | 2 | 1 | 1 | 1 | 1 | 0 | 0 | 2 |
| judged duplicate | duplicate | 5 | 5 | 5 | 5 | 5 | 5 | 4 | 4 | 4 | 5 |
| control: rename | duplicate | 21 | 19 | 19 | 19 | 19 | 19 | 19 | 19 | 19 | 19 |
| control: value | duplicate | 21 | 21 | 21 | 21 | 21 | 21 | 21 | 21 | 21 | 21 |
| control: message | duplicate | 21 | 21 | 21 | 21 | 21 | 21 | 21 | 21 | 21 | 21 |
| judged distinct | distinct | 9 | 7 | **5** | 4 | 3 | 3 | 1 | 1 | 0 | 9 |
| strict-distinct pair | distinct | 449 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

**Verdict:** no τ flags every positive.
- **The rename controls of duration and key-value** have S_site 0.359 and 0.143, because renaming a new class renames every function it touches. Their S_struct and S_behav are 1.0, but the AND rule needs S_site ≥ 0.5.
- **The best τ that sets those two aside is 0.2.** There it flags 5 of the 9 judged-distinct pairs.
- **By the rule fixed in advance**, the strict gate is the only gate. The τ = 0.2 verdict is reported beside every task, for information only.

The 16 judged pairs are in `evidence/calibration-labels.json` and the scores are in `evidence/calibration-scores.json`.

## The counted tasks

Their specs come from the counted run, `runs/20261129T185957Z-specgen-model-s20261201`. The packages are from the re-runs from logs on the final code.

| | Path (attempt 1) | Choice (attempt 5) | Context (attempt 6) |
|---|---|---|---|
| Task | `click/specgen/trim-value-min-size-value-regex` | `click/specgen/trim-whitespace` | `click/specgen/strip-value` |
| Surface | keyword on `click.Path`, option | keyword on `click.Choice`, option | `context_settings` key on `click.Context` |
| Planner cell | feature / core-parsing / parsing / new-parameter, 3 rules | feature / core-parsing / parsing / new-parameter, 1 rule | feature / core-parsing / source-precedence / new-parameter, 1 rule |
| Shape | `opt-path/Path/strip+length-min+pattern` | `opt-choice/Choice/strip` | `ctx-text/Context/strip` |
| Rules in plain English | With `trim_value=True`, `--token` loses surrounding whitespace first. Then a value shorter than `min_size=3` characters is rejected. Then a value that does not fully match `value_regex='[a-z0-9]+'` is rejected. | With `trim_whitespace=True`, `--mode` loses surrounding whitespace before click checks it against red, green, blue. So `"  green  "` is accepted as `green`. | With `context_settings={'strip_value': True}`, the command's text option `--token` loses surrounding whitespace before any check. |
| Interacting rules | strip → minimum length (the length is measured after the strip, so `"  ab  "` is rejected); minimum length before pattern (`"!!"` fails at the length, so the pattern case needs a longer value) | strip → the library's own membership check | – (1 rule) |
| Model's choices | `token`, `trim_value`, `min_size`=3 (too-short), `value_regex`=p2 (no-match), errors `bad_parameter` | `mode`, choices c1, `trim_whitespace` | `token`, `strip_value` |
| Functions the reference changes | `types.py::<module>`, `Path.__init__`, `Path.convert` | `Choice.__init__`, `Choice.normalize_choice` | `Context.__init__`, `Parameter.type_cast_value` |
| **Strict gate** (binding): nearest task | 0.1 / 0.025 (key-value) | 0.0 / 0.0 (variadic-min) | 0.0 / 0.0 (variadic-min) |
| **Strict gate** against round 1's 5 tasks | 0.0 | 0.0 | 0.0 |
| **Pre-registered (τ=0.2, information only):** nearest | key-value: S_site 0.1, S_struct 0.031, S_behav 0.2 | strip-value: S_site 0.0, S_struct 0.059, S_behav 0.5 | trim-whitespace: S_site 0.0, S_struct 0.059, S_behav 0.5 |
| Pre-registered: highest S_struct / S_behav over all tasks | 0.154 / 0.667 | 0.098 / 0.5 | 0.125 / 0.5; **1.0 / 1.0 against round 1's Option strip** (S_site 0.0) |
| Verdicts | strict: distinct; pre-registered: not a duplicate | strict: distinct; pre-registered: not a duplicate | strict: distinct; pre-registered: not a duplicate |
| Rung per artefact | spec: code (enumerated), model chose ids; tests, mutants, instruction and Lean: code; reference: advisor (code candidates, heuristic ranker in the re-run) | same | same |
| Lean | certified, 71/71 | certified, 61/61 | certified, 54/54 |
| Harbor matrix (build 1 = build 2) | nop 0 (4/61), oracle 1 (61/61), repeat 1, wrong shift-boundary 0 (59/61), wrong drop-length 0 (58/61), wrong drop-strip 0 (58/61), wrong alter-strip 0 (58/61); regression 2434 passed, 0 failed | nop 0 (3/58), oracle 1 (58/58), repeat 1, wrong drop-strip 0 (57/58), wrong alter-strip 0 (57/58); regression 2434 passed, 0 failed | nop 0 (1/52), oracle 1 (52/52), repeat 1, wrong drop-strip 0 (51/52), wrong alter-strip 0 (51/52); regression 2434 passed, 0 failed |
| Rebuild (package tree sha256, both builds) | `f5c526b1ded2a399…` = same | `24c73c1aef9fdb79…` = same | `052ee4b5b10fdbf9…` = same |
| Image trees (env / verifier, both builds) | `d16bcc21c6657f88…` / `01cfa39aada07959…`, identical | `d16bcc21c6657f88…` / `f4079c994b5b5523…`, identical | `d16bcc21c6657f88…` / `8fea03437955bd6d…`, identical |
| Final session | `20261129T232532Z-spec_compiled-f2fa19` | `20261129T214222Z-spec_compiled-f51b3d` | `20261129T215803Z-spec_compiled-4eccdb` |

**Caveat on the Context task.** Its rule graph and behaviour are the same as round 1's Option strip task (S_struct 1.0, S_behav 1.0). It counts because the strict gate is site-only, and its code lands in different functions. Under the pre-registered rule it is also not a duplicate, because S_site is 0.0. A reader who weighs behaviour over code site should treat it as a new surface for a known behaviour.

**The new-class blind spot** (PREREG). None of the three tasks adds a class, so no manual check against duration, key-value or missing-prerequisite-error was needed.

## The counted run as it happened

`repoforge factory generate --repo click --count 6 --seed 20261201 --ranker model --cells spread`: 6 attempts in 98 min, 72 model calls.

| n | Shape | Rules | Harbor | Lean | Strict gate | Counted then |
|---|---|---|---|---|---|---|
| 1 | opt-path/Path/strip+length-min+pattern | 3 | ACCEPTED | **partial**, 69 checked: the pattern node is reached by no committed test | distinct (0.0) | **no** (Lean) |
| 2 | arg-path/Path/strip+length-max+length-min | 3 | – | – | – | no: `reference` failed. The bundle rung binds new parameters on Option only, and the advisor stopped on its compile budget (40) with a best candidate at 24 of 33 tests. |
| 3 | opt-path/Path/strip+length-max+length-min | 3 | ACCEPTED | certified, 75 | duplicate of attempt 1 (function 1.0, line 0.6) | no |
| 4 | arg-path/Path/strip+length-min+pattern | 3 | ACCEPTED | certified, 62 | duplicate of attempt 1 (function 0.667, line 0.727) | no |
| 5 | opt-choice/Choice/strip | 1 | ACCEPTED | certified, 60 | distinct (0.0) | **yes** |
| 6 | ctx-text/Context/strip | 1 | ACCEPTED | certified, 53 | distinct (0.333, function level) | **yes** |

**After the run**, three generator bugs came to light. Each was fixed in the generator, with a test, and never by editing output.

| Fix | Bug | Found by | Re-run |
|---|---|---|---|
| SG2-D17 | The pattern's mismatch case used `"!!"`, which the minimum length rejects first, so the pattern was dead in the tests. | Lean (`partial`) in the run | attempt 1 → Lean 70/70, 8/8 mutants killed, ACCEPTED |
| SG2-D19 | A transform-only feature got no guard test, so an always-strip solution passed. | reading test counts (`guards: 0`) for this report | attempts 1, 5, 6 → all ACCEPTED, Lean 71/61/54 |
| SG2-D20 | A length check on one value was worded "at least 3 values". | reading the instructions for this report | attempt 1 → ACCEPTED, Lean 71/71, strict-distinct (0.1); the reference is byte-identical, only `instruction.md` changed |

SG2-D18 fixed `specgen replay` (novelty is now read as it was at the run's start). It does not change any output.

**Re-runs:** each one replays the spec from its decision log, checks it byte-identical, and sends it unchanged through the full pipeline. That pipeline covers code rung, tests, mutants, instruction, Lean, build, the Harbor matrix and the gate. Superseded packages are kept, unedited, under the run's `superseded/aNN-vK/`.

**The re-runs changed the reference sites.** They use the heuristic ranker with no model calls, and the generated tests changed (a new guard).
- Choice's strip moved from `Choice.convert` to `Choice.normalize_choice`.
- Context's moved from `Parameter.process_value` to `Parameter.type_cast_value`.
- Both are still strict-distinct.
- The strict gate scores the reference that was built, so it depends on this choice (KNOWN_LIMITATIONS).

## Funnel by surface (counted run)

The 16 planner cells enumerate 940 (cell, shape) pairs. These come to **259 distinct shapes**, which go through the filters in order (`evidence/funnel-by-surface.json`). A shape is counted once per keyword owner.

| Surface (owner) | Shapes | Reachability | Interaction | Duplicate (predicted sites) | Survived | Chosen | ACCEPTED | Lean certified | Strict-distinct |
|---|---|---|---|---|---|---|---|---|---|
| opt-path (Path) | 21 | 3 | 7 | 9 | 2 | 2 | 2 | 1 (2 after SG2-D17) | 1 |
| arg-path (Path) | 21 | 3 | 7 | 9 | 2 | 2 | 1 | 1 | 0 |
| opt-choice (Choice) | 1 | 0 | 0 | 0 | 1 | 1 | 1 | 1 | 1 |
| ctx-text (Context) | 2 | 0 | 0 | 0 | 2 | 1 | 1 | 1 | 1 |
| opt-text (Option / Parameter) | 36 + 36 | 4 + 4 | 20 + 20 | 12 + 12 | 0 | – | – | – | – |
| arg-text (Argument / Parameter) | 36 + 36 | 4 + 4 | 20 + 20 | 12 + 12 | 0 | – | – | – | – |
| opt-int (Option / Parameter) | 14 + 14 | 7 + 7 | 4 + 4 | 3 + 3 | 0 | – | – | – | – |
| opt-count (Option / Parameter) | 7 + 7 | 4 + 4 | 1 + 1 | 2 + 2 | 0 | – | – | – | – |
| opt-multi (Option / Parameter) | 7 + 7 | 0 | 4 + 4 | 3 + 3 | 0 | – | – | – | – |
| arg-var (Argument / Parameter) | 7 + 7 | 0 | 4 + 4 | 3 + 3 | 0 | – | – | – | – |

**By rule count:**

| Rules | Shapes | Reachability | Interaction | Duplicate | Survived | Chosen | ACCEPTED | Lean certified | Strict-distinct |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 63 | 4 | – | 56 | 3 | 2 | 2 | 2 | 2 |
| 2 | 104 | 16 | 64 | 24 | 0 | – | – | – | – |
| 3 | 92 | 24 | 56 | 8 | 4 | 4 | 3 | 2 (3 after SG2-D17) | 1 |

- **On the parameter classes** (Option, Argument, Parameter), every shape stops at a filter. This is round 1's saturation: the code lands in `__init__` and `process_value`, which about 30 tasks already touch.
- **Every shape that survives** is on one of round 2's new surfaces.
- **Every surviving multi-rule shape** is a Path keyword with a strip followed by checks.
- **No 2-rule shape survives.** 64 of the 104 fail interaction: two checks alone do not interact under the four-way definition. Of the other 40, 16 have an unreachable rule (that filter runs first), and the 24 that do interact (a strip or lower, then a check) duplicate a predicted site.

## Changelog range measure (Stage 3)

**Selection, made by code** (`scripts/research/sg2_changelog.py`, rules in `range/RULES.md`): new-feature entries of `CHANGES.md` for click 8.0.0–8.5.1, which gives **27 entries**. The pin has `CHANGES.md`, not the `CHANGES.rst` the prompt names.

**Labels:** written by this Claude Code session (the person rung), to the rules committed before labelling. Nothing about them is automatic.

**Result: 0 of 27 in range.** 23 are out of range and 4 need a new op.

| Reason it is outside | Entries |
|---|---|
| terminal styling, I/O and progress bars (termui) | 5 |
| a new decorator, exception class, repr or class attribute (command) | 5 |
| not library behaviour (the project's own tests or documentation) | 4 |
| something on the Context: parameter source, `Context.invoke` | 3 |
| a new public method (typing API) | 2 |
| shell completion | 2 |
| CliRunner (testing) | 2 |
| needs a new op: prompt behaviour (2), a default on a variadic argument, a new method on Choice | 4 |

**Label wording.** The labels were committed (`46338f7`, 22:41 IST) 16 minutes before the Context surface (SG2-D15, `31b78a7`), so three reasons say "no Context surface".
- Read against the final generator, those three entries are still not in range. The Context surface carries only transforms, and the entries need `record_state` (the parameter source) or `Context.invoke`.
- They would move from "out of range" to "needs a new op", because the surface now exists but the behaviour does not. The count in range stays **0**.
- The committed labels are not changed.

**What this means:** click's own feature work across 8.0–8.5 is almost never "a new keyword with a check". The round-2 surfaces widen where such a keyword can live, not the kind of work.

## Clean-up (Stage 0)

| Item | Result |
|---|---|
| Placement fix | SG2-D1: a function's docstring is never a candidate position, with a test. It caused round 1's transforms to sit above `process_value`'s docstring. |
| Re-run choose for round 1's lost logs | Attempts 1–4, whose round-1 logs were overwritten (SG-D15), were chosen again by the model with full logs. All 4 made **the same choices as round 1**. Stage 0 used 25 model calls in all. |
| Rebuild round 1's 5 tasks | All 5 ACCEPTED on the full Harbor matrix with the placement fix. Lean certified 53, 46, 53, 53, 53. Replay of all 5 sessions is byte-identical. |
| Offline suite | 756 passed after Stage 2. 764 passed and 1 failed after SG2-D19 (`test_stepper.py::test_posts_need_the_page_token_and_the_page_origin`, `ConnectionAbortedError`). **Final, on the committed code: 766 passed, 0 failed, 1 skipped (no local `.env`)** (`evidence/suite-final.txt`), including the 13 round-2 tests in `tests/unit/test_specgen2.py`. |
| The flaky UI test, 10 times | `test_trace_import_ui.py::test_read_only_and_safe_paths`: 10 of 10 passed (`evidence/flaky-ui-test-10x.txt`). |
| The stepper socket test, 10 times | `test_stepper.py::test_posts_need_the_page_token_and_the_page_origin`: **5 of 10 failed** in isolation, with `ConnectionAbortedError` (WinError 10053) (`evidence/stepper-test-10x.txt`). `src/repoforge/stepper/` and the test are unchanged since `9608874`. It is the same Windows race as the UI test: the server answers 403 without reading the body. Not fixed; recorded in KNOWN_LIMITATIONS. |

**A first Stage 0 run is superseded** (`runs/20261129T163807Z-…`, NOTE.md).
- It was stopped after 3 attempts, because the Stage 2 code-rung changes were being edited under it.
- Its 22 model calls are counted in the total.

## What was automatic and what was not

**Automatic, by code:**
- the planner cells and their spread order;
- enumeration of 940 (cell, shape) pairs;
- all six filters;
- the candidate lists the model chooses from;
- case derivation, tests, mutants, the instruction, the Lean certificates, contract assembly, Docker builds and the Harbor matrix;
- both gates, with no person in the loop.

**By the model** (local, through the factory's AdvisorClient): choosing ids from code-made lists, both the spec slots and the code rung's candidates in the counted run.
- 119 calls in all: 22 in the superseded Stage 0 run, 25 in Stage 0 and 72 in the counted run.
- The re-runs from logs used the heuristic ranker (0 calls).
- No paid API was used.

**By this Claude Code session:**
- the lexicon, catalogue and slot tables (from round 1);
- the new surfaces' generator code (SG2-D8..D15);
- the pre-registered measure and the 16 calibration labels;
- the changelog labels;
- the decision to re-run specs from their logs after the generator fixes;
- the three fixes themselves.

**Manual edits to generated output:** 0. `MANUAL_EDITS.md` has no round-2 entry.

## Sessions (step debugger)

The links open in this worktree's debugger UI (`repoforge ui --port 8771`), which must be running.

| What | Session | Link |
|---|---|---|
| Path, final (SG2-D20) | `20261129T232532Z-spec_compiled-f2fa19` | http://127.0.0.1:8771/#/dsession?sid=20261129T232532Z-spec_compiled-f2fa19 |
| Choice, final (SG2-D19) | `20261129T214222Z-spec_compiled-f51b3d` | http://127.0.0.1:8771/#/dsession?sid=20261129T214222Z-spec_compiled-f51b3d |
| Context, final (SG2-D19) | `20261129T215803Z-spec_compiled-4eccdb` | http://127.0.0.1:8771/#/dsession?sid=20261129T215803Z-spec_compiled-4eccdb |
| Path after SG2-D19 (superseded) | `20261129T212441Z-spec_compiled-eb190b` | http://127.0.0.1:8771/#/dsession?sid=20261129T212441Z-spec_compiled-eb190b |
| Path after SG2-D17 (superseded) | `20261129T204945Z-spec_compiled-cf8b37` | http://127.0.0.1:8771/#/dsession?sid=20261129T204945Z-spec_compiled-cf8b37 |
| Counted run, attempt 1 (Lean partial) | `20261129T190123Z-spec_compiled-aec345` | http://127.0.0.1:8771/#/dsession?sid=20261129T190123Z-spec_compiled-aec345 |
| Counted run, attempt 2 (reference failed) | `20261129T192216Z-spec_compiled-58f878` | http://127.0.0.1:8771/#/dsession?sid=20261129T192216Z-spec_compiled-58f878 |
| Counted run, attempt 3 (duplicate) | `20261129T192346Z-spec_compiled-8e8300` | http://127.0.0.1:8771/#/dsession?sid=20261129T192346Z-spec_compiled-8e8300 |
| Counted run, attempt 4 (duplicate) | `20261129T194148Z-spec_compiled-4966c0` | http://127.0.0.1:8771/#/dsession?sid=20261129T194148Z-spec_compiled-4966c0 |
| Counted run, attempt 5 (Choice, as run) | `20261129T200506Z-spec_compiled-6792cc` | http://127.0.0.1:8771/#/dsession?sid=20261129T200506Z-spec_compiled-6792cc |
| Counted run, attempt 6 (Context, as run) | `20261129T202355Z-spec_compiled-03292d` | http://127.0.0.1:8771/#/dsession?sid=20261129T202355Z-spec_compiled-03292d |
| Stage 0, round 1's opt-text/Option/strip | `20261129T175033Z-spec_compiled-08d6e4` | http://127.0.0.1:8771/#/dsession?sid=20261129T175033Z-spec_compiled-08d6e4 |
| Stage 0, round 1's arg-text/Argument/strip | `20261129T180506Z-spec_compiled-2eaf66` | http://127.0.0.1:8771/#/dsession?sid=20261129T180506Z-spec_compiled-2eaf66 |
| Stage 0, round 1's opt-text/Parameter/lower | `20261129T181814Z-spec_compiled-ab3092` | http://127.0.0.1:8771/#/dsession?sid=20261129T181814Z-spec_compiled-ab3092 |
| Stage 0, round 1's opt-text/Parameter/strip | `20261129T183202Z-spec_compiled-073692` | http://127.0.0.1:8771/#/dsession?sid=20261129T183202Z-spec_compiled-073692 |
| Stage 0, round 1's opt-text/Option/lower | `20261129T184642Z-spec_compiled-f749ef` | http://127.0.0.1:8771/#/dsession?sid=20261129T184642Z-spec_compiled-f749ef |

Every session listed was checked with `repoforge sessions verify <sid> --no-rerun`, and every step was captured: 11 of 11 each, except attempt 2, which stopped at `reference` and has 2 of 2 (`evidence/sessions-verify-run.txt`, `evidence/reval-replay-verify.txt`, `evidence/reval-d20-replay-verify.txt`).

## Evidence

All under `docs/research/specgen2/`:
- **Calibration:**
  - `evidence/calibration-*.json`
  - `evidence/calibration-confusion.md`
  - `evidence/controls/`
- **Runs:** `runs/*/`, with `attempts.json`, `summary.json`, `filters.json`, decision logs, specs, `model-calls.jsonl` and `superseded/`.
- **The counted run:**
  - `evidence/run-model.json` (with `.stderr.txt` and `.wall.txt`)
  - `evidence/run-model-replay.txt`
- **Re-runs:**
  - `evidence/reval-attempt1.txt`
  - `evidence/reval-d19.txt`
  - `evidence/reval-d20.txt`
  - `evidence/reval-replay-verify.txt`
- **Round 1 comparison:** `evidence/vs-round1.json`
- **Funnel:** `evidence/funnel-by-surface.json`
- **Range measure:** `range/`
- **Build twice:**
  - `evidence/build-twice-pre-d20.{json,txt}`
  - `evidence/build-twice-path-d20.{json,txt}`
- **Suites and tests:**
  - `evidence/suite-*.txt`
  - `evidence/flaky-ui-test-10x.txt`
  - `evidence/stepper-test-10x.txt`
  - `evidence/suite-final.txt`
  - `evidence/sessions-verify-run.txt`
  - `evidence/stage0-run-2.txt`
