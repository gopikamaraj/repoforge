# Phase 5 results: edits that create code, stacking, a strict spec-test check, new tasks

Branch `research/phase5` (worktree `repoforge-debug`, from `research/phase4` at 3e89cfd). Pin: click 8.5.1 (cf19179). Not pushed.
Decisions: `DECISIONS.md` (P5-D1 to P5-D21). Architecture: ADR-R5 in `ARCHITECTURE_DECISIONS.md`. Limitations: "Phase 5 advisor" in `KNOWN_LIMITATIONS.md`. Evidence: `evidence/`.

## Headline

**Three new ACCEPTED tasks with new behaviour: variadic-min, count-cap and value-pattern.** Their references were built by the advisor's bundle rung. They score below the 0.5 duplicate threshold on both measures against all 22 existing tasks: the 11 tasks, Step 2's tasks (conflicts-with, duration, envvar-error-hint, invoke-parameter-source, metavar-ellipsis), the generated tasks, together-with and envvar-default.

| Task | Highest function-level score (D7) | Highest changed-line score |
|---|---|---|
| variadic-min | 0.333 (argument-hint) | 0.0 |
| count-cap | 0.333 (count-range, env-presence, envvar-first, option-example, option-hint) | 0.067 (max-uses) |
| value-pattern | 0.0 | 0.0 |

Model calls: **705 of 800** used, **95 left**. Every call ran on a local model (`gemma4:26b`, Ollama) and is logged in `evidence/model-calls.jsonl`.

## Targets

| Target | Result | Met |
|---|---|---|
| ≥3 new ACCEPTED tasks with new behaviour | **3**: variadic-min, count-cap, value-pattern | yes |
| ≥2 of 3 factory specs accepted | **3 of 3** ACCEPTED by Harbor (max-value, variadic-min, count-cap). max-value is accepted but does not count as new behaviour (0.667 against option-example and option-hint). | yes |
| ≥1 reference from the advisor or bundle rung | **6 of 6** Stage 4 references are bundles; Stage 0 ended all three factory specs at the human rung | yes |
| 0 patches the spec tests accept and the replay rejects | **0**: Stage 5 heuristic runs (E1 and E2, dev and held-out) and the model in-loop run on Phase 4's two cases (P5-D20). E1/E2 were not re-run in full with the model (see Stage 5). | yes, within what was run |
| Replay 100% byte-identical | references 6/6, mutants 17/17 (Stage 4); max-value re-run 4/4; E4 model 4/4; E4 heuristic 2/2 | yes |
| 11/11 re-validated | **11/11 ACCEPTED**, 32/32 wrong patches at reward 0 | yes |

## New tasks (Stage 4)

**The specs.**
- All six specs were written by hand, as specs only (P5-D8, P5-D12). Their `spec_provenance` is `human-authored`, meaning no factory model wrote them.
- The three Phase 3 factory specs are in `specs/click/new-p3/`. Phase 5's three were written by this Claude Code session, which runs the phase, and are in `specs/click/new-p5/`.
- Novelty and contamination (`evidence/04/novelty.txt`): none of the seven new keywords occurs at the pin. None occurs after it on `origin/main` or on any ref.

**The three tasks that count.**

| | variadic-min | count-cap | value-pattern |
|---|---|---|---|
| Spec | `specs/click/new-p3/variadic-min.ir.yaml` | `specs/click/new-p3/count-cap.ir.yaml` | `specs/click/new-p5/value-pattern.ir.yaml` |
| Grid cell (type / area / surface / rules) | feature / core-parsing / new-parameter / 3 | feature / core-parsing / new-parameter / 3 | feature / core-parsing / new-parameter / 3 |
| Rule kinds (existing contracts in that exact cell) | boundary (2), error-format (4), source-precedence (6) | boundary (2), error-format (4), output-format (2), source-precedence (6) | boundary (2), error-format (4), source-precedence (6) |
| Function-level / changed-line, highest against the 22 | 0.333 / 0.0 | 0.333 / 0.067 | 0.0 / 0.0 |
| Functions changed by the reference | `Argument.__init__`, `Parameter.process_value` | `Option.__init__`, `Parameter.process_value` | `<module>` (`import re`), `Parameter.__init__`, `Parameter.process_value` |
| Rung: spec / reference / tests / instruction / wrong patches | human / **bundle** / deterministic / deterministic / bundle | human / **bundle** / deterministic / deterministic / bundle + deterministic | human / **bundle** / deterministic / deterministic / bundle |
| Reference: parts, compiles, questions | new-kwarg + check-attr; 8; 3 | new-kwarg + check-attr; 6; 3 | new-kwarg + check-attr (adds `import re`); 7; 2 |
| Harbor: oracle | 1 (behaviour 53/53, guards 3/3) | 1 (behaviour 58/58, guards 2/2) | 1 (behaviour 51/51, guards 1/1) |
| Harbor: nop | 0 (behaviour 0/53, guards 3/3) | 0 (behaviour 0/58, guards 2/2) | 0 (behaviour 0/51, guards 1/1) |
| Harbor: wrong patches (rewards) | 4 (0,0,0,0) | 2 (0,0) | 2 (0,0) |
| Harbor: oracle repeat | 1 | 1 | 1 |
| Build twice: package tree SHA-256 (build 1 = build 2) | `013e11166ee5350d…` | `d84096f2c6d713ea…` | `0f1006b5c433b3b7…` |
| Build twice: verifier image tree SHA-256 | `a333e561381caf77…` | `53a5985caea26fa2…` | `43ffd837f92e6fa0…` |
| Ladder session | `20261128T140605Z-script-pipeline-795e50` | `20261128T141133Z-script-pipeline-1e3dd4` | `20261128T144107Z-script-pipeline-f9624a` |

The full Harbor matrix is in `evidence/04/harbor-new.md`: 6 of 6 ACCEPTED, and all 18 wrong patches at reward 0. Contracts are in `contracts/research-ir/<id>/`.

**Accepted by Harbor but not counted:**

| Task | Highest against the 22 existing (function / line) | Why not counted |
|---|---|---|
| max-value | 0.667 (option-example, option-hint) / 0.059 | function-level ≥ 0.5 |
| strip-length | 0.667 (max-uses) / 0.1 | function-level ≥ 0.5 |
| argument-lowercase | 0.333 / 0.0 | 1.0 function-level against variadic-min, another new task: only one of the two can count. It is the only new task in an empty grid cell (parsing, 2 rules). |

Among the three that count, no pair reaches 0.5 (the highest is 0.333). The full table is in `evidence/04/d7/d7.md` and the grid in `evidence/04/grid.md`.

**Build twice** (P5-D16, `evidence/04/build-twice.md`). Each contract was built twice and three things were compared:
- **(a)** 0 of 14 package files differ.
- **(a)** `repoforge-build.json` has 0 differing fields once the volatile fields are removed. Those fields are `build_id`, `built_at`, `contract_dir`, `calibration.image_build_seconds`, `calibration.runs.*.logs`, `calibration.runs.*.seconds`, `calibration.env_image_id` and `calibration.verifier_image_id`.
- **(b)** The env image tree (9,654 entries) and the verifier image tree (9,480 entries) are identical by content hash.
- **(c)** Harbor gave ACCEPTED twice, with every run's reward and test counts equal (5, 5 and 7 runs).
- **Extra:** the layer digests were also identical. The image ids differ, because an id hashes the creation time.

**Re-validation of the 11** after Stage 4 (`evidence/04/harbor-revalidate-11.md`): **11/11 ACCEPTED**, the 32 wrong patches at 0, and the oracle repeats equal. It took 178 minutes.

## Which kinds produced which patches

`evidence/04/kinds-by-patch.md`; the kinds are defined in P5-D2.
- **23 advisor patches** across the six specs (6 references and 17 wrong patches), plus 2 deterministic wrong patches. Every advisor patch is a bundle.
- **Parts by kind:** new-kwarg 29, check-attr 17, transform-attr 7, help-append 3. No accepted patch uses class-attr, module-const or the if-reordering kind.
- **References:**
  - new-kwarg + check-attr: variadic-min, count-cap, value-pattern;
  - new-kwarg + transform-attr: argument-lowercase;
  - 2 × new-kwarg + transform-attr + check-attr: strip-length;
  - new-kwarg + check-attr + help-append: max-value.
- **Wrong patches** are the same bundles compiled from the mutated spec, for example a check-attr at the wrong bound, or a new-kwarg alone for drop-validate.
- **Flip-precedence mutants** still do not compile. No kind reorders the sources of one option only.

## What stacking added

Without kinds that create code and stacking, the Stage 0 baseline (Phase 4's advisor, model-free) left all three factory specs at the human rung: 25 compiles each, no patch. With them, every Stage 4 reference and advisor wrong patch is a bundle of 1 to 4 parts. No accepted reference is a single candidate.
- **Partial credit.** A part that fixes some failing tests and breaks none becomes a state for the next part.
- **Seed bundles** (P5-D4). strip-length declares two keywords, and neither alone fixes a test, so the two are tried together.
- **Turn-taking between needs.** Without it, 2,318 checks starved strip-length's transform. With it, strip-length's bundle is found in 9 to 10 compiles.
- **Cost:** references took 5 to 25 compiles and 2 to 4 questions. Mutants took 1 to 9 compiles and no questions, because their ranker is the heuristic.

## Strict spec-test check (Stage 3 and P5-D20)

| Case | Phase 4 | Stage 3: Phase 4's patch through the gate (rebuilt from its decision log) | Stage 5: in the loop, model ranker |
|---|---|---|---|
| 3d029e03 (E1 dev) | spec tests accepted, replay rejected (4 regressions) | **rejected**: the same 4 `test_intrange_default_help_text[...]` tests broken (222 → 219); the upstream fix passes the gate | **rejected in the loop** (222 → 219, same 4 tests); the search went on to 40 compiles with no patch; 5 calls |
| bb7be1f6 (E1 held-out) | spec tests accepted, replay rejected (parent-suite regressions) | **rejected**: 893 → 708 passing; the upstream fix passes (894) | **rejected in the loop** (893 → 708); 40 compiles, no patch; 8 calls |

- Evidence: `evidence/03/strict-gate.{json,txt}` (session `20261128T134816Z-script-capture-dcb520`) and `evidence/05-loop/` (sessions `…-p5_run-00ec2d`, `…-p5_run-7b5982`).
- The gate's record does not name the candidate. "The same patch as Phase 4" is inferred from the identical broken tests and counts.
- A first Stage 3 run reported a false "passed": the old checkouts' pytest configuration turned a collection warning into an error, so 0 tests ran. That run is superseded (P5-D6).

## Stage 5: Phase 4's sets re-measured

Phase 5 settings throughout: 40 compiles, 12 questions, the strict gate in the loop, acceptance by the full replay. The **held-out rows are re-measured, not blind**: Phase 4 used those sets once.

| Set | Phase 5, heuristic | Phase 4, heuristic | Phase 5, model | Phase 4, model |
|---|---|---|---|---|
| E1 dev | 2/18 (70c673d3, 8967b81b) | 2/18 (same) | not re-run | 6/18 |
| E2 dev | 1/9 (32eec714) | 1/9 (same) | not re-run | 1/9 |
| E1 held-out (re-measured, not blind) | 0/9 | 0/9 | not re-run (only bb7be1f6, P5-D20: 0/1) | 2/9 |
| E2 held-out (re-measured, not blind) | 0/4 | 0/4 | not re-run | 0/4 |
| E4 dev | 1/23 (envvar-first m2) | 1/23 (same) | **3/23**, 260 calls | 2/23, 267 calls |
| E4 held-out (re-measured, not blind) | 1/12 (985ca165 m1) | 1/12 (same) | 1/12, 136 calls | 1/12, 135 calls |

- **E1/E2 with the model were not re-run.** Phase 4 spent 403 calls on them, and after E4 and the ladders fewer than 110 remained. The in-loop check on the two strict-check cases took 13.
- **The heuristic rows did not move.** Phase 5's kinds target keywords that a spec declares. The upstream E1/E2 commits mostly change existing behaviour, which is a likely reason; it was not tested item by item.
- **E4 dev with the model: 3/23 against Phase 4's 2/23.** The added item is envvar-default/m4-flip-activate-env-color-act. The first E4 dev run reached 4/23 but lost captured output (P5-D15), so it is superseded (`evidence/05/superseded-d6039b/`). The difference of 1 between the two runs is variance in the model's answers.
- **Replay:** E4 model 4/4 byte-identical (`evidence/05/replay-e4.txt`, session `…-3fb502`); E4 heuristic 2/2.

## Replay and capture

- **Advisor replay** (`repoforge advisor replay <sid>`) rebuilds every accepted advisor patch from its decision log, with no model: Stage 4 references 6/6 and mutants 17/17, and max-value's re-run 4/4 (`evidence/06/advisor-replay.txt`). For mutants it regenerates the mutated spec by id and checks it against the recorded one (P5-D14).
- **`sessions verify --no-rerun`:**
  - every counted session is fully captured (`evidence/verify/no-rerun-2.txt`, `no-rerun-3.txt`);
  - three superseded sessions lost command output to the Windows blob race (P5-D15) and fail it;
  - nothing reported depends on them.
- **Full verify** (re-run on the current code and compare after removing volatile fields), **13 of 13 counted model-free sessions reproducible:**
  - `full-model-free-2.txt` (29 Nov), 8/8. These are every session behind a Stage 5 heuristic number or a replay figure:
    - E1/E2 heuristic, dev and held-out: `…-33bcd3`, `…-2ebeb8`, `…-a11388`, `…-6d5c38`;
    - E4 heuristic, dev and held-out: `…-ccc63e`, `…-8a1690`;
    - E4 heuristic replay: `…-b0464a`;
    - max-value advisor replay: `…-f2f5f7`.
  - `full-model-free.txt` (28 Nov), 5 counted sessions reproducible:
    - duplicate scores: `…-8b4416`;
    - capture: `…-dcb520`;
    - Stage 4 advisor replays: `…-691b26`, `…-0111bd`;
    - E4 model replay: `…-3fb502`.
  - That file also has 4 sessions marked not reproducible. Each is superseded and backs no number:
    - `…-6628c7`, `…-69a1fb`, `…-2a2ef6`: E4 replays recorded before `--ev`, whose re-runs read Phase 4's folder (P5-D17; `evidence/06/env-audit.md`);
    - `…-823423`: the advisor replay from before the mutant fix (P5-D14).
  - `evidence/05` was copied before the 29 Nov chain. Afterwards it was byte-identical to the copy (`diff -rq`: 0 differences), so nothing needed restoring.
- **Stage 0's three baseline sessions** were recorded on the Phase 4 code, so a re-run on the current code is meant to differ. They pass `--no-rerun`, but they got no full verify, which would need a 3e89cfd checkout (P5-D21).
- **Settings on re-run:**
  - Sessions now restore their `RESEARCH_*`, `ADVISOR_*` and `P4_*` settings on re-run (P5-D19).
  - The audit of environment-dependent paths is in `evidence/06/env-audit.md`. Four places read or wrote the wrong folder, and no reported number changes.
- **Build twice was not a captured session.** `p5_build_twice.py` ran as a plain script. Its inner `task build` and `task validate` commands are captured sessions.

## Debugger links

The UI is at `http://127.0.0.1:8766/`; the debugger opens captured script sessions since P5-D18.

| What | Session | Link |
|---|---|---|
| variadic-min ladder (reference + mutants) | `20261128T140605Z-script-pipeline-795e50` | http://127.0.0.1:8766/#/dsession?sid=20261128T140605Z-script-pipeline-795e50 |
| count-cap ladder | `20261128T141133Z-script-pipeline-1e3dd4` | http://127.0.0.1:8766/#/dsession?sid=20261128T141133Z-script-pipeline-1e3dd4 |
| value-pattern ladder | `20261128T144107Z-script-pipeline-f9624a` | http://127.0.0.1:8766/#/dsession?sid=20261128T144107Z-script-pipeline-f9624a |
| max-value ladder (re-run, P5-D15) | `20261128T194858Z-script-pipeline-f5a77f` | http://127.0.0.1:8766/#/dsession?sid=20261128T194858Z-script-pipeline-f5a77f |
| argument-lowercase ladder | `20261128T142413Z-script-pipeline-ecf42b` | http://127.0.0.1:8766/#/dsession?sid=20261128T142413Z-script-pipeline-ecf42b |
| strip-length ladder | `20261128T142758Z-script-pipeline-56f854` | http://127.0.0.1:8766/#/dsession?sid=20261128T142758Z-script-pipeline-56f854 |
| Stage 3 strict gate | `20261128T134816Z-script-capture-dcb520` | http://127.0.0.1:8766/#/dsession?sid=20261128T134816Z-script-capture-dcb520 |
| In-loop strict check, 3d029e03 | `20261128T222756Z-script-p5_run-00ec2d` | http://127.0.0.1:8766/#/dsession?sid=20261128T222756Z-script-p5_run-00ec2d |
| In-loop strict check, bb7be1f6 | `20261128T223014Z-script-p5_run-7b5982` | http://127.0.0.1:8766/#/dsession?sid=20261128T223014Z-script-p5_run-7b5982 |
| E4 dev, model | `20261128T163624Z-script-p4_mutants-c18a4f` | http://127.0.0.1:8766/#/dsession?sid=20261128T163624Z-script-p4_mutants-c18a4f |
| E4 held-out, model | `20261128T154147Z-script-p4_mutants-2f8e5a` | http://127.0.0.1:8766/#/dsession?sid=20261128T154147Z-script-p4_mutants-2f8e5a |
| E1 dev, heuristic | `20261128T212914Z-script-p5_run-6d5c38` | http://127.0.0.1:8766/#/dsession?sid=20261128T212914Z-script-p5_run-6d5c38 |
| E2 dev, heuristic | `20261128T215523Z-script-p5_run-2ebeb8` | http://127.0.0.1:8766/#/dsession?sid=20261128T215523Z-script-p5_run-2ebeb8 |
| E1 held-out, heuristic | `20261128T220730Z-script-p5_run-a11388` | http://127.0.0.1:8766/#/dsession?sid=20261128T220730Z-script-p5_run-a11388 |
| E2 held-out, heuristic | `20261128T222133Z-script-p5_run-33bcd3` | http://127.0.0.1:8766/#/dsession?sid=20261128T222133Z-script-p5_run-33bcd3 |
| E4 dev / held-out, heuristic | `…-p4_mutants-8a1690`, `…-p4_mutants-ccc63e` | http://127.0.0.1:8766/#/dsession?sid=20261128T223226Z-script-p4_mutants-8a1690 , http://127.0.0.1:8766/#/dsession?sid=20261128T230526Z-script-p4_mutants-ccc63e |

## Model calls (705 of 800)

| Use | Calls |
|---|---|
| Stage 1 ladders (max-value, variadic-min, count-cap) | 10 |
| Stage 4 ladders (six specs; 9 in three superseded sessions) | 28 |
| E4 dev, first run (superseded, P5-D15) | 254 |
| E4 held-out | 136 |
| E4 dev, re-run | 260 |
| max-value ladder re-run (P5-D15) | 4 |
| In-loop strict check (P5-D20) | 13 |
| **Total** | **705** |

## Next phase

1. **Kinds beyond "a new keyword and what reads it".**
   - All six new tasks are one family, and only one fills an empty grid cell.
   - The missing kinds are reordering one option's sources (10 of 11 E4 failures are flip-precedence), a new method or override, and edits across two files.
   - These are what the empty cells (parsing, prompt, help-option, multi-file) need.
2. **Check for duplicates before building.** Three of six accepted tasks were duplicates at the function level, which wasted about 45 minutes of Harbor time. The functions a spec will touch are known once the advisor has the bundle, which is before `task build`. Run D7 at that point and drop or re-aim the spec.
3. **Re-measure E1/E2 with the model under stacking.** It needs about 400 calls. This phase spent them on E4, where the model's added item was one mutant.
4. **Verify against the recorded commit.** A full verify of a baseline session needs the code it ran on. Record the commit in the session and let `verify` re-run in a checkout of it.
5. **Name the candidate in the gate's record**, so a rejection can be matched to a patch without inference. Also run build twice as a captured session.
