# Phase 4 results: the model answers typed questions, code writes every edit

**Branch:** `research/phase4`. Code locked at tag `p4-locked` (8927c3c) before the held-out runs.
**Model:** gemma4:26b (local Ollama), temperature 0, seed 20261201, structured output, thinking off.
**Decisions:** `DECISIONS.md` P4-D1..D23. **Architecture:** ADR-R4. **Limitations:** `KNOWN_LIMITATIONS.md` §Phase 4.

## The idea and what was built

**The idea.** The model never writes code, specs or tests. Code lists the candidates and the model chooses among them:
- *where* (locate);
- *which edit kind* (template);
- *which edit* (fill: a ranking of 3);
- *which earlier decision was wrong* (diagnose).

Every answer must be an id from the listed options (a JSON-schema enum). Code makes every edit. A patch is accepted only by the spec tests (derived by the spec interpreter) and then the replay or Harbor. Every question, answer and check goes into a decision log, and `repoforge advisor replay <session>` rebuilds each accepted patch with no model.

**What was built:**
- the candidate generator: AST index, call graph, 16 templates, typed fills;
- the typed questions;
- the controller, with budgets of 25 compiles and 12 questions per item;
- three rankers: (a) model, (b) heuristic, which is the generator's own order with no questions, and (c) seeded random;
- the spec-test pool;
- the decision log and its replay;
- the ladder binding → search → advisor → Phase 3 writer → human, with the rung recorded per artefact, wrong patches included.

## Targets

| Target | Result | Met? |
|---|---|---|
| Held-out E2 site recall ≥80% | **88.9%** (8/9 true sites); E1 held-out 100% (11/11) | **yes** |
| E1 held-out advisor acceptance ≥2× Phase 3's rate on the same items, and above (b) | model **2/9**, Phase 3 3/9 (0.67×), heuristic 0/9 | **no** (above (b): yes) |
| Invalid answers ≤2% | held-out 0/291 (0%); dev 1/574 (0.17%) | **yes** |
| Output-cap hits ≤1% | 0 of 865 calls (dev and held-out); Phase 3 had 22% | **yes** |
| Decision-log replay byte-identical, 100% | **21/21** accepted patches (dev 16, held-out 5) | **yes** |
| Model calls per accepted patch below Phase 3's | held-out E1: 42 against 7.3; dev E1: 28.7 against 6.7 | **no** (input tokens per patch: 67k against 127k, about half) |
| ≥3 new ACCEPTED tasks via Harbor, ≥1 multi-site | 2 ACCEPTED (conflicts-with, duration; both multi-site, search rung), but they repeat Step 1/2 features; 0 from the advisor | **no** |
| 11/11 re-validated | 11/11 ACCEPTED (all-or-none after re-running one infrastructure-failed trial) | **yes** |

## Candidate recall (Stage 1; `evidence/01-candidate-recall.md`)

**Site recall** (top 50 sites by call-graph distance and the spec's terms; sites locked at fe67b57 before held-out):

| Set | Dev | Held-out |
|---|---|---|
| E1 (binding's patch as truth) | 96.0% (24/25) | **100%** (11/11) |
| E2 (upstream diff as truth) | 84.6% (44/52) | **88.9%** (8/9) |

Median list 50, p90 50.

**Misses and their causes:**
- module-level edits: 4271fe28, d314f45b, b64ea071;
- functions not reachable from the entries within depth 3: `Command.parse_args`, `Option.get_help_extra`, `*.to_info_dict` and `_unpack_args` in b64ea071 (a 29-site refactor), and `Command.format_help` in 684b3f5b (held-out);
- one site reachable but ranked out: `Parameter.value_is_missing`, 52nd of 128.

**Combination recall** (spec tests only, generator order, 300 checks per item, locked generator): E1 held-out **3/9**. The passing candidates sat at orders 77, 144 and 175, all beyond the 25-compile budget. The model reached two of them (1b0e19f5, c653ec82) on its first compile. E2 held-out **1/4** (3d3ea9c6, order 224). Dev: E1 7/18, E2 1/9. Of the 12 items with a passing candidate, only 3 have it within the first 25 (70c673d3 at 7, 8967b81b at 10, 32eec714 at 5). The rest need the ranking to move it forward, and that is the advisor's job. Details: `evidence/01-candidate-recall.md`.

**Is the known fix itself a candidate?** (exact match up to formatting, dev)
- E1: 5 of 18 are generated as written;
- E1: 2 of 18 are multi-file;
- E2: 4 of 9 are multi-file, and none is generated as written.

Equivalent edits do pass for some of the "not generated" items (28082793, 70c673d3, 32eec714).

## Model vs heuristic vs random

The same questions, budgets and spec tests for all three. E1/E2 counts are replay-encodable; E3 counts are spec-test-accepted references; E4 counts are accepted wrong patches.

| Set | Dev: model | Dev: heuristic | Dev: random | Held-out: model | Held-out: heuristic |
|---|---|---|---|---|---|
| E1 | **6/18** | 2/18 | 0/18 | **2/9** | 0/9 |
| E2 | 1/9 | 1/9 | 0/9 | 0/4 | 0/4 |
| E3 | 0/3 | 0/3 | 0/3 | 0/2 | 0/2 |
| E4 | **2/23** | 1/23 | 1/23 | 1/12 | 1/12 |
| **Total** | **9/53** | 4/53 | 1/53 | **3/27** | 1/27 |

**The answers carry real information.** With the same lists, the same budgets and answers from a seeded random generator, random accepts 1 of 53. The model accepts 9. Where the generator's order puts the fix far down, the model picks it on the first compile:

| Item | Fix's position in generator order | Model |
|---|---|---|
| 28082793 (dev) | 133 | 1 compile |
| 6c4a77ba (dev) | 621 | 1 compile |
| 1b0e19f5 (held-out) | 175 | 1 compile |
| c653ec82 (held-out) | 144 | 1 compile |

**Answer channel** (dev and held-out):
- 865 model calls;
- 1 invalid answer (retried and counted);
- 0 output-cap hits;
- 1.38 M input tokens and 88k output tokens.

Phase 3's writer had 22% output-cap hits, so its advice 1 ("fix the answer channel before the model") holds.

## Phase 3 vs Phase 4, per item (E1)

| Item | Split | Phase 3 writer (calls) | Phase 4 model (compiles / questions) | Phase 4 heuristic |
|---|---|---|---|---|
| 00393594 | dev | – (4) | **accepted** (25 / 12) | – |
| 047adef2 | dev | – (4) | – | – |
| 0b7a9acc | dev | – (4) | – | – |
| 271effb3 | dev | – (4) | – | – |
| 28082793 | dev | – (4) | **accepted** (1 / 3) | – |
| 2c70a0c1 | dev | **accepted** (1) | **accepted** (4 / 5) | – |
| 2cc7244b | dev | **accepted** (1) | – | – |
| 3d029e03 | dev | **accepted** (1) | spec tests only, replay rejected (4 / 5) | – |
| 4271fe28 | dev | – (2) | – | – |
| 607316f9 | dev | – (4) | – | – |
| 61f8101f | dev | **accepted** (2) | – | – |
| 6c4a77ba | dev | – (2) | **accepted** (1 / 3) | – |
| 70c673d3 | dev | – (3) | **accepted** (7 / 6) | **accepted** |
| 8967b81b | dev | **accepted** (1) | **accepted** (14 / 6) | **accepted** |
| 985ca165 | dev | **accepted** (1) | – | – |
| aa6f3601 | dev | – (4) | – | – |
| b36e3ede | dev | – (4) | – | – |
| bf1e8be9 | dev | **accepted** (1) | – | – |
| 06847da9 | held-out | – (4) | – | – |
| 0f71fe77 | held-out | – (2) | – | – |
| 144f3701 | held-out | – (4) | – | – |
| 17874977 | held-out | – (3) | – | – |
| 1b0e19f5 | held-out | **accepted** (1) | **accepted** (1 / 3) | – |
| a6e0d293 | held-out | – (4) | – | – |
| bb7be1f6 | held-out | **accepted** (1) | spec tests only, replay rejected (9 / 6) | – |
| c653ec82 | held-out | – (2) | **accepted** (1 / 3) | – |
| daa2d8e4 | held-out | **accepted** (1) | – | – |

| | Phase 3 writer | Phase 4 model | Union (the ladder's order: advisor, then writer) |
|---|---|---|---|
| E1 dev | 7/18 | 6/18 | **11/18** |
| E1 held-out | 3/9 | 2/9 | **4/9** |

The two approaches fail on different items:
- The advisor wins when the fix is a small edit the generator can express but ranks low.
- The writer wins on edits outside the grammar: three-atom conditions, two sites in one file, new branches.

Running them in the ladder's order improves acceptance over either alone.

## Failures by cause (`evidence/03-dev.md`)

| Cause | Dev (model) | Held-out (model) |
|---|---|---|
| Fix spans sites or files (no single candidate) | E1 3, E2 5, E3 3 | E3: both specs; E2: 684b3f5b (5 sites in two classes; `Command.format_help` is not reachable from the entries) |
| Candidate kind missing (template or grammar) | E1 5, E2 3, E4 14 (flip-precedence and flip-activate-env need reordering or re-keying sources) | E4: 10 of 11 failures are flip-precedence mutants; E2: e389b5ee (new message text with an f-string), f1a41de4 (a new `elif` branch computing the flag name) |
| No passing candidate in 300 generator-order checks (kind missing, or ranked beyond 300) | – | E1: 06847da9, 0f71fe77, 144f3701, 17874977, a6e0d293, daa2d8e4 |
| Generated, ranked too low for the budget | E1 3 (047adef2, 2cc7244b, bf1e8be9) | E2: 3d3ea9c6 (upstream edits 2 sites, but a single-site edit passes the spec tests at generator order 224) |
| Spec tests accepted, replay rejected (upstream fail-to-pass or parent suite) | E1 1 (3d029e03) | E1 1 (bb7be1f6) |
| Diagnose wrong | not separable | not separable |

On diagnose: of 102 dev diagnoses, 87 answered `fill` and 15 `site`. When the budget runs out, there is no way to tell whether another answer would have helped.

**The fixes made on dev, from the captured data:**
- **P4-D18, where the questions went.** Diagnose after every check used up the 12 questions at the first site.
- **P4-D19, a fill the generator never listed.** `help` + `inspect.cleandoc`.
- **P4-D20, the fill question.** It became a ranking of 3, with diverse options.

These took E1 dev from model 1/10 (before D18) to **6/18**. The heuristic stayed at 2/18 and random fell to 0/18. Two reproducibility fixes complete them:
- **P4-D21:** LF reference trees for E4 patches;
- **P4-D22:** advisor wrong patches in the ladder, plus its capture fix.

## Replay results

| Run | Accepted patches | Byte-identical rebuild from the decision log (no model) |
|---|---|---|
| Dev E1 (model 7 incl. 3d029e03, heuristic 2, random 1) | 10 | 10 |
| Dev E2 (model 1, heuristic 1) | 2 | 2 |
| Dev E4 (model 2, heuristic 1, random 1) | 4 | 4 (`p4_mutants.py --replay`; patches rebuilt with LF trees, P4-D21) |
| Held-out E1 (model 3 incl. bb7be1f6) | 3 | 3 |
| Held-out E4 (model 1, heuristic 1) | 2 | 2 |
| **Total** | **21** | **21 (100%)** |

Files: `evidence/03/replay-decision-logs.txt`, `evidence/05/replay-e1e2.txt`, `evidence/05/replay-e4.txt`, `evidence/0{3,5}/*/E4-*.replay.json`.

For comparison, Phase 3's writer produced byte-identical patches across runs for 2 of 5 items. A Phase 4 patch is a function of the decision log alone.

**Capture.** Every Phase 4 session is captured (`repoforge sessions verify --no-rerun`):
- the run scripts: 1 of 1 step each;
- the ladder sessions: 8 of 8 steps, or 2 of 2 for runs that stop at the reference.

**Full verify with re-runs** (Docker; model-free sessions, so a re-run cannot spend calls):
- the ladder session for duration (heuristic advisor): **8/8 steps** captured, re-runnable and reproducible (`evidence/04/verify-pipeline-duration-heuristic.txt`);
- an advisor run script (E4, one item): **1/1** reproducible after volatile fields (`evidence/03/verify-p4_mutants-single.txt`).

The first full verify of the ladder session found two steps that could not re-run: `reference` and `mutants` read the spec path without declaring it. The flow now declares it (`stepper/flows/spec_compiled.py`).

Sessions that call the model were verified for capture only. A re-run would call the model again.

## New tasks and their provenance (Stage 4; `evidence/04-ladder.md`)

| Task | Spec | Reference rung | Wrong patches | Harbor |
|---|---|---|---|---|
| conflicts-with | `specs/click/golden/conflicts-with.ir.yaml` (multi-site) | search | 4 (search rung; 9/9 mutants killed) | **ACCEPTED**: oracle 1 (88/88, guards 3/3), nop 0, wrong 0/0/0/0, repeat 1 |
| duration | `specs/click/golden/duration.ir.yaml` (multi-site) | search | 4 (search rung; 13/13 killed, 1 equivalent filtered) | **ACCEPTED**: oracle 1 (81/81), nop 0, wrong 0/0/0/0, repeat 1 |
| max-value | `specs/click/new-p3/max-value.ir.yaml` | unresolved: advisor 25 compiles / 12 questions; writer stopped (repeated prompt) | – | human |
| variadic-min | `specs/click/new-p3/variadic-min.ir.yaml` (held-out) | unresolved: advisor 25 / 12; writer 4 rounds | – | human |
| count-cap | `specs/click/new-p3/count-cap.ir.yaml` (held-out) | unresolved: advisor 25 / 12; writer 4 rounds | – | human |

**The two accepted tasks repeat existing features.** They are compiled from the spec by code, with no model and no hand edit; Phase 3's model-only calibration had produced no patch for them. But they implement the same features as Step 1/2's hand-written tasks, so they are counted, with that caveat, as new *packages*, not new *behaviour*.

**No task came from the advisor rung.** All three specs left unresolved need a new keyword argument, an attribute, a check and (for max-value) a help fragment: three or more sites with new code, which no single candidate expresses. variadic-min had a Phase 3 writer reference in Phase 3 but not now (Phase 3's writer outputs were not reproducible).

**11/11 re-validated** (`evidence/04/revalidate-11.md`, `evidence/04/revalidate-all-or-none-rerun.md`).

## Debugger: three sessions

The debug UI is at `repoforge ui --port 8766`. Each link opens a session's run page, where every step and every `advisor.*` question, decision and check can be inspected.

1. **Success: one question set, one compile** (held-out E1 1b0e19f5; the fix is 175th in the generator's own order):
   <http://127.0.0.1:8766/#/dsession?sid=20261128T092229Z-script-p4_run-bc67dc>
2. **Recovered by diagnose** (dev E1 2c70a0c1, item 6 of the session):
   - Three `transform-var` edits fail.
   - `diagnose` answers `fill`, and the fill question is asked again.
   - Its first pick (`help` → `inspect.cleandoc(help)`) passes, then the replay accepts it.

   <http://127.0.0.1:8766/#/dsession?sid=20261128T064513Z-script-p4_run-99aff8>
3. **Failure, all the way to the human rung** (held-out E3 variadic-min ladder):
   - binding: no `Argument` keyword is bound;
   - advisor: 25 compiles, 12 questions, no patch;
   - writer: 4 rounds, no patch.

   <http://127.0.0.1:8766/#/dsession?sid=20261128T105803Z-script-pipeline-7fbd26>

## Model calls

| Stage | Calls | Cap |
|---|---|---|
| 3 (dev; before D18 290, D18 103, probe 17, final 574) | 984 | 1,000 |
| 4 (ladder: advisor 48, Phase 3 writer 14) | 62 | – |
| 5 (held-out, once) | 291 | 500 |

No new model was pulled. The optional smaller-model run was skipped: Stage 3 used 984 of its 1,000 calls.

## Next-phase advice

1. **Stack partial edits.** The largest failure group is "spans sites or files" (11 dev items, every E3 spec).
   - Run the spec tests without `-x` to get each candidate's full failing set, which gives partial credit.
   - Keep candidates that fix some failing tests without breaking others, and check their unions.
   - The `assign` question (ops → sites) is built but unused; it can direct which sites to combine.
2. **Add candidate kinds that create code:**
   - a new keyword argument plus its attribute (`__init__` parameter + `self.x = x`);
   - a class attribute;
   - a module constant;
   - statement reordering, for source precedence: 10 of the E4 failures.

   max-value, count-cap and variadic-min all need the first kind.
3. **Keep the ladder's order: advisor first, writer second.** They fail on different items: E1 union 11/18 dev, 4/9 held-out. The advisor's cost is in failed items (12 questions each). Stop asking once the locate answer's sites are exhausted, and pass the rest to the writer.
4. **Make the spec-test check as strict as acceptance.** Twice the spec tests accepted a patch the replay rejected. Where upstream tests exist (E1/E2), run their fail-to-pass subset in the spec-test loop too.
5. **Measure diagnose separately.** Give it a budget it cannot exhaust, or replay logs with diagnose answers flipped. Its answers (`fill` 85%) cannot yet be judged.
6. **Out of scope here:** the help-output capability (the deterministic unlock with 19 commits) gets its own phase, as planned.
