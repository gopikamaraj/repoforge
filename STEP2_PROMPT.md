# RepoForge — Step 2: from one hand-made task to a factory

You are working on RepoForge, my entry for the Innodata AI Hackathon (Coding Task Factory track). Deadline: Sun 6 Dec 2026, 11:55 PM IST. **Time box for this step: finish by Sun 29 Nov.**
Read these before starting: `CLAUDE.md`, `docs/evidence/step1/STEP1_RESULTS.md`, `MANUAL_EDITS.md`, `KNOWN_LIMITATIONS.md` (Step 1 section) and ADR-022 in `ARCHITECTURE_DECISIONS.md`.

## Why this step
- The organisers judge "the factory, not the tasks". 25% of the score is "runs end to end on the supplied repository and generalises beyond one hand-prepared example", and 20% is meaningful variation.
- Step 1 proved one task by hand: `tasks/click-conflicts-with`, v1.1.0. Every file in it was hand-written (see `MANUAL_EDITS.md`).
- Step 2 replaces that hand work with RepoForge commands: a structured **feature contract** goes in, and a **validated Harbor package with evidence** comes out. The same commands then produce more click tasks that differ for real.

## Rules (non-negotiable)
- Never claim something passed unless you ran it and saw it. Never fabricate output. Paste real command output into the evidence files.
- Do not guess Harbor CLI flags or task.toml keys. Check them against the installed Harbor 0.25.0, as in Step 1.
- Stop and ask me before:
  - deleting anything outside this project
  - destructive git operations
  - **any paid or metered API call, including any LLM call**
  - pushing or merging
  - anything irreversible
- No API keys or secrets in any file.
- Generated packages must need **no manual edits**. If you must edit a generated file, log it in `MANUAL_EDITS.md` and fix the generator so the next build doesn't need it.
- Work on a new branch `step2-factory`. Commit in small steps. Do not push.
- Keep the factory repo-agnostic. Anything click-specific goes in a click **adapter**, never in the core.
- No second repository in this step (zod is Step 3).

## Decisions I have made (edit before running)
- **AI drafting:** `OFF`. Contracts, tests and reference patches are written by Claude Code in this session and checked by the validator. No API calls from RepoForge code. (If `ON`, ask me which credentials and budget to use before the first call.)
- **Real-agent run:** `OFF`. If `ON`, ask before running a real agent through `harbor run`.
- **Number of new click tasks:** 4, so 5 click tasks in total with Step 1's.

## 0. Preflight
1. Create branch `step2-factory` from `main`.
2. Record the tool versions in `docs/evidence/step2/00-environment.txt`, as in Step 1. Confirm the Docker daemon is running; if it isn't, stop and tell me.
3. Run the existing offline test suite (`python -m pytest -q`) and record the counts. If anything fails, tell me before going further.

## 1. Feature contract format
1. Define a versioned contract schema (pydantic, in `src/repoforge/contracts/`) and document it in `docs/contract-format.md`. A contract holds at least:
   - **repo:** URL, tag, full SHA and adapter name. The snapshot ID is filled in by the factory.
   - **task:** id, title and type (`feature` / `change` / `bugfix`), plus the variation tags (see §5).
   - **instruction:** the requirements as a developer reads them.
   - **reference patch:** a file path.
   - **feature tests:** a file path.
   - **wrong patches:** at least 2, each with a one-line description of the rule it breaks and the feature test names expected to fail.
   - **resources and timeouts.**
2. Write `contracts/click/conflicts-with.yaml` from Step 1's task. This is the **golden contract**.
3. Unit-test the schema. It must reject a missing SHA, fewer than 2 wrong patches and an unknown adapter.

## 2. Repo adapter interface + click adapter
1. Define an adapter interface (`src/repoforge/adapters/`) covering:
   - the base image (pinned by digest), the system packages, and how to fetch the repo at the SHA;
   - the dependency install command;
   - the regression test command and where its JUnit file goes;
   - the test-ID format used for baseline comparison;
   - protected paths: what the verifier copies from the pristine tree (ADR-022).
2. Implement `click` from what Step 1 proved: `uv sync --frozen --no-default-groups --group tests`, `less`, pytest, and `classname::name` IDs.
3. The core must not import anything click-specific. Add a test that enforces this (for example, a grep-style test over `src/repoforge/` outside `adapters/click*`).

## 3. `repoforge task build <contract>`
1. Generate the full Harbor package into `tasks/<repo>-<task-id>/`:
   - `task.toml` with `[metadata]` from the contract;
   - `instruction.md`;
   - `environment/Dockerfile` and `tests/Dockerfile`, from adapter templates;
   - `solution/` (patch + `solve.sh`);
   - `tests/`: feature tests, `test.sh`, `score.py`, and the two ID lists.
2. **Baseline and ID lists:** the factory runs the adapter's regression suite once at the pin, inside the verifier image, and writes `regression_baseline.txt` from that run. It also collects the feature test IDs. Store that run's evidence. If the baseline has failures, stop and report them; never silently drop them.
3. Carry over Step 1's fixes in the templates:
   - **no `test_outputs.py`** in the package;
   - **LF line endings** on every generated file, on every OS;
   - **stall fix in `test.sh`:** precheck output goes to a file instead of a `$(…)` pipe, and every uid-10001 process is killed after the precheck as well.
4. **Golden check:** building `contracts/click/conflicts-with.yaml` must produce a package that behaves like Step 1's on the validation matrix (§4). Show the file diff against `tasks/click-conflicts-with/` and explain every difference.

## 4. `repoforge task validate <package>`
1. Run the matrix through `harbor run` (not our own runner) and store evidence per run:
   - **oracle:** reward 1;
   - **nop:** reward 0, all feature tests failing, regression clean;
   - **each wrong patch:** reward 0, with at least its declared expected-failing tests failing;
   - **oracle repeat:** identical per-test outcomes.
2. Each wrong patch is applied through a temporary task copy, as in Step 1. Delete the copies afterwards; keep the logs.
3. **Classify every failure:**
   - **missing API:** nop failing with an `ImportError`, `AttributeError` or `TypeError` on the new API;
   - **assertion:** wrong behaviour;
   - **infrastructure:** Docker, build or Harbor exception. An infrastructure failure is **never** a pass or a fail: retry once, then report the package as `UNVERIFIED`.
4. **Output:** `validation.json` per package (verdict, every run, its reward fields and durations, log paths), plus a Markdown summary.
5. **Verdict:** `ACCEPTED` only if the whole matrix holds. Otherwise `REJECTED` (with reasons) or `UNVERIFIED`.
6. Reuse M1's evidence store for hashing and append-only storage if it fits. If it doesn't, explain why in an ADR.

## 5. Four new click tasks with engineered variation
1. **Define the variation axes** and how each is measured, in `docs/variation.md`:
   - **task type:** feature / change / bugfix;
   - **click area:** types, parsing, core context, formatting/help, testing utilities;
   - **rule kind:** source precedence, boundaries, ordering, error-message format, cross-parameter or cross-command interaction;
   - **public API surface:** new parameter, new type, changed behaviour of an existing call;
   - **measured overlap:** for each pair of tasks, compare the files/functions touched by the reference patches and the feature tests' API calls.
2. Propose **6 candidate tasks** that, together with Step 1's, cover at least 2 task types, 4 click areas and 4 rule kinds. Include at least one `change` and one `bugfix`.
   - For a bugfix, the bug must be **real at the pin** (show a failing reproduction) or **introduced by a documented ablation**, labelled as such.
   - For each candidate, give: what it is, its rules, proof that it's absent or that the bug is present, its variation tags, its 2 wrong patches and its likely size.
3. **Stop and show me the 6 candidates with a coverage table. Wait for my pick of 4.**
4. For each picked task: write the contract, then `task build`, then `task validate`. Iterate on the contract (not the generated files) until it's `ACCEPTED`.
5. Write the measured variation table (§5.1) for all 5 tasks into `docs/evidence/step2/variation.md`.

## 6. One command for everything
1. Add `repoforge factory run --contracts contracts/click/` that builds and validates every contract and writes `docs/evidence/step2/factory-report.md`: one row per task with verdict, rewards, durations and log paths.
2. Run it once from a clean state, meaning no cached task directories (Docker image caches may stay). Record the total wall time.

## 7. Evidence, docs, commit
1. Put Harbor job output for every run in `docs/evidence/step2/runs/`, excluding the `/app` artifact copies.
2. Write `docs/evidence/step2/STEP2_RESULTS.md`:
   - what was built;
   - the factory report table;
   - the variation table;
   - every surprise or deviation;
   - every limitation.
3. Update:
   - `ARCHITECTURE_DECISIONS.md` (contracts, adapters, validator verdicts);
   - `KNOWN_LIMITATIONS.md`;
   - `IMPLEMENTATION_STATUS.md`;
   - the "Current state" and "Next" sections of `CLAUDE.md`;
   - the README (setup and run commands for the factory).
4. Commit on `step2-factory` with clear messages. Do not push.

## Report back to me
- 5–10 lines:
  - what the factory does now, end to end, with real numbers;
  - which tasks were accepted or rejected, and why;
  - what surprised you;
  - total and per-task run times.
- Paste the factory report table and the variation table.
