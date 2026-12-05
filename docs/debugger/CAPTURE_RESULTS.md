# Complete capture: results (Stage 6)

Branch `integrate/debugger`, 2026-11-27. Design: ADR-031 and [CAPTURE.md](CAPTURE.md). Inventory: [PIPELINES.md](PIPELINES.md). Measured matrix and gaps: [COVERAGE.md](COVERAGE.md).

**In one paragraph.** Every CLI command and research script now runs as a captured session, with no flag needed. Each step records its inputs and outputs by hash, its decisions, its model calls (with checks), its commands (argv, cwd, image, exit code, output), the environment, its status, and a re-run recipe. Any step can be reopened with "Debug from here" (UI) or `repoforge sessions rerun`, and re-run alone. `repoforge sessions verify` checked 13 real runs, 50 steps in all. Every step was captured, re-runnable and reproducible: code steps by bytes after volatile fields, model and Docker steps by verdict. The 11 accepted tasks rebuild byte-identically with capture on. Wave 1 is not merged (unfinished), so its pipelines are not covered.

## 1. Pipelines covered and not covered

PIPELINES.md lists 39 pipelines: 14 hackathon and 25 research.

| | Pipelines | Why |
|---|---|---|
| **Covered: every step is a checkpoint** | spec-compiled pipeline (8 steps); local flow, `factory generate --flow local` (16 steps per attempt, nested) | Flows that run through the stepper. |
| **Covered: the whole run is one step, with every sub-step captured** | the other CLI commands (`repo`, `verify`, `task build/validate`, `factory run/plan/roles`, `variation`, `config`) and every research script with a `main`. Phase 0–3 scripts, including `replay.py`, `p3_repro.py`, `p2_*`, `p1_*`. | The one-step `entry` flow. Re-run is protected: the step reads its recorded inputs and the workspace is restored afterwards. |
| **Partly covered** | Step 3 direct flow and replay drafter: one entry step, not stepped (G1). Shell orchestrators (`p1_regression*.sh`, `p2_regress.sh`, `p2_final_regress.sh`, `p2_tasks.sh`, `p3_stage2.sh`, `p3_chain46.sh`, `p3_stage7*.sh`, `p3_final_regress.sh`): each Python command they start is a session, linked to its parent, but the shell itself is not (G4). | See COVERAGE.md §3. |
| **Not covered** | Wave 1 (`research/wave1`): its agent runs, D1 analysis, T2 mutant chooser | Not merged. On 2026-11-27 its last commit was T2 (14:22 IST), its D1 evidence was uncommitted, and no wrap-up results file was committed. The prompt allows the merge only once Wave 1 has finished (G10). |
| **Not captured, by design** | `repoforge ui`, `trace`, `sessions` | Tools that read sessions; capturing them would record the recorder. |

## 2. Matrix counts per pipeline

From COVERAGE.md §1. All were verified on the final code, Docker steps included (`--docker yes`).

| Run | Pipeline | Steps | Captured | Re-runnable | Reproducible | Not checked |
|---|---|---|---|---|---|---|
| phase0-report | Phase 0 reports (`stage3_table.py`) | 1 | 1 | 1 | 1 | 0 |
| step1-snapshot | Step 1 snapshot | 1 | 1 | 1 | 1 | 0 |
| planner | Planner (`factory plan`) | 1 | 1 | 1 | 1 | 0 |
| study | Study (`repo study`) | 1 | 1 | 1 | 1 | 0 |
| variety | Variety / duplicate check | 1 | 1 | 1 | 1 | 0 |
| phase0-synthesis | Phase 0 synthesis (`synth_one.py`) | 1 | 1 | 1 | 1 | 0 |
| localflow-a11 | Local flow, Step 3c attempt a11 (test mode) | 13 | 13 | 13 | 13 | 0 |
| live-spec-pipeline | Spec-compiled pipeline, `max-uses` | 8 | 8 | 8 | 8 | 0 |
| live-spec-build | Step 2 build, `max-uses` | 1 | 1 | 1 | 1 | 0 |
| live-spec-validate | Step 2 validate (Harbor), `max-uses` | 1 | 1 | 1 | 1 | 0 |
| live-local | Local flow, live attempt | 19 | 19 | 19 | 19 | 0 |
| live-replay | Phase 1 commit replay `4271fe28` | 1 | 1 | 1 | 1 | 0 |
| live-phase3 | Phase 3 model-written reference `00393594` | 1 | 1 | 1 | 1 | 0 |
| **total** | | **50** | **50** | **50** | **50** | **0** |

Fixture tests, one per pipeline mechanism, in `tests/research/test_capture_pipelines.py`. Each records a run, then verifies every step. The 8 that need no Docker passed (34 passed with the unit tests, 2 Docker tests deselected). The Phase 3 fixture now exists (`tests/fixtures/capture/p3-drafts/`, from the live run, checked for secrets: model name and digest only), and its test passed. The two Docker-marked fixtures (spec-compiled pipeline, commit replay) passed with Docker free (2 passed, 3 min 22 s).

## 3. Live check (Stage 5): verify, step by step

Each live run was a real run with capture on: Ollama `gemma4:26b`, local Docker, no cloud calls. Each was then verified with `--docker yes`. Verify re-ran every step from its checkpoint in test mode: the model answered from the run's own recorded calls, and Docker ran for real.

**1. Spec-compiled `max-uses`, then build, then Harbor validation.**
- **pipeline** (`20261127T154222Z-script-pipeline-8e1984`, 111 s), each step as code / model / Docker:
  - spec: Docker, same verdict;
  - reference: model, same verdict;
  - cases: code, yes;
  - tests: code, yes;
  - sanity: Docker, same verdict;
  - mutants: Docker, same verdict and same bytes;
  - instruction: code, yes;
  - contract: code, yes after volatile fields.
- **`task build`** (`…154414Z-cli-task-build-3b264e`, 100 s): Docker, same verdict.
- **`task validate`** (`…154555Z-cli-task-validate-10ce39`, 1,052 s, ACCEPTED: oracle 1, nop 0, 4 wrong patches 0, oracle repeat 1): Docker, same verdict. The re-run took 963 s.

**2. Local flow, one attempt on a fresh cell, live** (`…161952Z-cli-factory-generate-03ad0b`, seed 23, cell `change/termui/cross-command/new-parameter/2`, 39.1 min, 36 model calls). It ended **REJECTED** at C3. That is a real outcome: the model's C3b expressions were not valid Python, so the command exited 1.
- All 19 steps passed every check: brief, A, B, three ideas each through idea / C1 / C2, C3 twice, next-idea, verdict, and the command step.
- Code steps reproduced by bytes, model steps by verdict.
- The attempt stopped before D, so it has no Docker steps (G14).

**3. Commit replay `4271fe28`** (`…170117Z-script-replay-55ec53`, 55 s): Docker, same verdict. Its capture holds the target record, the faithful / fail-to-pass / complete sections with per-test results (9 tests), and the verdict.

**4. Phase 3 model-written reference, `00393594`** (`…170252Z-script-p3_repro-603d4f`, 119 s, the model rung twice, 8 model calls, 8 rounds): model, same verdict and same bytes.

**"Debug from here" in the UI.** For each run, steps were opened through "Debug from here" in test mode and re-run with **Step**. The screenshots are in `screens/`. Each case below shows three screens: the run view with the step's capture, the new session, and the re-run.

| Run | Code step | Model step | Docker step |
|---|---|---|---|
| spec-compiled | `cases`: pass, as the original (`capture-spec-code-*`) | none: the run made no model calls, since the reference came from bindings and search | `sanity`: pass, as the original (`capture-spec-docker-*`); `task build`: pass (`capture-spec-build-*`); `task validate`: opened only, a 15-minute re-run, already re-run by verify (`capture-spec-validate-*`) |
| local flow | `idea`: pass (`capture-local-code-*`) | `C3`: fail `expr_invalid`, as the original, on the 3 recorded calls, each marked "not sent (recorded)" (`capture-local-model-*`) | none reached (the attempt stopped at C3) |
| commit replay | (one entry step) | n/a | `run`: pass, as the original (`capture-replay-docker-*`) |
| Phase 3 | (one entry step) | `run`: pass, as the original (`capture-phase3-model-*`) | n/a |

Also: `capture-runs.png` (the Captured runs list) and `capture-run-dark-800.png` (dark theme, 800 px).

## 4. What the live check found, and fixed

The live runs found six defects that the fixtures had not. All are fixed; the last column names the test that covers each fix.

| Found | Effect | Fix | Covered by |
|---|---|---|---|
| Nested step checkpoints did not carry `runtime_opts`; only the flow's `.start` snapshot did. | A local-flow step after the first re-ran with default options (tuning `none`). Both C3 steps failed with "no recorded C3-cases call", and A and idea did not reproduce. | Every nested step checkpoint carries `runtime_opts`. Older sessions fall back to the `.start` snapshot. | `test_nested_flow_checkpoints_into_the_running_session` |
| "From here" did not map the spec-compiled pipeline's default contracts root (`contracts/research-ir`) to the session. | The `contract` step's re-run wrote correctly into the session, but verify compared files that were not there. | Mapping added. | live `contract` step: reproducible |
| Verify compared repository paths in whichever spelling each run wrote (relative or absolute). | `pipeline.json` differed only in path spelling. | Paths inside the repository are compared relative to it, on both sides. | the live `contract` step and every earlier row |
| A protected re-run read inputs as they are now. | After I restored the committed `max-uses` contract, the `task validate` re-run failed: "contract changed since the package was built". | Before a protected re-run, every input the step read that has changed since gets its recorded content back from the blob store (code excluded; a blob that redaction changed is never written). The current files are put back afterwards. The re-run's capture lists what was restored (`rerun.inputs`). The `task validate` re-run restored 14 inputs and gave the same verdict. | `test_a_rerun_reads_the_inputs_the_run_read` |
| `verify --step` replaced the session's whole report. | Summaries lost steps. | Partial results merge into the last full report. | (the live pipeline session's report) |
| A test-mode answer was recorded like a live call: same backend, only `seconds: 0`. | You could not tell per call whether the model was asked. | Each call record carries `sent` and `cost_basis`, and the UI marks unsent calls. | `test_phase3_model_written_reference` |

The first full-suite pass also hit a one-off `PermissionError` in "from here": a folder renamed right after copying, while Windows still held a handle on the new copies. The rename now retries, then falls back to copy-and-remove (`fromhere._move_dir`).

## 5. Storage per run type, and the gc policy

Measured with `repoforge sessions du`. A session's own folder holds its checkpoints, capture trees and logs. File contents, prompts, responses and command output go to a shared blob store, keyed by sha, zlib-compressed, text redacted. Each blob is stored once, however many sessions use it.

| Run type | Own folder per session | Blobs only that type uses |
|---|---|---|
| `repo snapshot`, `factory plan`, `stage3_table`, `synth_one` | under 0.05 MB | ~0 |
| `repo study`, `variation report` | 0.05–0.15 MB | ~0 |
| `task build` | ~0.04 MB | ~0.07 MB per build (11-task rebuild: 10 builds) |
| `task validate` (8 Harbor runs) | 0.1 MB | 0.6 MB |
| `pipeline.py` (with mutants) | ~0.4 MB | ~1.5 MB per pipeline (the mutants' Docker logs) |
| `replay.py`, `p3_repro.py` | 0.1 MB | ~0 |
| `factory generate --flow local`, one attempt | 1.4 MB | 0.2 MB |
| **debug sessions from "from here" / verify, local flow** | **~3.2 MB each** (copies of the run's drafts and work folders) | ~0 |

The whole 11-task rebuild (21 sessions) took 12.5 MB. The repository's session store holds 448 MB, and 409 MB of that is 126 local-flow debug sessions created by verify's re-runs.

**gc policy.** `repoforge sessions gc --keep-last N --keep-tagged [--apply]` keeps the newest N sessions, every tagged session (`capture-evidence`, `live-check`, `pitch` …) and every running one. It deletes the other session folders, then every blob that no kept session references. It is a dry run unless `--apply` is given. A dry run with `--keep-last 10 --keep-tagged` would keep 30 sessions and delete 140 debug sessions and 884 blobs, freeing 308 MB. It was not applied: deleting is the owner's call.

The recommended policy: tag what must be kept, and run `gc --keep-last 50 --keep-tagged --apply` after a verify sweep.

The smallest change to stop the debug-session growth: `verify` deletes its own re-run sessions for steps that reproduced, and keeps the others for inspection (G15 below).

## 6. Outputs unchanged

1. **The 11 tasks, rebuilt with the final code and capture on, are byte-identical to the step-debugger's Stage 5 builds.**
   - What was compared: the contract, the package (`repoforge-build.json` without its run-specific fields) and the evidence. `argument-envvar-help` exits 1 and writes no contract on both sides, as before.
   - How: two fresh exports of the working tree ran the 11 pipelines and 10 builds as 21 captured sessions.
   - Result: `identical 11 of 11`.
2. **Recorded Step 3c attempts in test mode give the recorded verdicts.**
   - a11 (`localflow-a11` above, final code): REJECTED at C1, with all three ideas `signature_invalid`, as recorded.
   - a04, replayed earlier on this branch with capture on: ACCEPTED (`format-help-list`). It made the same 58 calls in the same order with identical prompts, 9 identical local runs, and an identical `steps.jsonl`. The package differed only in its run id and contract hash.
3. **The live `max-uses` contract equals the pre-capture code's output byte for byte.**
   - It differs from the *committed* `contracts/research-ir/max-uses`, which predates later pipeline changes. The current code makes mutant m1 (flip-precedence) instead of m3, adds an `input` parameter to the test helper, and words the guard note slightly differently.
   - The live run overwrote the committed copy; I restored it with `git checkout`. Whether to regenerate the committed contract is the owner's call (it is a generated artefact: see MANUAL_EDITS.md).
4. **Test suite without Docker and network tests, final code: 686 passed, 1 skipped (no local `.env`), 29 deselected, in 9 min 58 s.**
   - An earlier pass, run while the rebuild was running, had 1 failure: the one-off `PermissionError` above, fixed since.
   - The two Docker-marked capture fixtures (`test_spec_compiled_pipeline`, `test_commit_replay`) were run with Docker free: 2 passed.

## 7. Gaps, each with the smallest change that closes it

The full table is in COVERAGE.md §3:

- **G1** The direct flow is one entry step. Run its per-contract loop through `nested_engine`.
- **G2** The interpreter's node firing is not recorded. Return the fired nodes and record them per case.
- **G3** Sub-steps are shown but cannot be re-run alone. Checkpoint at the pure sub-step boundaries (one Harbor run, one mutant).
- **G4** Shell orchestrators are not sessions. Use `repoforge sessions run -- sh <script>`, or port them to `main(argv)`.
- **G5** A protected re-run cannot undo container, `git` or non-Python writes. Re-run in a throwaway workspace copy.
- **G6** Children that are not entry points have no per-file reads. Add a `sitecustomize` hook when `REPOFORGE_PARENT_SESSION` is set.
- **G7** Docker re-runs use the image tag. Rewrite it to the recorded image id.
- **G8** Backfilled runs restart only at the unit start. Re-run them with capture on.
- **G9** Sessions from before the key-order and `runtime_opts` fixes re-run less faithfully. Re-record them.
- **G10** Wave 1 is not covered. Merge once it has finished, then run `coverage_runs.py` on it.
- **G11** Calls captured before the `sent` field cannot be told apart from live calls, except by `seconds: 0`. New sessions are fine.
- **G12** "Shared mechanism" pipelines were not each run. Add one small input per script to `coverage_runs.py`.
- **G13** Input restore covers entry steps only. Use the recorded spec blob and `put_inputs` for flow steps.
- **G14** The local flow's Docker steps were not reached live. Re-run the a04 replay on the fixed store with `--docker yes`.
- **G15** Verify keeps every re-run session (about 3.2 MB each for the local flow). Delete the ones that reproduced.

## 8. For the owner

- **Wave 1 was not merged.** It had not finished; see §1.
- **My Docker work delayed Wave 1 twice.** Its etiquette waits for containers not named `research-w1-*`. One agent waited 960 s, and `d1-option-example-A2-a2` waited 840 s at 14:30Z for `stupefied_tharp`, an unnamed container of mine. No Wave 1 agent has run since 15:20Z, so the live check (from 15:42Z) delayed nothing.
- **The key-order bug affected the earlier debugger.** The checkpoint store sorted dict keys, so a re-run, edit or fork from a checkpoint could render a different prompt than the run did. The restore bug (sessions started from a given state did not restore the runtime) also affected fork. Both are fixed (ADR-031, consequences).
- **The committed `max-uses` contract is stale** compared with the current pipeline (§6.3).
- **The debug UI runs at http://127.0.0.1:8766**: Captured runs → run → step → "Debug from here". The trace UI is still on 8765.
- **Scratch directories remain** in the session scratchpad (equivalence trees, live-run outputs). The repository's `.repoforge/sessions` holds the evidence sessions, tagged `capture-evidence` / `live-check`, plus untagged debug sessions that gc can remove.
