# Known Limitations — M0 and M1

## Environment and verification coverage
- **Docker.** A daemon was started in the workspace for M1, so digest resolution now ran against a real daemon, but only for a *local* image (`LOCAL_ID` digest). A registry digest (`name@sha256:…`) has never been exercised.
- **Python 3.12: exercised in Step 2.** The host ran 3.12.7 on Windows, and the sandbox ran 3.12.16 (`python:3.12-slim`). M0/M1 were originally tested on 3.13.18 (Linux).
- **Linux and Windows; macOS not run.** Step 2 ran the full suite on Windows 11 with Docker Desktop (234 passed, ADR-023). macOS (case-insensitive filesystem, NFD filenames) has not been run.
- **Windows: case-only path twins** (`B.py` and `b.py`) cannot both exist in a checkout. Snapshots hash git objects, so the hash is still correct, but a working tree with such a commit checked out is incomplete. This is not detected (same as the case-collision item below).

## Snapshot semantics
- **Declared, not resolved.** `python_version`, framework and dependency class come from the files in the commit. Whether they install and run is an M1 question.
- **A lockfile is not proof.** `LOCKED` means a lockfile exists, not that it matches the declarations or that the build uses it.
- **Side-purpose requirement files count.** Oscar is classified `UNLOCKED` because of `requirements_migrations.txt`, which is not its main dependency source. Classification looks at every root requirements file equally.
- **Framework detection is shallow.** It covers Django, Flask and FastAPI by name, from root manifests and `manage.py` only. Monorepos with nested projects are not analysed.
- **Dirty check is all-or-nothing.** Any untracked, non-ignored file blocks a snapshot, even for `--commit <older>`, and there is no override flag. This is conservative by design but may be inconvenient in CI checkouts with build output.
- **Case-only path collisions are not flagged.** Paths differing only in case (`README` and `readme`) are hashed as separate files, which is correct for the commit. A checkout on a case-insensitive filesystem would collide; this is not detected yet.
- **Dangling symlinks are rejected,** including intentional ones. This may refuse a small number of real repositories.
- **Whole blobs are held in memory** while hashing. Very large binary files will raise peak memory; a streaming path would be needed for repositories with multi-GB blobs.

## Integrity and trust
- **The local store is tamper-evident, not tamper-proof.** Read-only permissions do not stop root or the owner. Someone who rewrites both `snapshot.json` and `snapshot.json.sha256` passes local checks; only `inspect --verify-source` (re-derivation from Git) or an external ledger catches it. Signing or a database-backed evidence ledger is M1+ work.
- **`repository_id` is descriptive, not authoritative.** It is derived from the remote URL when present. Two different repositories that share a URL (for example a force-pushed history) get the same ID. Snapshot identity does not depend on it (ADR-006).
- **Git configuration from the operator's environment is inherited.** Content hashing uses plumbing commands that configuration cannot alter. `git status` can be affected by settings such as `core.fileMode=false` (mode-only changes not reported as dirty); the hash still reflects the committed mode.

## Not implemented (by design, later milestones)
- **No PostgreSQL, invariants (G4) or test-quality gate (G5) yet.** They are reported as SKIPPED, non-mandatory.
- **No cloning from URLs.** `--path` must point at an existing clone.
- **No organiser exporter** (M5, blocked on organiser requirements).


---
# M1 limitations

## KL-1 (high): a hostile candidate can forge the test report
Candidate code is imported into the same Python process that pytest uses to report results. A patch that registers an `atexit` hook which overwrites `/out/*.xml` with a passing report and calls `os._exit(0)` makes G2 PASS for a wrong implementation. **Demonstrated**, not theoretical: `tests/verification/test_known_limitations.py` is a strict `xfail` that records it. In that experiment the regression gate happened to fail because the forged test names did not match the baseline; a careful forger would copy the names.
The exit-code check, the unpredictable file name and the JUnit hardening stop accidents and naive early exits (tested: `os._exit(0)` before reporting gives UNVERIFIED), not a patch written to attack this harness. Any claim made by a process that runs hostile code can be forged by that code, so a complete fix needs the judging to happen outside that process (for example per-test execution with the verdict derived from an out-of-process observer, or an RPC boundary around the candidate).
**Consequence:** treat PASS as trustworthy for code from our own factory (reference patches, ablation restoration), and as *evidence, not proof* for adversarial agent output until this is fixed.

## KL-2: flakiness detection is shallow
`--repeats 2` catches tests that flip often. A test failing 1 run in 20 will pass most verifications. Raise `--repeats` for final task validation; cost is linear.

## KL-3: Docker is not a perfect boundary, and was not rootless here
The daemon in the build workspace runs as root with cgroup v1, so this is not the rootless setup the Master Prompt prefers. A kernel or runtime vulnerability can allow container escape; a shared kernel means a hostile candidate is still hostile code on the host. `/work` and `/out` are bind-mounted host directories made world-writable so uid 65534 can use them; they are throwaway temp directories, but they are on the host.

## KL-4: image and environment
* `docker/test-runner.Dockerfile` (digest-pinned `python:3.12-slim` + pytest 8.3.3) was built and used in Step 2; all 26 Docker tests ran against it on Windows. M1's original runs used a local import of the workspace's Python 3.13.
* The sandbox has no network, so dependencies must already be in the image. Repositories with real dependencies need a per-repository image; building one was not automated.
* Python 3.12 still untested (host is 3.13.18).

## KL-5: test model
* pytest only. No unittest/nose runner, no `tox`, no parallel execution, no database-backed suites.
* One feature-test bundle directory per task; the bundle's own `conftest.py` is trusted.
* Test identity is JUnit `classname::name`. Parametrised IDs containing odd characters, or suites that emit duplicate names, make the gate UNVERIFIED.
* A collection error has no per-test identity, so at task start the missing-API failure is recorded once ("<collection>") rather than per test.
* Failure classes are guessed from exception text, not from pytest's structured data.

## KL-6: evidence and replay
* Tamper-evident, not tamper-proof (same as snapshots): someone who can rewrite a file, `evidence-manifest.json` and its digest forges a run. Copy manifest digests to a place the writer cannot reach.
* Replay compares verdict, gate statuses and per-test outcomes. It does not use the original random seed beyond `PYTHONHASHSEED`; tests that use other randomness are only reproducible if they seed themselves.
* Replay needs the same repository clone at `--repo`; the evidence stores the patch and test bundle, not the repository.
* Evidence copies the test bundle into every run (small here; wasteful for big bundles).


---
# Step 1 limitations (Harbor task on pallets/click, 2026-11-24)

Evidence: `docs/evidence/step1/STEP1_RESULTS.md`.

## KL-1 on Harbor: confirmed, partly mitigated
- **Code under test can write to `/logs/verifier/`.** Harbor creates that directory with mode `777` in the separate verifier container. Our pytest runs as uid 10001, and the probe in `test.sh` wrote there in every run.
- **Mitigated: direct reward writes (tamper run Ta, reward 0).** `test.sh` kills every uid-10001 process after each pytest run, then writes `reward.json` and `reward.txt` itself as root.
- **Partly mitigated in task v1.1.0: report forgery.**
  - **Tb, caught since v1.1.0.** An `atexit` hook in the candidate's `click/__init__.py` stripped `<failure>` elements from the JUnit file pytest had just written. It scored reward 1 under v1.0.0. Since v1.1.0, `score.py` rejects a pytest exit code that contradicts the report, and Tb scores 0.
  - **Tc2, still a false pass (reward 1, demonstrated).** The same forger also calls `os._exit(0)` inside pytest, so the exit code agrees with the forged report. Pytest's console in that run still printed `27 failed`.
  - **Why the console isn't a fix:** cross-checking it would be another heuristic, because the candidate process writes to the same stdout.
  - **The real fix** is the one KL-1 already names: judge outside the process that runs candidate code.
- **New, low: the verifier can be stalled.** A daemon started by the code under test inherited the stdout pipe of the precheck's command substitution and held the verifier for about 290 s. A longer-lived one would hit the 600 s verifier timeout. That gives a failed trial, not a false pass. Fix: send precheck output to a file and kill uid-10001 processes after the precheck as well.

## Task-package limitations
- **The regression check only covers what click's suite tests.** It requires every one of the 2434 baseline-passing tests to pass again.
- **`apt-get` packages are not version-pinned** (`git`, `less`, `ca-certificates`), and the image build fetches click from GitHub by SHA. A rebuild depends on Debian's repository state and on GitHub still serving the commit.
- **The agent runs as root** (`harbor lint --select ALL`: `root-agent`).
- **Only the oracle and nop agents have run.** The task's difficulty for real models is unknown.
- **`tests/test_outputs.py`** (the scaffold placeholder) is still in the package, unused.

## Environment notes (updates KL-4)
- **Python 3.12 is now exercised** (3.12.16 in `python:3.12-slim`), and a **registry digest** (`REGISTRY`) is now recorded by `repo snapshot`.
- **Windows host:** artifacts pass through the Windows filesystem, so file modes can change. `test.sh` uses `git -c core.fileMode=false`. The repository has `core.autocrlf=true`, so `.gitattributes` forces LF under `tasks/`.

---
# Step 2 limitations (factory, 2026-11-24)

Evidence: `docs/evidence/step2/STEP2_RESULTS.md`. Decisions: ADR-024.

## What the factory does not do
- **It does not write contracts.** AI drafting was OFF for this step. Claude Code wrote the four new contracts in session: instructions, references, tests and authored wrong patches. RepoForge renders, calibrates and validates them, and only the validator's evidence decides acceptance. No LLM call was made.
- **No real agent has run any task.** Real-agent runs were OFF, so only the oracle, nop and wrong-patch agents ran. Task difficulty for real models, and whether an instruction is clear enough, are unmeasured.
- **Validation is slow and sequential.** About 6–7 minutes per task (345–408 s in the final factory run), because each Harbor trial rebuilds the image layers and runs click's full suite (2434 tests).

## Test-design risks
- **One author writes the tests and most wrong patches.** Tests can be shaped to catch exactly the mistakes their author thought of. Partial mitigation: in C3 and C6 the wrong patches derived from public rejected PRs (#3839, #3775, #3790) are independent of us, and the tests caught all three without changes.
- **Guard tests deviate from STEP2_PROMPT §4.1's literal nop rule.** For change and bugfix tasks the nop run passes the guards by design (metavar-ellipsis 7 of 13, envvar-error-hint 6 of 15, invoke-parameter-source 5 of 18). Nop still scores 0, and every non-guard test must fail.
- **Some rules are our design, not upstream's.** The instructions state them explicitly, but an agent that follows upstream habits instead of the instruction fails:
  - **metavar-ellipsis:** an explicit `metavar=` gets `...`, while click's existing `nargs` convention leaves explicit metavars alone.
  - **invoke-parameter-source:** `INVOKE` sits between `ENVIRONMENT` and `DEFAULT_MAP`. This shifts the integer values of `DEFAULT_MAP` (4→5) and `DEFAULT` (5→6). The instruction says nothing may depend on them, and click's own suite passes, but third-party code that stored those integers would break.
- **The reference sizes are larger than the candidate estimates.** `duration` is +153 lines against an estimate of 50–70, mostly docstrings and the bound checks. Its difficulty may be over-estimated.

## Contamination
- **Public issue texts.** Three tasks have one: metavar-ellipsis (#3652), envvar-error-hint (#3914) and invoke-parameter-source (#2753). The instructions were written from the contracts, not copied from the issues, but the problem statements are public.
- **Public rejected PRs.** Two tasks have them: metavar-ellipsis (#3839, #3775, #3725) and invoke-parameter-source (#3790). All of them violate our specs, so copying one scores 0 (shown by validation). They still point a model at the right functions.
- **Where it's declared.** Every package carries `public_prior_attempt` in `task.toml`, so a benchmark user can filter by it.

## Step 3 drafting (generation) limitations
- **Paid-model spend was under-recorded once.** In Step 3 run 3, 13 Gemini calls timed out or dropped and were charged $0, and each run's budget started at $0. The owner's bill (more than about $5.30) exceeded the records ($2.09; $3.90 with worst-case charging of the failed calls). Both faults are fixed (ADR-027), but the records cannot say how much of the remaining gap comes from the unit price and how much from tax. See `docs/evidence/step3/cost-reconciliation.md`.
- **claude-cli drafts are not reproducible by re-running.** Headless Claude Code has no seed or temperature flag. Replay from the recorded call files (`--drafter replay`) is still exact. Its usage counts against the owner's subscription limits, not a money budget, and its reported cost is notional.
- **Mixed drafters.** In runs that use per-role chains, a task's spec and reference come from one model family (Claude) and its tests and wrong patches from another (gemma4). This independence is deliberate, but the acceptance rate cannot be attributed to a single model.

## Step 3b local flow limitations (2026-11-25)
- **Low yield.** The local-model-only flow accepted 1 of 15 attempts in the counted run (target 4), at 709 model calls and 181 min per accepted task. It is 912 calls and about 288 min when the five superseded starts are included. See `docs/evidence/step3b/STEP3B_RESULTS.md`.
- **Where it fails.** C3 stops the most ideas (17 of 45): the local model writes non-literal expected values, call cases without an expression, cases the pin already satisfies, and duplicate inputs. D stops 12: the reference still fails a public case.
- **Out of scope.**
  - Interactive behaviour (prompts, editors, pagers, terminals): such names are never anchors, and cases may not mock the function under test.
  - Bugfix cells: there is no reproduction step.
  - Case types other than `call` and `cli`.
- **Tests are tagged differently.** They use a plain `rule(...)` decorator defined in the test module, not `pytest.mark.rule`, because click's pytest settings turn unregistered marks into errors.
- **Every case runs with private standard streams** (`@own_streams`). Behaviour that writes to the real process stdout, rather than to a given file or a `CliRunner`, is checked only through those private streams.
- **Mixed models when the primary server is busy.** Calls fail over to a second Ollama server with a different model (`gemma4:31b`; 46 of 709 calls in the counted run). Each call records which server and model answered.
- **Fixes were found on the same seed.** The counted run's code includes fixes found on earlier, stopped starts of that run. Only its first cell had been attempted before.
- **Local paths in evidence.** Validation and build records contain absolute local paths, as in earlier steps.

## Step 3c local-flow tuning limitations (2026-11-26)
- **No measured gain.** `--tuning all` accepted 1 of 11 attempts on the counted run's cells, the same task Step 3b accepted there. It cost more: 529 calls and 163 min, against 475 and 126. See `docs/evidence/step3c/STEP3C_RESULTS.md`.
- **Narrow measurement.** One seed (5), one cell plan, and 11 of the 15 attempts: the run stopped at its time box. No ablation was run, so the effects of the case changes and the D changes are not separated.
- **Tuned on seen cells.** The shakedowns and the superseded first start used a01-a02 of the same plan.
- **The model mix and a shared GPU.** About 9% of calls went to the secondary's `gemma4:31b`. Other clients' models evicted ours often, so model loading took 1262 s, against 50 s in Step 3b's overnight run. Time numbers depend on other users.
- **Tuples compare as lists in structured cases.** JSON has no tuple, so `json_like` turns a returned tuple into a list before comparing. A list returned where a tuple is required passes these cases.
- **New C3 stops.** C3b-values must cover every required case kind in one answer. A missing kind fails the idea even though C3b-one could fill it (9 ideas). Unused or extra slots also fail it (4 ideas).
- **D repair does not work.** Repair from the best D sample fixed 0 of 33 tries. Only fresh samples passed.

## Measurement limits
- **Python-only function mapping.** Function-level overlap uses Python's AST. Method names in the test API are matched by name only, so `CliRunner.invoke` and `Context.invoke` count as the same API.
- **Same file, different functions.** Four of the five click tasks edit `src/click/core.py`. They share no function, but merge-level independence was not tested by combining patches.

## Carried over from Step 1
- **KL-1 status for generated packages: code under test can still write to `/logs/verifier/`.**
  - **Every Step 2 job shows it.** All 61 Step 2 Harbor jobs print `logs dir: 777 root:root` and `KL-1 probe: uid 10001 CAN write to /logs/verifier`.
  - **Direct `reward.*` writes stay mitigated.** The template kills uid-10001 processes after each pytest run and after the precheck, then root rewrites the reward files.
  - **Report-only forgery (Tb) stays caught,** by the exit-code cross-check in `score.py`.
  - **Exit-code forgery (Tc2) is still a false pass.** Every generated package shares Step 1's `test.sh` and `score.py` design, so they are no better and no worse.
  - **Not re-run in Step 2.** The tamper patches were not re-run against the generated packages.
- **Image packages.** `apt-get` packages are not version-pinned, and the agent runs as root (`harbor lint`: `root-agent`).

## Step debugger (branch `integrate/debugger`)

The debugger's known gaps are listed in `docs/debugger/DEBUGGER_RESULTS.md` §6: the local-run cache is not checkpointed, Cancel does not kill a running Docker or Harbor command, the direct flow is not stepped, and test mode needs the recorded run's environment.

Complete capture (ADR-031) has its gaps listed, each with the smallest change that closes it, in `docs/debugger/COVERAGE.md` and `docs/debugger/CAPTURE_RESULTS.md`. In short:

- a protected re-run cannot undo effects outside Python's file I/O (Docker images, `git` in `workspace/`, files a container writes);
- the direct flow (Step 3) is one entry step, not stepped;
- the interpreter records values and sources but not which IR nodes fired;
- shell scripts are sessions only through `repoforge sessions run`;
- Wave 1's pipelines are not merged, so they are not covered;
- sessions recorded before the key-order fix cannot re-run their prompt-building steps byte for byte;
- a re-run reads the step's recorded inputs only for entry steps; a flow step's re-run reads the spec and workspace files as they are now;
- `verify` keeps every re-run session it makes (a local-flow one is about 3.2 MB), until `sessions gc` removes them.

## Phase 4 advisor (branch `research/phase4`)

The full list is in `docs/research/phase4/PHASE4_RESULTS.md` (failures by cause). In short:

- **One edit per candidate.** Fixes that span sites or files cannot be reached: E1 dev 3, E2 dev 5, all E3 specs. There is no stacking of partial edits.
- **No template creates a definition** (method, class attribute, module constant) or reorders statements. Precedence-flip mutants (E4) are out of reach for this reason.
- **The spec interpreter's tests are weaker than the replay.** Twice (3d029e03 dev, bb7be1f6 held-out) a candidate passed the spec's tests but failed the upstream fail-to-pass or the parent suite. The replay rejected it, so the stricter check worked.
- **Model calls per accepted patch exceed Phase 3's writer** (about 29 to 42 against about 7). A failed item spends all 12 questions. Input tokens per accepted patch are lower.
- **The advisor's rate alone is no better than the writer's.** E1 held-out: 2/9 against 3/9. Together they solve different items.
- **E4 patches written before P4-D21 had CRLF scratch checkouts.** The recorded patch hashes of those runs do not match the rebuilt LF patches. The candidates match, and `p4_mutants.py --replay` rebuilds them deterministically.

## Lean certificates (branch `research/lean`)

- **Lean proves nothing about click's code.** The certificates are about the IR spec, its interpreter and its spec mutants; Harbor runs the tests against the code.
- **The Lean interpreter is not fully independent of the Python one.** Many details were decided by reading `interpreter.py` (LN-D23), so a mistake both share would not be caught by the cross-check.
- **Four tasks are not fully certified.**
  - count-range, default-context and count-cap are partial: the extension ops are out of scope.
  - duration is uncertified: the `number_with_units` grammar is not modelled.
- **Mutant certificates cover the spec mutant, not the compiled wrong patch.** After the release rebuild, one shipped wrong patch changes more parameters than its mutant: `option-example`'s `m2-flip-precedence-user-src`. Harbor still rejects it (`LIMITATIONS.md`). conflicts-with m1, named here before, belongs to `research-ir/conflicts-with`, which is not shipped (a strict duplicate, `tasks/SUBMISSION_SET.md`).
- **Bounded equivalence only.** Mutants dropped as equivalent are proved equal on the module's finite set of cases, not for all inputs.
- **Test-module drift (resolved in the release).** option-example's tests used to come from an older deriver: none of its 25 committed invocation cases was among the deriver's 31 at the time. The release rebuilt the contract from its spec (81 → 87 feature tests), re-certified it and re-validated it (`docs/release/DRIFT.md`); the certificates follow the rebuilt tests.
- **The pin clone's line endings.** A pin clone with `core.autocrlf=true` (Windows) makes the reference diff rewrite every line ending. Clone `workspace/click-pin` with `-c core.autocrlf=false`.

## Phase 5 advisor (branch `research/phase5`)

Full results: `docs/research/phase5/PHASE5_RESULTS.md`. Decisions: `docs/research/phase5/DECISIONS.md` (P5-D1..).

### The tasks
- **The new tasks are one family.** All six Stage 4 tasks add a keyword on a parameter and a check, transform or help item that reads it. Only `argument-lowercase` fills an empty grid cell (parsing, 2 rules). The others share the core-parsing / new-parameter cells with 2 to 6 existing contracts.
- **Three of the six accepted tasks are excluded as near-duplicates** (function-level score ≥ 0.5):
  - max-value scores 0.667 against option-example and option-hint;
  - strip-length scores 0.667 against max-uses;
  - argument-lowercase scores 1.0 against variadic-min, another new task; against the 22 existing tasks its highest is 0.333, so only one of the two can count. Both change the same two functions (`Argument.__init__` and `Parameter.process_value`), but their changed lines differ (0.143).

  The function-level measure is coarse for keyword tasks: any keyword task touches `__init__`.

### Search and model use
- **Model answers vary between runs.** In max-value's re-run (P5-D15) the model placed one check at a different site. The accepted reference was the same, but the path the search took was not. A re-run is only byte-identical through `advisor replay`, which rebuilds from the decision log; a fresh run asks the model again.
- **Flip-precedence mutants still do not compile** ("unresolved hole"). None of the kinds reorders an option's sources for one option only.

### Evidence and capture
- **Lost command output (P5-D15).** Before the `Blobs.put` fix, parallel candidate checks could drop the stdout and stderr of byte-identical runs on Windows. Three superseded sessions (`…-9ee199`, `…-2d0863`, `…-d77678`) fail capture for this reason, and their outputs cannot be recovered. Nothing reported depends on them.
- **Environment on re-run (P5-D19).**
  - Sessions recorded before P5-D19 do not restore their `RESEARCH_*`, `ADVISOR_*` or `P4_*` variables on re-run. A `verify` re-run of one of them can read or write the default (Phase 3 or Phase 4) folders.
  - The E4 replay keeps `--ev` (P5-D17) for that reason.
  - Phase 5's raw advisor call records are in `workspace/p4-drafts`, not a Phase 5 folder (`evidence/06/env-audit.md`).
- **Build twice compares content, not image ids** (P5-D16). Two builds of the same package get different image ids, because an id hashes the image config, which holds the creation time. The proof is file-for-file equality of the package, the images' exported file trees by content hash, and identical Harbor verdicts. Timestamps, owners and file modes inside the images are not compared.
- **The strict gate is a local filter** (ADR-R5). The adapter's file-to-test-module map (`GUARD_MODULES`) is hand-written and coarse. A change to a file that is not in the map gets no guard modules. The replay and Harbor still decide acceptance.

## Automatic spec generation (branch `research/specgen`)

Full results: `docs/research/specgen/SPECGEN_RESULTS.md`. Decisions: `docs/research/specgen/DECISIONS.md` (SG-D1..).

- **No generated task is counted.**
  - The counted run took six specs from the pinned repo to Harbor with no human-written spec, code or tests. Five were ACCEPTED and fully Lean-certified; one was stopped by a Docker outage.
  - All five duplicate an existing task at the function level, scoring 0.667–1.0 against count-cap, variadic-min or value-pattern.
- **The catalogue's surface is saturated for click.**
  - Every shape is a new keyword on Option, Argument or Parameter with a check, transform or help item. The code for these lands in `__init__` and `Parameter.process_value`, which about 30 existing tasks already touch.
  - Under the conservative site rule (SG-D16), 0 of 214 enumerated shapes pass.
  - A different surface is needed: a keyword on a type class, Command-level features, or bugfix and change tasks. None is implemented.
- **Shape recall is 0/27.** 25 of the 27 dev specs are bugfix or change commits with no new keyword, and the other 2 add no new keyword either. 17 use ops outside the catalogue. The enumerator produces only feature / new-parameter shapes.
- **No 2–3-rule shape survives.**
  - 106 multi-rule shapes fail interaction: two independent checks do not interact (SG-D5).
  - The interacting ones (a transform then a check) land in the same function as a single check, so they duplicate on sites.
- **The lexicon, catalogue and slot tables are hand-chosen.** The Claude Code session that ran the phase wrote them (SG-D4). Code enumerates from them, and the model only picks ids.
- **The code rung's site choice is the model's.** The duplicate score of a generated task depends on where the model places the code. The filter can bound this (SG-D16) but not predict it.
- **Code quality.** The rung inserted the transform above `process_value`'s docstring in all five ACCEPTED references, which turns the docstring into a plain string expression. Behaviour is unaffected and Harbor accepts. A human reviewer would move it.
- **The first counted run overwrote four of its six decision logs** (SG-D15). Its specs were restored from the sessions, and replay of those four attempts uses the recorded choices, not the full log.
- **A flaky UI test on this Windows host.** `test_trace_import_ui.py::test_read_only_and_safe_paths` failed intermittently with `ConnectionAbortedError` (WinError 10053) when the server refused a POST before reading its body. It failed 2 of 3 single runs on this branch. **Fixed on `release/submission`:** the UI server now reads the bounded body before any refusal (`src/repoforge/ui/server.py`), and the tests use one shared server helper (`tests/unit/_uiserver.py`).

## Automatic spec generation, round 2 (branch `research/specgen2`)

Full results: `docs/research/specgen2/SPECGEN2_RESULTS.md`. Decisions: `docs/research/specgen2/DECISIONS.md` (SG2-D1..).

- **The counted run as it happened counted 2 tasks, not 3.** Attempt 1 (Path, 3 rules) was ACCEPTED, but Lean reported it partial: its pattern rule was dead in the committed tests (SG2-D17). The 3 counted tasks are the run's own specs, re-run unchanged from their decision logs on the fixed generator (SG2-D17, D19, D20). No spec, test or package was edited by hand, but the generator changed after the run.
- **The pre-registered duplicate measure failed calibration** (PREREG.md). The strict gate is the only gate, and it has a known blind spot: it misses a renamed new class (duration and key-value rename controls score S_site 0.359 and 0.143).
- **The strict gate is site-only.** The Context task (`strip-value`) has the same rule structure and behaviour as round 1's Option strip task (S_struct 1.0, S_behav 1.0). It counts because its code lands in different functions (`Context.__init__`, `Parameter.type_cast_value`). A solver who did one would find the other familiar.
- **The strict gate depends on the code rung's site choice.** After SG2-D19 added a guard test, the code rung moved Choice's strip from `Choice.convert` to `Choice.normalize_choice`, and Context's from `Parameter.process_value` to `Parameter.type_cast_value`. Both still pass the gate, but the score belongs to the reference that was built, not to the spec.
- **Packages built before SG2-D19 keep the guard gap.** A transform-only feature had no guard test, so an implementation that always transforms, ignoring the keyword, passes every feature test. Affected and not rebuilt: round 1's five generated strip and lower tasks (rebuilt in Stage 0, before the fix) and Phase 5's `research-ir/argument-lowercase` (0 guard tests).
- **Packages built before SG2-D20 keep the length wording.** A length check on one value is worded "at least N values" in Phase 5's hand-written `research-ir/strip-length`. The tests and examples are right; only the Rules line misstates the unit.
- **The surface is still narrow.** Round 2 adds three surfaces (a keyword on `Path`, on `Choice`, and a `context_settings` key), with transform, length and pattern rules. Every counted task is a new keyword with a strip transform. The changelog range measure is 0 of 27 click 8.x feature entries in range (labelled by this session, see `range/RULES.md`).
- **Path arguments have no bundle-rung binding.** Attempt 2 (a Path argument, 3 rules) stopped at `reference`: the bundle rung binds new parameters on Option only, and the advisor ran out of its compile budget (40) with a best candidate passing 24 of 33 tests.
- **Multi-rule cells mostly fail interaction.** Of 196 filtered 2- and 3-rule shapes, 120 were rejected because their rules do not interact. Every surviving multi-rule shape is a Path keyword with a strip followed by checks.
- **Stepper test on this Windows host.** `test_stepper.py::test_posts_need_the_page_token_and_the_page_origin` fails intermittently with `ConnectionAbortedError` (the server answers 403 without reading the body), the same Windows race as the UI test above. It failed 1 of 2 full-suite runs and 5 of 10 isolated runs. `src/repoforge/stepper/` and the test are unchanged on this branch. The UI test passed 10 of 10 isolated runs in round 2. **Fixed on `release/submission`** with the UI server fix above: each of the formerly flaky tests passed 20 of 20 isolated runs, and the full suite passed 3 runs in a row (`docs/release/evidence/flaky-tests-20x.txt`, `docs/release/MERGE_NOTES.md`).

## UI revamp (branch `ui/revamp`)

- **Narrative text is a draft.** Every block in `src/repoforge/ui/content/` was drafted by Claude Code from the repository's documents and needs the owner's review. That includes the problem statement, idea, USP, prototype brief and technology stack.
- **No Stitch design pass.** The main repository's `.env` had no `STITCH_API_KEY`, so the screens were designed by hand (`design/DESIGN_CHOICES.md`).
- **Per-test results for the research tasks come from the pipeline's Docker runs, not Harbor.** The committed Harbor reports give per-task rewards only, and the per-test `validation.json` files were never committed. Step 2 and Step 3 tasks have per-test Harbor results.
- **Public/hidden and expected outcome per case** are derived again by the deriver on this branch. For specs on another branch (Phase 5) they show "not measured yet".
- **Build-twice hashes exist only for the three Phase 5 tasks.**
- **Branch data:** Phase 5 and Wave 1 numbers are read from their branches with `git show`. A clone without those branches shows "not in this clone".
- **The tracked-files secret check** on the Submission tab uses high-confidence patterns only. Test fixtures with fake secret-shaped values are listed separately.
- **The static export is a snapshot.** It is regenerated with `repoforge ui export`, and its Run it tab shows recorded runs only.
- **Live runs stay local.** A live Run it session writes only to `.repoforge/sessions/` and the data folder, both git-ignored. Its kill matrix is not part of the committed evidence: `docs/ui/evidence/live-max-uses-*` keeps a copy of one run.
- **Reopened sessions show "idle".** After the UI server restarts, a session that had ended reopens as "idle". Its steps and matrix are unchanged.
