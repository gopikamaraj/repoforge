# Pipeline inventory (branch `integrate/debugger`)

This file lists every pipeline in the branch, taken from the code. Each entry gives three things:

- **entry**: its entry point;
- **steps**: the steps it runs. A step is in *italics* when it is a sub-step recorded inside a step;
- **stepper**: how it goes through the stepper now.

The stepper column uses five values:

* **own flow**: the run's steps are stepper steps, each with its own checkpoint.
* **entry + nested flow**: the entry point is the one-step `entry` flow (step `run`). A flow that runs inside it checkpoints every one of its own steps into the same session (`<n>-<flow>.<step>`).
* **entry**: the one-step `entry` flow. Its commands, model calls, files and decisions are captured inside that step, and the step re-runs from its checkpoint (a protected re-run).
* **shell**: a `.sh` orchestrator. It is not a session itself, but every `python` script and `repoforge` command it starts is one, linked to its parent through `REPOFORGE_PARENT_SESSION`. To make the shell script one session too, run `repoforge sessions run -- sh <script>`.
* **tool**: not a pipeline (the UI server, the trace tool, `sessions` itself). It is not captured.

Every row reached `repoforge.stepper.entry` the same way, either through `repoforge.cli:main` (`cli_main`) or through each script's `__main__` (`run_script`). Wave 1 (`research/wave1`) is **not merged**: on 2026-11-27 its trials were still running (a Harbor container and two Wave 1 Python processes). Its pipelines are listed at the end as not covered.

## Hackathon pipelines

| Pipeline | Entry | Steps (sub-steps captured) | Stepper |
|---|---|---|---|
| Step 1: snapshot | `repoforge repo snapshot`, `repo inspect` | repo: clone/pin check → snapshot → fingerprint (*git commands*) | entry |
| Step 1: single-task verification | `repoforge verify baseline\|run\|task\|replay\|show` | repo → sandbox (*docker build/run*) → gates G0–G6 (*decision `verify.gates`*: every gate with its verdict) → verdict → evidence | entry |
| Step 2: contract build | `repoforge task build` | build: render package → *docker build env/verifier (image ids)* → *calibration baseline / reference* (JUnit) → regression baseline → *decision `build.files`* (every emitted file with its hash) → build record | entry |
| Step 2: validate | `repoforge task validate` | validate: one *harbor-run* sub-step per matrix run (oracle, nop, each wrong patch, oracle repeat; ×2 on infrastructure retry). Each records the job, reward, feature/regression per-test results and its checks | entry |
| Step 2: factory | `repoforge factory run` | build + validate per contract (as above), report | entry |
| Step 2: variety / duplicate check | `repoforge variation report` | variety: per contract (*git show / git apply*) → *decision `variety.overlap`*: every pair × {functions, files, test API} Jaccard | entry |
| Step 3: drafting, direct flow | `repoforge factory generate --flow direct` | plan → per attempt: spec, suite, implement, adversary roles (*model calls with parse result*) → local checks (*docker runs, per-test*) → build → validate | entry (the direct flow is not stepped: KL in COVERAGE.md) |
| Step 3: replay drafter | `factory generate --replay-from drafts/<run>` | as the direct flow, with the model calls answered from the recorded run (*model calls recorded as `replay:<backend>`*) | entry |
| Step 3: config | `repoforge config check\|unload\|smoke` | settings check; smoke: one model call | entry |
| Step 3b/3c: local flow | `repoforge factory generate --flow local` | plan (*decision `plan.cell`*) → per attempt the **localflow** flow, nested: brief, ground, B ideas (*decisions `idea.filters`, `idea.novelty`, `idea.ranking`*), idea, C1, C2, C3, D (*model tries with public-case results*), E (*E1 render, E2 local runs with per-test results, E3 arbitration records, dropped cases*), F (*F1 targeted wrong patches, decision `F2.mechanical`*), C4, contract, G-build, G-validate, next-idea, verdict | entry + nested flow (16 steps per attempt) |
| Planner | inside `factory generate` (and `--plan-from`) | plan: grid state (*record `plan.grid`*: seed, cells, coverage) → cell scores → tie-break → chosen cell (*decision `plan.cell`*) | captured as sub-steps of the generate run |
| Novelty and contamination | `generation.novelty.check` (B filter; direct-flow spec check) | names at the pin → upstream history after the pin (*git log -S / git show*) → *decision `idea.novelty`* per identifier | captured as sub-steps |
| Study | `repoforge repo study`, `repo inventory`; inside generate | study: *git show per module* → API extraction → test-to-module map → areas (*records `study.api`, `study.test_map`, `study.areas`*) | entry |
| Roles table | `repoforge factory roles` | reads call records → table | entry |

## Research pipelines

| Pipeline | Entry | Steps (sub-steps captured) | Stepper |
|---|---|---|---|
| Phase 0: spec-compiled pipeline (Stages 5–6) | `scripts/research/pipeline.py` | **spec-compiled** flow: spec, reference (*decision `code.bindings`, one `search-try` sub-step per joint filling with its spec-test result, decision `code.holes`, `apply`; `model-rung` with one `model.round` record per round and the failing case sent back*), cases (*decisions `tests.cases`, `tests.differential`*), tests, sanity (*docker, per-test*), mutants (*one `mutant` sub-step each: mutated spec, equivalence, compile path, patch, run, killing tests*), instruction (*record `instruction.leak_check`*), contract (*decision `build.wrong_patches`*) | own flow (8 steps; 10 in a debug session with task build and validate) |
| Phase 0: calibration | `stage3_calibrate.py`, `stage3_hand_wrong.py` | derive tests → docker runs at the pin and with the hand-written reference (per test) | entry |
| Phase 0: synthesis | `synth_one.py`, `stage4_golden.py` | compile (as the reference step above) → docker runs of hand-written and IR tests | entry |
| Phase 0: reports | `stage3_table.py`, `stage6_report.py` | read evidence → markdown on stdout (stdout captured as the step's output) | entry |
| Phase 0: RQ1 labelling | `rq1_select.py`, `rq1_annotate.py` | git log query → selection (seeded) → annotations (hand labels in code) → report | entry |
| Phase 0: RQ6 inventory | `stage8_coverage.py`, `stage8_report.py`, `repoforge repo inventory` | pytest under coverage (*command*) → clusters → labels → report | entry |
| Phase 0: evidence capture | `capture.py` | runs one command, writes its output with a header | entry |
| Phase 1: commit replay | `scripts/research/replay.py` | per spec: *record `replay.target`* (commit, parent, era, spec) → *faithful* (spec tests at C and P, docker per-test) → *fail-to-pass set* → *complete* (compile on P, spec tests, F2P, parent suite, regression reruns) → *record `replay.verdict`* | entry |
| Phase 1: split, specs, reads | `p1_split.py`, `p1_specs_{flags,help,tasks,heldout}.py`, `p1_heldout_read.py`, `p1_preserving.py` | deterministic selection / spec writers / what may be read / behaviour-preserving check (docker) | entry |
| Phase 1: overlap and report | `p1_overlap.py`, `p1_report.py` | compile at the pin → changed functions → Jaccard / coverage tables | entry |
| Phase 1: regressions and freeze | `p1_regression.sh`, `p1_regression2.sh`, `p1_freeze.sh`, `p1_stage7.sh` | drive the scripts above and `task build/validate` | shell |
| Phase 2: pool and blind batches | `p2_pool.py`, `p2_read.py`, `p2_batches.py`, `p2_measure.py` (rounds first / repair1 / repair2), `p2_batch_report.py` | pool query → reads → batches → per round: replay of each spec (child sessions of `replay.py`) → report | entry; `p2_measure` starts `replay.py` sessions as children |
| Phase 2: eras and extensions | `p2_era_laws.py`, `p2_migrate.py`, `p2_anchor_history.py` | era baselines on a differential table (docker) / version targets / anchor history (git) | entry |
| Phase 2: dev set, overlap, D7 | `p2_devset.py`, `p2_overlap.py`, `p2_d7.py`, `p2_survivor.py` | dev set / functions-touched overlap / both D7 measures over every pair / the surviving mutant | entry |
| Phase 2: regressions and tasks | `p2_regress.sh`, `p2_final_regress.sh`, `p2_tasks.sh` | drive the scripts above and `task build/validate` | shell |
| Phase 3: model check | `p3_model_check.py` | one short model call twice, compared | entry |
| Phase 3: model-only calibration | `p3_golden.py`, `p3_stage2.sh` (→ `replay.py --model-only`) | model rung alone (*model rounds*) → hand-written tests in docker | entry (shell for the `.sh`) |
| Phase 3: reproducibility | `p3_repro.py` | model rung twice per spec → patches compared | entry |
| Phase 3: binding-gap benchmark | `p3_chain46.sh` (→ `replay.py --model`) | full ladder (binding, search, model) per spec | shell → entry |
| Phase 3: factory with `llm_patch` | `p3_stage7.sh`, `p3_stage7_retry.sh` (→ `pipeline.py --model`, `task build`, `task validate`) | the spec-compiled flow with the model rung, then build and validate | shell → own flow + entry |
| Phase 3: mutant patches | `p3_mutants.py`, `p3_tally03.py` | per non-equivalent mutant: model-written wrong solution (*model rounds*) → docker run; tally | entry |
| Phase 3: final regression | `p3_final_regress.sh` | drives the scripts above with no model | shell |
| Re-validation of the 11 tasks | `repoforge task build` + `task validate` on `contracts/research-ir/<id>` (as `p2_tasks.sh` / `p3_stage7.sh` do) | as Step 2 build and validate | entry |
| Step 3c comparisons | `scripts/step3c_compare.py`, `scripts/step3c_d_side_test.py` | tables from drafts / D alone against recorded D inputs (model calls) | entry |
| Docs generator | `scripts/debugger/steps_doc.py` | writes STEPS.md from the flows | entry |

## Tools (not captured)

`repoforge ui`, `repoforge trace import|index|findings` and `repoforge sessions ...`. The shell scripts `build_test_image.sh`, `calculator_lifecycle.sh` and `make_sample_project.sh` are setup scripts. Each `repoforge` command they run is captured.

## Wave 1 (`research/wave1`): not merged, not covered

The prompt allows merging Wave 1 only once it has finished, meaning its results file is committed and no Wave 1 process or container is running. On 2026-11-27 its worktree had uncommitted evidence, two Wave 1 Python processes and a Harbor trial container. So these pipelines are not in this branch and not covered:

- rule coverage;
- D1 agent runs (agent transcript, tool calls, final patch, per-rule test results);
- T1 cheat patches;
- T2 impossible tasks (including the mutant chooser, W1-D18);
- O1 metamorphic checks.

Once Wave 1 is merged, its scripts get the same `run_script` footer, and its agent runs need an `agents` sub-step (see COVERAGE.md).
