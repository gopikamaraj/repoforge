# RepoForge — Step 1: one hand-verified Harbor task on pallets/click

You are working on RepoForge, my entry for the Innodata AI Hackathon (Coding Task Factory track). Deadline: Sun 6 Dec 2026, 11:55 PM IST.
The project is in this folder (unzipped from repoforge-m1.zip). Read README.md, ARCHITECTURE_DECISIONS.md and KNOWN_LIMITATIONS.md before starting.

## Why this step
The organisers require every task package to follow Harbor v0.25.x. Each package has `task.toml`, `instruction.md`, `environment/Dockerfile`, `tests/` (feature + regression) and `solution/` (reference patch). Each package must pass three runs:
- **baseline:** the existing tests pass on the unmodified repo
- **oracle:** with the reference solution, the new tests pass
- **nop:** without the solution, the new tests fail

Before automating anything, prove one hand-made task works end to end on our chosen repo, pallets/click.

## Rules (non-negotiable)
- Never claim something passed unless you ran it and saw it. Never fabricate output. Paste real command output into the evidence files.
- Do not guess Harbor CLI flags or task.toml keys. Check `--help` and the generated scaffold first. If the docs and the CLI disagree, trust the installed CLI and note the difference.
- Stop and ask me before:
  - deleting anything outside this project
  - destructive git operations
  - paid API calls
  - anything irreversible
- No API keys or secrets in any file.
- Record every manual edit to a generated or scaffolded file in `MANUAL_EDITS.md` (what, why). The organisers require this disclosure.
- Do only Step 1. No task generator, no LLM calls, no second repo.

## 0. Preflight
1. Record the output of these commands in `docs/evidence/step1/00-environment.txt`:
   - `harbor --version`, `uv --version`, `docker version`, `git --version`, `python3 --version`
   - the OS and CPU architecture
2. Save the output of these commands to `docs/evidence/step1/01-harbor-cli-help.txt`:
   - `harbor --help`, `harbor run --help`
   - the help for whichever task-scaffolding command exists (`harbor init --help` or `harbor tasks --help`)
3. Confirm the Docker daemon is running. If it isn't, stop and tell me.

## 1. Pin click
1. Clone https://github.com/pallets/click into `workspace/click` (outside the RepoForge source tree, and git-ignored).
2. Choose the baseline commit as the latest **release tag** on the main line, and record the tag and full SHA.
3. Run `repoforge repo snapshot --path workspace/click --commit <SHA>` and record the snapshot ID.
4. Run click's own test suite at that SHA inside a Docker container:
   - use `python:3.12-slim`; record its digest
   - install click and its test dependencies exactly as click's repo specifies
   - record passed/failed/skipped counts
5. If any test fails at baseline, list it as a known failure, and tell me before going further.

## 2. Pick one feature
1. Propose **3 candidate features** for click that:
   - do not exist at that SHA (prove it with grep and by checking the docs and changelog)
   - have explicit rules or edge cases, not just a rename
   - need roughly 20–80 lines of reference code
   - can be tested through click's public API (e.g. `CliRunner`)

   For each, give: what it does, its rules, why it's absent, and 3–5 test cases.
2. **Stop and show me the 3 candidates. Wait for my pick.**

## 3. Build the Harbor task (after my pick)
1. Scaffold it with Harbor's own command into `tasks/click-<short-name>/`.
2. **environment/Dockerfile**
   - base: `python:3.12-slim` pinned by digest
   - put click at the pinned SHA in `/app` as a git repository (needed so `git apply` works), with dependencies installed
   - must **not** contain the feature tests or the solution
3. **instruction.md**
   - the requirements as a developer would read them: behaviour, rules, edge cases, the public API to add
   - no mention of test file names, and no hints copied from the tests
4. **solution/**
   - `patch.diff` holds the reference implementation
   - `solve.sh` runs `cd /app && git apply /solution/patch.diff`
5. **tests/**
   - `test_feature.py`: the feature tests
   - `test.sh`, which:
     - runs the feature tests and click's full existing test suite (the regression check)
     - writes JUnit XML for both into `/logs/verifier/`
     - writes `/logs/verifier/reward.json` with `reward` (1 only if every feature test passes **and** the regression suite has no new failures versus baseline, else 0), plus `feature_passed`, `feature_total`, `regression_passed`, `regression_failed`
     - also writes `reward.txt` with the same number
6. **task.toml**
   - task name and description
   - `[metadata]`: repo URL, tag, full SHA, task type (feature / change / bugfix), and `factory_version`
   - `source`
   - sensible `[verifier]` and `[agent]` timeouts and `[environment]` resources
   - **Verifier mode:** keep whatever the scaffold generates. If it uses `environment_mode = "separate"`, declare `/app` as an artifact, so the verifier sees the agent's changes. Prove this works in step 4.

## 4. Validate (each run must be real)
1. `harbor run` with the **oracle** agent on the task. Expected: reward 1.0.
2. `harbor run` with the **nop** agent. Expected: reward 0.
   - From the verifier logs, show that the 0 comes from **feature-test failures**, and that the regression suite still passed. That proves the baseline condition inside the same run.
   - Show it is not caused by a build error or a crash.
3. **Wrong-implementation check (our extra):**
   - write 2 plausible but **incorrect** patches (e.g. a boundary off by one, a rule ignored)
   - for each, make a temporary copy of the task with the incorrect patch as the solution
   - run the oracle agent on the copy
   - expected: reward 0, with at least one feature test failing for the right reason
   - delete the temporary copies afterwards; keep their logs
4. Run the oracle once more and confirm the result is identical (repeatability).

## 5. Evidence and report
1. Copy the Harbor job/trial output for every run into `docs/evidence/step1/runs/`. Exclude anything huge, such as image layers.
2. Write `docs/evidence/step1/STEP1_RESULTS.md` with:
   - pinned tag and SHA, and the snapshot ID
   - baseline test counts
   - a table: run | agent/patch | reward | feature x/y | regression pass/fail | duration | log path
   - every surprise or deviation from the docs
   - every limitation you noticed
3. Update `KNOWN_LIMITATIONS.md` with anything new, especially whether candidate code can tamper with `/logs/verifier/` from inside the verifier's pytest. Test this yourself if it's cheap; if not, note it as open.
4. Commit on a new branch `step1-harbor-click`, with a clear message. Do not push.

## Report back to me
- 5–10 lines covering:
  - what passed, with the real numbers
  - what failed
  - what surprised you
  - the exact time each run took
- Paste the results table.
