# Architecture Decisions

Baselines: *RepoForge Master Implementation Prompt* and *RepoForge Architecture and Technical Design v1.0* (November 2026).
This file records decisions taken during implementation, deviations from the baselines, and contradictions found between them.

## Contradictions and gaps found in the baseline documents

| # | Where | Issue | Resolution |
|---|---|---|---|
| C1 | Master §6 vs Master §12 / Arch Part 17 | §6 lists the full package tree (sandbox, runner, verification, evidence, persistence, reporting). §12 and Part 17 forbid placeholder implementations and future-milestone work. | Only M0 modules exist. Other packages are created when their milestone starts. No empty stubs. |
| C2 | Arch §3.8 vs §3.9, Master §7 | Public verdicts are PASS/FAIL/BLOCKED/UNVERIFIED/FLAKY, but error classification also emits `INVALID CHANGE` and `INVALID_RESULT`. These are not public verdicts. | **Resolved in M1 (ADR-014).** Internal error classes that map to verdicts; never PASS. Taken on the user's go-ahead ("build the next ones too") with the proposal made at the end of M0; reverse it if you disagree. |
| C3 | Arch §13 | `repoforge verify`, `verify --replay RUN_ID` and `verify show RUN_ID` make `verify` both a command and a group. | **Resolved in M1 (ADR-015).** `verify run`, `verify replay RUN_ID`, `verify show RUN_ID`, plus `verify baseline` and `verify task`. Same basis as C2. |
| C4 | Arch §11.3 vs Master §4/§10 | Arch: PostgreSQL for metadata in MVP. Master: JSON metadata + local filesystem initially, PostgreSQL later. | Followed Master: JSON + filesystem (ADR-004). |
| C5 | Arch §2.1 / Master §6 | Snapshot must record environment image and immutable digest, but no image exists until M1 builds one, and this workspace has no Docker daemon. | Optional `--image`; recorded as `NOT_REQUESTED` when absent (ADR-008). |
| C6 | Arch §6.7 | Dependency reproducibility has four classes (LOCKED, PINNED, UNLOCKED, CUSTOM) and no class for "nothing found". | Added `NOT_DETECTED` (ADR-009). |
| C7 | Arch §6.5 "Exclude generated artifacts" vs "Do not blindly exclude build, dist or generated" | "Generated artifacts" has no definition that avoids blind exclusion. | Policy v1 has no generic generated-artifact rule. Repositories declare them in a custom, versioned policy (ADR-005). |
| C8 | Arch §15.1 / Master §11 | The synthetic calculator lifecycle needs the M1 runner. | Done in M1: `scripts/calculator_lifecycle.sh` and `tests/verification/test_engine_docker.py::test_calculator_lifecycle`. |
| C9 | Earlier architecture reviews | Recommended automated mutation testing in the MVP. Arch §10.2 defers it and uses hand-written incorrect patches. | Arch §10.2 governs. Not an M0 concern. |

## ADR-001 — Implement only M0
**Decision.** Packages: `repoforge.core`, `repoforge.repository`, plus `cli.py` and `config.py`. Commands: `repo snapshot` and `repo inspect` only.
**Why.** Master §5 and §12; C1 above.

## ADR-002 — Hash the commit's Git tree, not the working directory
**Original wording.** Arch §2.1 says the source-tree hash identifies "the actual included repository files".
**Decision.** The manifest covers blobs recorded in the commit's tree, read from the object database (`git ls-tree -r` + `git cat-file --batch`). Working-tree files are never read.
**Why.** The dirty-tree check already guarantees that tracked files equal the commit. Reading from Git also removes every filesystem effect (ignored files, line-ending filters, permissions on Windows, case-folding) and lets `inspect --verify-source` work from any clone, even one checked out elsewhere.
**Impact.** Untracked-but-ignored files are never part of a task. M1 sandboxes must materialise the repository with `git archive <commit>` or a clean checkout, not by copying a developer's directory.

## ADR-003 — Git CLI via subprocess, not GitPython
Argument lists only, never a shell. `GIT_OPTIONAL_LOCKS=0` so `git status` never rewrites the target's index. Revisions starting with `-` are rejected, and `--end-of-options` is used to block option injection.

## ADR-004 — Local, append-only, content-addressed snapshot store
`<data_dir>/snapshots/<snapshot_id>/` contains `snapshot.json`, `snapshot.json.sha256`, `tree-manifest.tsv`, `files.json` and `hash-policy.json`. Each snapshot is written to a temporary directory, atomically renamed and made read-only. An existing directory is never modified. The data directory comes from `--data-dir`, then `$REPOFORGE_DATA_DIR`, then `./repoforge-data`. If the data directory lies inside the target repository and is not git-ignored, the snapshot is refused, because it would make the tree dirty. PostgreSQL arrives with the M1 evidence store.

## ADR-005 — Hash policy `repoforge-tree-v1`
- **Excluded:** `.git/`, `__pycache__/`, `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/`, `.tox/`, `.nox/`, `repoforge-data/`, `.repoforge/`, `*.pyc`, `*.pyo`.
- **`.venv/` and `venv/`:** excluded only when the directory contains `pyvenv.cfg`. Otherwise it is included with a warning (Arch §6.5, "do not blindly exclude").
- **`build/`, `dist/`, `generated/`:** included.
- **Custom policies:** loaded with `--hash-policy file.json` and must carry their own version label; reusing `repoforge-tree-v1` is refused.
- **What the snapshot records:** the policy version and the SHA-256 of the canonical policy JSON. Both are embedded in the manifest header, so a different policy always gives a different hash.

Manifest format (documented in `tree_hash.py`): tab-separated `path, git mode, size, sha256`, sorted by UTF-8 bytes. `source_tree_hash = sha256(manifest)`. It can be recomputed with `git` plus `sha256sum` alone; `TEST_RESULTS.md` shows this done.
**Deviation:** the git mode is part of each record. The architecture lists path, size and hash only, but an executable bit or a symlink changes behaviour, so it must change the hash.

## ADR-006 — Snapshot identity vs repository identity
**Problem found during implementation.** The first design put `repository_id` into the snapshot identity and derived `repository_id` from root commits. Snapshotting Django Oscar 4.2.1 from a shallow clone and from a full clone gave two different snapshot IDs for the same commit and tree (`snap_c5c6…` vs `snap_a33c…`).
**Decision.**
- Snapshot identity covers schema version, commit SHA, source-tree hash, policy hash, dependency manifest hash, environment digest, build command and test command. It excludes repository URL, repository ID, shallowness and `created_at`.
- `repository_id` is descriptive. It prefers the normalised remote URL (`github.com/owner/repo`, so HTTPS, SSH and scp-style URLs agree), then sorted root commits, then the commit alone.
- The remote URL is read from `git config remote.origin.url`, not `git remote get-url`. The latter applies the operator's `url.*.insteadOf` rewrites; this workspace's environment rewrote SSH to HTTPS. Credentials are stripped before storage.

**Impact.** Snapshot creation is idempotent: re-snapshotting the same inputs returns the existing record (`reused: true`).

## ADR-007 — Integrity checks are layered, and their limits are stated
1. **Artifact hashes** in `snapshot.json`, plus a full rebuild of the manifest from `files.json` and `hash-policy.json`.
2. **Snapshot ID** recomputed from identity fields.
3. **`snapshot.json.sha256` record digest** (`sha256sum -c` compatible). It catches corruption or a partial edit of any field.
4. **`inspect --verify-source <clone>`** re-derives the tree, file index and environment from the object database and compares every deterministic field.

A deliberate editor who rewrites both `snapshot.json` and its digest defeats checks 1–3. Only check 4, or an external ledger, catches that. `tests/integration/test_cli.py` demonstrates exactly this case.

## ADR-008 — Docker image digest
`--image REF` is resolved with `docker image inspect`. Tags are never treated as immutable.
- **Registry digest preferred.** The first sorted `RepoDigests` entry is recorded as `REGISTRY`.
- **Local-only images.** The image ID is recorded as `LOCAL_ID`, which is immutable but not pullable.
- **Pinned references.** A `name@sha256:` reference must match the local image.
- **No daemon.** If the daemon is absent, the snapshot fails with exit code 6; it never records a tag in place of a digest.

## ADR-009 — Dependency reproducibility classes
- **LOCKED:** any `poetry.lock`, `uv.lock`, `Pipfile.lock`, `pdm.lock` or `requirements.lock` at the root.
- **PINNED:** every requirement line in root `requirements*.txt` and `requirements/*.txt` uses `==` or `===`.
- **UNLOCKED:** dependencies are declared without a lock or full pinning.
- **CUSTOM:** only a Dockerfile is found.
- **NOT_DETECTED:** nothing is found.

A lockfile's presence does not prove it is current; M1 must check that the environment actually installs from it.

## ADR-010 — Environment inspection scope
- **Where:** only the repository root and a top-level `requirements/` directory are read.
- **Python version:** recorded as *declared constraints*, with their sources. The `python_version` field holds the highest-priority source: `.python-version`, then `requires-python`, Poetry, `setup.cfg`, `setup.py`, `runtime.txt`. The interpreter actually used is an M1 fact.
- **Framework:** detected from `manage.py` and dependency declarations. Equal evidence for two frameworks is reported as ambiguous rather than guessed.

## ADR-011 — Dirty-tree policy
Staged, unstaged, deleted and untracked (non-ignored) files all reject the snapshot, even when `--commit` pins an older revision. Ignored files are allowed and never hashed (ADR-002). There is no override flag in M0.

## ADR-012 — Path policy
- **Encoding:** paths must be valid UTF-8 and are kept byte-faithful, with no Unicode normalisation.
- **Rejected characters:** tab, newline, carriage return and backslash. Tab, newline and carriage return would make the manifest ambiguous; a backslash behaves differently on Windows.
- **Ordering:** sorted by UTF-8 bytes, independent of locale.

## ADR-013 — Symlinks
Symlinks are resolved like `realpath`, component by component inside the tree. Lexical normalisation is not used, because it hides escapes such as `here -> .` combined with `trick -> here/../x`.
- **Rejected:** absolute targets, targets that leave the repository, cycles or chains longer than 40 hops, and dangling targets.
- **Recorded:** safe links, with their raw and resolved targets.
- **Hashed as:** the link target string, as Git stores it.


---
# M1 decisions

## ADR-014 — Verdict mapping and internal error classes (resolves C2)
`INVALID_RESULT`, `INVALID_CHANGE` and the resource classes are internal `ResultErrorKind` values, never verdicts.

| Internal class | Meaning | Gate status | Verdict |
|---|---|---|---|
| INFRASTRUCTURE | Docker, image or runner unusable | BLOCKED | BLOCKED |
| INTEGRITY | snapshot, repository or protected paths tampered | BLOCKED | BLOCKED |
| INVALID_RESULT | JUnit missing, malformed, empty, ambiguous, or contradicting the exit code | UNVERIFIED | UNVERIFIED |
| INVALID_CHANGE | patch does not apply | FAIL (G6) | FAIL |
| RESOURCE_TIMEOUT / RESOURCE_OOM | candidate exceeded limits | FAIL | FAIL (Master §7: not infrastructure) |

Added gate status `FLAKY` (not in Master's list) so that flakiness can be reported per gate and reach precedence rule 3. A SKIPPED *mandatory* gate is missing evidence and can never give PASS (exhaustively tested). Gates skipped because an earlier gate already failed are marked non-mandatory so that they do not mask the FAIL.
Baseline verdict: PASS only if every baseline test passed. A baseline with failing tests is FAIL (honest), and its failures become KNOWN_FAILUREs for later runs.

## ADR-015 — CLI shape (resolves C3)
`repoforge verify baseline|run|task|replay|show`. Exit codes for `baseline`/`run`: PASS 0, FAIL 1, UNVERIFIED and FLAKY 3, BLOCKED 6; integrity failure of stored evidence 4.

## ADR-016 — Sandbox
One `docker run` per command, with: `--network none`, `--read-only`, `--cap-drop ALL`, `no-new-privileges`, uid 65534, memory (no swap), CPU, PID and `nofile` limits, a 256 MB tmpfs `/tmp`, and exactly three bind mounts: workspace (`/work`, rw, a throwaway copy), protected tests (`/protected`, **ro**) and an output directory (`/out`). No Docker socket, no home directory, no environment passthrough. Containers are named, killed on timeout, inspected for OOM, then removed. Each attempt gets a fresh copy of the tree.
Inspected from inside a container (tests): no network, uid 65534, empty effective capabilities, read-only root, no socket, fork bomb stopped by the PID limit.
Not rootless: the daemon used here runs as root (KL-3).

## ADR-017 — Materialisation and G0
The workspace is `git archive <commit>` extracted with Python's `data` tar filter (ADR-002), never a copy of the working directory. G0 requires: the stored snapshot passes its own checks, the repository at `--repo` re-derives the snapshot (`verify_against_source`), and every extracted file matches the manifest hash, with no unexpected files. Any failure is BLOCKED/INTEGRITY.

## ADR-018 — Change integrity (G6)
The set of changed paths is observed on disk (tree state before and after `git apply`), not parsed from the diff text. A change is BLOCKED if it touches a protected glob (tests, `conftest.py`, pytest/tox/setup.cfg, `.coveragerc`; **adding** a file under those paths also counts) or creates a symlink. Protected tests are supplied as a separate bundle mounted read-only at `/protected`; they are never copied into the candidate's workspace.

## ADR-019 — Test results
* Test identity is `classname::name`; duplicates are flagged and make the gate UNVERIFIED instead of being merged.
* Skipped and xfail are SKIPPED and never count as passed. A baseline-passing test that is skipped or absent after the change is a NEW_FAILURE.
* JUnit is untrusted: DOCTYPE/ENTITY rejected, 20 MB cap, unpredictable file name per attempt, and the pytest exit code must agree with the XML (0 requires no failures; 1 and 2 require failures; anything else invalid).
* Failure classes (ASSERTION, MISSING_API, INVALID_TEST, OTHER) come from the exception text. Task validation accepts only ASSERTION and MISSING_API at task start.
* Each gate runs `--repeats` times (default 2) on fresh copies; any difference in status or per-test outcomes gives FLAKY. Two runs only catch frequent flakiness.

## ADR-020 — Evidence and replay
`evidence/<run_id>/` holds request, patch, a copy of the test bundle, logs, JUnit files, `result.json` and `evidence-manifest.json` with SHA-256 for every file. Runs are staged, published by atomic rename and made read-only; a run id is never rewritten. `verify show` recomputes every hash. Replay refuses tampered evidence (exit 4), and returns NON_COMPARABLE if the patch, bundle or image ID differs from the recorded values; otherwise it re-runs from the stored copies and compares verdict, gate statuses and per-test outcomes only. Baselines are cached by `(snapshot, image id, profile)` and the first one recorded for a key stays the baseline.

## ADR-021 — Local test image
Registries are blocked in the build workspace, so `python:3.12-slim` could not be pulled. M1 was tested with `repoforge-local/py:host`: the workspace's own Python 3.13.18 + pytest 9.1.1, imported with `docker import`. Its digest is a LOCAL_ID (ADR-008). `docker/test-runner.Dockerfile` is the intended image for normal machines and has **not been built or run**.

## Not built in M1 (stated, not stubbed)
G4 invariants and G5 test quality are reported as non-mandatory SKIPPED. No Hypothesis, no mutation testing, no PostgreSQL. The `VerificationEngine` methods are `verify`, `verify_baseline`, `verify_change`, `verify_task` and `replay`; Master's `verify_task(request)` is implemented as the task-level validation described in §8.


---
# Step 1 decisions (Harbor packaging)

## ADR-022: Harbor verifier layout for repository tasks
- **Context.** Every package must pass baseline, oracle and nop in Harbor 0.25.x. The scaffold defaults to `environment_mode = "separate"`, and Harbor 0.25.0 builds the separate verifier from `tests/Dockerfile` when that file exists. The schema text says otherwise; Step 1 results, surprise 1.
- **Decision.**
  1. **Keep separate mode.** Declare `artifacts = ["/app"]`. Harbor re-materialises the artifact at `/app` in the verifier.
  2. **The verifier image has no `/app`.** The target package is installed in editable mode pointing at `/app/src`, so the code under test can only come from the artifact. A precheck asserts this.
  3. **Collect the regression suite from a pristine copy** of the repository's tests and test configuration, baked into the verifier image (`/opt/click-tests`). Never collect it from the agent's tree. This is ADR-018's protected tests, achieved by layout instead of a path check.
  4. **Run both pytest invocations as an unprivileged uid**, kill that uid's processes after each run, and score as root with the system interpreter in isolated mode. This stops direct reward writes but not report forgery (KL-1).
  5. **Reward 1** requires exactly the expected feature test ids, all passed, and every baseline-passing test passed again. Failed, errored, skipped and missing tests all count as lost. Since task v1.1.0, a pytest exit code that contradicts its own JUnit report also gives 0 (ADR-019's rule, applied inside the package). It stops report-only forgery, not exit-code forgery (KL-1).
- **Consequence.** Regression is measured against an id list stored in the package, which the Step 2 generator must produce from a recorded baseline run. The design carries over to other repositories by changing the build, the test command and the JUnit id shape (per-repo adapter).


---
# Step 2 decisions

## ADR-023: Windows hosts are supported (portability fixes found by running M0/M1 on Windows)
- **Context.** M0 and M1 had only run on Linux. Their first run on Windows 11 (Git for Windows, Docker Desktop) failed 9 offline tests. Building `docker/test-runner.Dockerfile`, which had never been built before, let M1's 26 Docker tests run, and 3 of them failed. Evidence: `docs/evidence/step2/01-*`, `02-*`, `03-*`.
- **Decisions.**
  1. **Symlink check (amends ADR-018).** `apply_patch` still observes changes on disk, and additionally asks git's own parser (`git apply --summary`) which paths the patch turns into symlinks. A path counts as a symlink if **either** source says so. Reason: Git for Windows defaults to `core.symlinks=false` and writes a link as a plain file, so the disk check alone missed it. This was a real G6 gap.
  2. **Patches are bytes-faithful.** The engine reads, hashes, stores and applies the patch as exact bytes. Before, `read_text()` turned CRLF into LF on every OS, so the hash described altered text, and `write_text()` wrote CRLF on Windows, so replay saw a stored patch that failed its own hash (`NON_COMPARABLE`).
  3. **Explicit UTF-8.** Every text read and write in the engine and evidence store passes `encoding="utf-8"`. Windows defaults to a legacy codepage (cp1252).
  4. **Publishing (`core/fs.publish_dir`).** Evidence runs and snapshots are still published by an atomic rename that never overwrites. On Windows, a rename that fails with `PermissionError` while another process (antivirus, indexer) briefly holds a file handle is retried for about 5 s. "Target exists" is never retried.
  5. **Test fixtures build impossible-on-disk commits from git objects** (`RepoBuilder.commit_objects`: a temporary index, then `commit-tree`), and set the exec bit with `git update-index --chmod=+x`. Snapshots hash git objects (ADR-002), so the real code path is still tested. The fake `docker` is a Python stand-in, launched by `docker.bat` on Windows.
- **Not changed.** On Windows, read-only permissions on published evidence protect even less than on Linux, because NTFS ignores the directory read-only bit. Evidence stays tamper-evident (hash manifest), not tamper-proof (KL-6).

## ADR-024: Step 2 factory: contracts, adapters, validation verdicts
- **Context.** Step 1 proved one Harbor task by hand. Step 2 has to turn structured input into validated packages through RepoForge commands, repeatably and without knowing the repository in the core. Evidence: `docs/evidence/step2/STEP2_RESULTS.md`.
- **Decisions.**
  1. **Feature contract** (`repoforge-contract/1`, TOML, `docs/contract-format.md`).
     - **Contents.** A directory holds `contract.toml`, the instruction, a reference diff, feature tests, at least 2 wrong patches with their expected-failing tests, and, for bugfix tasks, a reproduction script.
     - **Hash.** `contract_sha256` covers every file, and `task validate` refuses a package whose contract changed after the build.
     - **Why TOML.** It is read by the standard library and is Harbor's own format.
  2. **Adapter, not core, knows the repository.**
     - **What it owns.** `PythonUvPytestAdapter` holds the base image (by digest), system packages, install command, pristine test paths, pytest invocation and test-id shapes. `adapters/click.py` is one instance.
     - **Enforced.** A unit test fails if any core module names a specific repository.
  3. **Calibration uses the package's own verifier.**
     - `task build` runs the generated `tests/test.sh` in the generated verifier image, against the pristine checkout and against the reference patch.
     - Test ids come from the package's own `score.py`, so build and verifier cannot disagree.
     - The build fails loudly in these cases: baseline failures, a reference that does not pass every feature test or loses a baseline test, or **no feature test that fails at the pin**.
  4. **Guard tests (deviation from STEP2_PROMPT §4.1).**
     - **What they are.** Feature tests that already pass at the pin are recorded in the build record as guards.
     - **Why they exist.** Change and bugfix tasks need them to pin the behaviour that must not change, and they are what catch over-broad patches: envvar-error-hint's W1 and W3 are caught only by guards.
     - **Nop rule.** The nop run must fail every non-guard feature test and pass every guard. The prompt's literal "all feature tests failing" cannot hold for such tasks.
     - **Reward.** Unchanged: every feature test must pass.
     - **Behaviour tests.** Every non-guard feature test is a behaviour test. `validation.json` and the factory report give passed/total for each group per run (`nop 0 (behaviour 0/6 pass, guards 7/7 pass)`), and the oracle and nop checks enforce each group separately, not only the reward.
     - **`task.guard_note`.** Every contract with guards must say in one sentence what they protect; the build fails otherwise.
  5. **Bugfix tasks must prove the bug.**
     - `reproduction = "repro.py"` is required when `type = "bugfix"`.
     - The builder runs it in the agent image with networking off. At the pin it must exit 1 with `REPRODUCED:`; with the reference it must exit 0 with `FIXED:`.
     - Both outputs are stored in `repoforge-build.json`.
  6. **Contamination is declared.**
     - `[task.public_prior_attempt]` takes `kind` (`none` / `rejected_ai_pr` / `closed_pr`), the issue URL and PR URLs, and is copied into `task.toml` `[metadata]`.
     - A wrong patch adapted from a public rejected PR sets `derived_from`, which must be one of those URLs, and is labelled `derived from public rejected PR <url>` in the build record and the validation summary.
     - Only the PR's source change is ported to the pin; its tests are dropped.
  7. **Verdicts.**
     - `task validate` runs oracle, nop, every wrong patch (from a temporary renamed copy) and an oracle repeat, all through `harbor run`.
     - `ACCEPTED` only if every check holds; `REJECTED` lists the reasons.
     - An infrastructure failure is retried once, then the verdict is `UNVERIFIED`, never a pass or a fail.
     - pytest's `Failed: DID NOT RAISE/WARN` counts as an assertion failure.
  8. **Evidence store.** M1's append-only store (ADR-020) is not reused for Harbor jobs. Harbor writes its own job directories; RepoForge archives each one without the `/app` copy as `tar.gz`, beside `validation.json` and `summary.md`, one directory per validation id. The build record lists the sha256 of every package file.
  9. **Variation is measured.** `repoforge variation report` derives the following from the contracts and the pinned clone:
     - the touched files and functions (Python AST; blank lines ignored);
     - the test API (excluding the harness every task uses);
     - pairwise Jaccard overlap.

     Declared tags are reported separately from the measurements. Definitions are in `docs/variation.md`.
  10. **Output location.** Generated packages go to `tasks/factory/<adapter>-<id>/`. Step 1's hand-made `tasks/click-conflicts-with/` stays untouched as Step 1's evidence; the builder refuses to replace any directory without a RepoForge build record.

## ADR-025 (PROPOSED, not built): judge feature tests outside the candidate's process (KL-1 Tc2)
- **Status.** Proposal for STEP3 §6, awaiting approval. Nothing below is implemented yet.
- **Problem.** Every claim made by a process that runs candidate code can be forged by that code. Tc2 (forged JUnit plus `os._exit(0)`) still scores reward 1 on all 5 Step 2 packages (`docs/evidence/overnight/01-kl1-tamper-matrix.md`).
- **Idea.** Stop trusting the test process's *verdict* and trust only its *observations*. The judge compares them with expected values the candidate cannot read, so forging a pass means producing the correct observations, which is the same as solving the task.
- **Design.**
  1. **Observations in the tests.** Generated feature tests gain an `observe(key, value)` fixture. A test records what it saw (return values, exit codes, output, exception type and message) and keeps its asserts.
     - `value` is canonicalised by a small encoder: primitives, `repr` of standard-library values, and exception → `{"raised": type, "message": str}`.
     - Values whose `repr` is not stable (for example memory addresses) are rejected at build time.
  2. **Build time (trusted code, our reference).** `task build` runs the tests against the reference twice:
     - the asserts must pass, as today;
     - the two observation streams must be byte-identical, or the build fails as non-deterministic.
     - The stream becomes `expected-observations.json`. It lives in the verifier image at `/opt/judge/` as root `0700` (file `0600`), never under `/tests` and never readable by uid 10001.
  3. **Verify time.**
     - **Driver.** pytest runs as uid 10001 and imports `/app`. The `observe` fixture appends JSON lines to `$WORK/observations.jsonl`. Its JUnit report and exit code are no longer used for feature tests.
     - **Judge.** `judge.py` runs as root, with the system interpreter (`-I`), after every uid-10001 process has been killed. It never imports `/app`.
       - A feature test passes only if its observation set equals the expected set exactly: same keys, same values, no extras, no duplicates.
       - A missing or extra record fails the test.
     - **Reward.** `score.py` takes the feature outcomes from the judge instead of JUnit, and the reward rule is unchanged.
  4. **Regression suite.** It stays in-process: we cannot turn the repository's own 2434 tests into observations. It keeps the exit-code cross-check and gains a **canary**, a test that must fail with a per-run nonce. A report claiming the canary passed, or missing its nonce, means tampering, and the run scores 0.
     - The canary only raises the forger's cost; it is not a guarantee.
     - **Residual exposure, stated honestly:** a candidate that *really* solves the feature can still hide breakage elsewhere by forging the regression report. It can no longer fake the feature itself.
  5. **Contract and generator.**
     - The test writer's contract adds: "record every value you assert with `observe`". A static check verifies that every test calls `observe` at least once.
     - The validator's nop and wrong-patch checks read the judge's outcomes, so the failure class is derived from the observed exception (for example AttributeError → MISSING_API).
     - The 5 hand-written Step 2 contracts stay assert-only, as the step requires. The template supports both modes, so they keep today's exposure and are labelled as such.
- **Test of the fix.** Rebuild one generated package in observation mode and re-run the Step 1 tamper patches Ta, Tb and Tc2 through Harbor. Expected: reward 0 for all three.
  - Tc2's forged JUnit is ignored.
  - Its `os._exit(0)` happens before any observation is written, so the observations are missing.
  - A Tc2 variant that writes guessed observations must match the expected values it cannot read.
- **Estimate.** About 1 to 1.5 working days, roughly 10 h:

  | Piece | Hours |
  |---|---|
  | `observe` fixture and canonical encoder, as a conftest shipped in the package | 1.5 |
  | `judge.py`, plus `score.py` and `test.sh` changes, root-only expected file in the verifier image | 2 |
  | Builder: record observations twice, determinism check, write the expected file | 1.5 |
  | Validator: outcomes from the judge, with failure classes | 1 |
  | Test-writer prompt and static check, then regenerate one package | 1 |
  | Tamper re-run (3 Harbor runs, plus a guessed-observation variant), unit tests, KNOWN_LIMITATIONS update | 2 |
  | Contingency | 1 |
- **Risks.**
  - Model-written tests may observe non-deterministic values; the build-time double run catches this.
  - The `observe` contract adds one more thing the local model can get wrong.
  - Expected values come from the reference's behaviour rather than from the test writer's asserts. Today's asserts still have to pass against the reference at build time, so the two agree on every asserted value.

## ADR-026: Local-model drafting improvements (whole-block edits, best-of-N, context guard, prompt examples)

- **Context.** Step 3 runs 1 and 2 (chain `ollama,gemini`, gemma4:26b, seeds 1 and 2) accepted 0 of 20 attempts.
  - The per-role table (`repoforge factory roles`) shows where they failed. Spec drafts passed their checks 100% of the time, test modules 70%, references 40%, and adversary drafts 0 of 4.
  - The common implementer failure was a `replace_text` snippet that did not occur in the file. The next most common were compile errors and references failing their own tests.
- **Decision.**
  1. **Context window.**
     - Ollama `num_ctx` is now 65536 by default. gemma4:26b stays 100% in VRAM at that size on the Step 3 server (`/api/ps`, 2026-11-25).
     - Every call records prompt tokens, output tokens, the estimate and the fraction of `num_ctx` used.
     - A call whose estimated prompt plus output budget exceeds `num_ctx`, or whose window fills, raises `ContextOverflowError` (record status `context_overflow`). It fails loudly instead of letting the server truncate. It is not an infrastructure failure, so there is no fallback.
  2. **Whole blocks, patch in code.**
     - Models are no longer offered `replace_text`. They return complete functions, methods, classes or statements: `replace_symbol` (now also for `Class.attr`), `insert_after_symbol` or `create_file`.
     - Edits apply to an in-memory `Tree` over the pinned checkout. The patch is written with `difflib`, in a `git apply`-compatible form, and every consumer still applies it with `git apply`.
  3. **Best-of-N.**
     - When the chain's first backend is local, each role's first draft is drafted up to N times (`REPOFORGE_LOCAL_BEST_OF`, default 3). Candidate 1 is greedy. The others sample at `REPOFORGE_LOCAL_SAMPLE_TEMPERATURE` (0.7) with seed + k.
     - Each candidate goes through the local checks the pipeline already has (table in `generation/pipeline.py`). The best-ranked candidate is kept, and drafting stops at the first candidate with no problem left.
     - Then the usual single repair round gets the kept candidate's exact error.
     - Docker runs are cached by (patch, tests) hash, so re-checking a kept candidate costs nothing.
     - Paid backends always draft one candidate.
  4. **Prompt examples.**
     - The spec writer sees 2-3 worked examples of accepted contracts, with other areas preferred and their names forbidden.
     - The test writer sees 1-2 short existing tests of the area at the pin. Fixture-free tests are preferred, and tests that touch private names are skipped. The adapter's `area_tests` names the files.
     - The adversary sees the exact post-reference source of every symbol the reference changed.
     - The implementer's source gains an outline of every symbol for large files. A bare-path touch point on a file over 50,000 characters is now a spec problem, because its source would otherwise be truncated.
  5. **Measurement.**
     - `repoforge factory roles LABEL=drafts/<run>,... ...` prints, per role, the local-check pass rate, the pass rate without repair, the candidate pass rate, calls, and the ACCEPTED rate. The same stage-based rule applies to old and new records, so runs before and after this change compare.
     - `factory generate --plan-from drafts/<run>/plan.json` replays an earlier run's exact briefs.
- **Consequences.**
  - Prompts changed, so drafts recorded before this ADR cannot be replayed with the new code; replay stays exact for runs recorded after it.
  - Replays read `best_of` from the run's `settings.json`.
  - Up to 3x more local calls per first draft. Local Docker checks take about 4 s each, while Harbor validation (about 35 min per package) still dominates.
  - The role allowlists gain `worked_examples` (spec), `style_examples` (tests) and `source` (adversary). The implementer still never sees tests.

## ADR-027: Paid backends off by default, worst-case charging, a cross-run ledger, and a claude-cli backend

- **Context.** The owner's Google bill for Step 3 runs 3 and 3a was more than ₹450 (about $5.30). RepoForge's records showed $2.09 (`docs/evidence/step3/cost-reconciliation.md`). Three faults caused the gap:
  - 13 Gemini calls that timed out or dropped were charged $0;
  - the per-run budget started at $0 every run, so the $10 total cap never spanned runs;
  - the configured price may be lower than the rate actually billed.
- **Decision.**
  1. `REPOFORGE_ALLOW_PAID_BACKENDS` defaults to false. `make_backend` refuses gemini and anthropic unless it is true, and `config check` does not contact them. The default chain is `ollama`.
  2. **Worst case before the call, and after a failure.**
     - Before every paid call and every retry, the estimated input plus the full output budget (thinking allowance included) is checked against both caps.
     - Reported usage is charged with thinking counted as output.
     - A failed or timed-out call without usage is charged its worst case.
  3. Every paid charge is appended to `drafts/paid-ledger.jsonl`, and the total cap counts the whole ledger. It was seeded from all 58 Gemini call records, plus an adjustment line up to the owner's bill.
  4. **The `claude-cli` backend.**
     - It runs headless Claude Code: `claude -p --output-format json --model <m> --json-schema <role schema> --system-prompt <role system> --safe-mode --tools "" --no-session-persistence`, with the prompt on stdin, in an empty temporary directory.
     - This isolation keeps the role allowlists true: the run sees no repository, no CLAUDE.md and no tools.
     - It uses the owner's subscription, so `total_cost_usd` is recorded as `notional_cost_usd` and never counted as spend.
     - The flags were checked against the installed Claude Code 2.1.322 (`claude --help`).
  5. **Per-role chains** (`REPOFORGE_DRAFTER_<ROLE>`): spec and implement run on claude-cli; tests and adversary run on ollama (best-of-3), with claude-cli as fallback. Best-of-N applies only to roles whose chain starts local.
  6. **Static checks.**
     - Test modules may only reference package names that exist at the pin or that the contract adds. A miss gets a hint where the name really lives, such as `click.shell_completion.shell_complete`.
     - The spec's existing owners (`pkg.f` in `pkg.f(param=)`) must exist at their stated path.
     - The owner check finds the same `click.shell_complete` mistake in about 10 earlier spec drafts, and flags nothing that is correct.
- **Consequences.**
  - Gemini needs an explicit approval and a flag again.
  - claude-cli has no seed or temperature control, so its drafts are not reproducible by re-running; replay from the recorded calls still is.
  - Subscription usage limits replace a money budget for these roles.

## ADR-028: A separate local-model-only flow, where code owns the instruction, the tests and every decision

- **Context.**
  - Runs 1 and 2 (Ollama, `direct` flow) produced 0 ACCEPTED tasks out of 20 attempts. The role table showed why:
    - the spec stage passed 100% of local checks;
    - the test writer passed 70%;
    - the implementer passed 40%;
    - the adversary passed 0 of 4.
  - A 26B local model cannot reliably write a whole test module, a whole contract or a whole implementation in one answer.
  - The owner ruled out paid calls for Step 3b.
- **Decision.**
  1. **A second flow, `repoforge factory generate --flow local`, beside `direct`.** It shares study, planner, contract schema, build, validate and evidence. Its own code is in `src/repoforge/drafting/local_flow/`, and its prompts are in `src/repoforge/prompts/local/`.
  2. **Local only.** `require_local()` refuses any chain or per-role chain that names a backend other than `ollama` or `replay`. It runs before any run directory or backend exists, and a unit test plus an end-to-end CLI test enforce it.
  3. **Code owns everything mechanical; the model fills small, typed gaps.** Each gap is a JSON-schema answer, checked by code, and retried with the exact error: temperature 0, then 0.4 (best-of samples at 0.7). The gaps are:
     - an idea (best of 8, with a deterministic score);
     - API signatures;
     - given/when/then rules with concrete literals;
     - per-rule typed cases (`call`: setup + expression + literal or exception; `cli`: command + args + exit code + output fragments);
     - reference edits;
     - setup fixes;
     - arbitration verdicts;
     - wrong patches.
  4. **Code renders the instruction and the test module.**
     - The instruction comes from a template and includes only the public cases: the first normal case of each rule.
     - The test module is rendered from all cases. Each test is tagged `@rule(rule_id, kind, case_id)`, and assertion messages show expected and actual values.
     - So hidden cases cannot leak into the instruction, and the tests are well-formed by construction.
  5. **The oracle table is checked against reality, within limits.**
     - D: the reference must pass the public cases in Docker. It gets up to 5 repair rounds, stops early when the failures repeat unchanged, and then arbitrates those public cases once.
     - E: behaviour cases must fail at the pin, and every case must pass with the reference. A behaviour case that already passes at the pin is reclassified as a guard (when its rule says behaviour is unchanged) or dropped. Broken setups get one repair.
     - E3 arbitration verdicts:
       - (a) the reference is wrong: re-draft it with the input and rule only;
       - (b) the case contradicts its rule: correct it, but only with a value stated in the rule's own literals;
       - (c) ambiguous: drop the case.
     - At most 20% of cases may be dropped, and every (rule, kind) must stay covered.
  6. **Wrong patches are written per rule and verified.**
     - F1 writes one targeted wrong patch per rule. A wrong patch that survives the tests causes at most 2 gap-fill cases.
     - F2 adds mechanical mutants of the reference's added lines.
     - Every kept wrong patch is re-checked against the final tests.
  7. **The contract is unchanged except for an optional extension.**
     - `[extensions.local_flow] format = "repoforge-local-flow/1", data = "local_flow.json"` records:
       - idea, API, rules and cases;
       - arbitrations, gap fills, drops and setup fixes;
       - wrong patches;
       - provenance.
     - The loader hashes the data file like any other contract file. Contracts without the table load exactly as before.
  8. **Thinking only where it pays.** B (idea) and C2 (rules) think. A think try that uses its whole output budget without answering is retried without thinking. This happened: a repetition loop at temperature 0.
  9. **Infrastructure failures are not tries.** A timeout or tunnel error is re-sent after 30 s and then 90 s, logged as `infra_retry`, and counted separately in the per-step table.
- **Deviations and limits.**
  - Tests are tagged with a plain `rule(...)` decorator defined in the module, not `pytest.mark.rule`. Click's pytest configuration turns unregistered-mark warnings into errors, and the flow may not edit the target's pytest configuration.
  - Bugfix cells are not supported (no reproduction step): the local run plans no bugfix cells, and the flow rejects one at A.
  - Case types are limited to `call` and `cli`. Behaviour that needs a terminal, an editor or a browser is out of scope: the adapter's `interactive_names` are never anchors.
- **Consequences.**
  - The flow makes many small calls instead of a few large ones. Wall time is dominated by Docker runs and, on a shared Ollama server, by model reloads, which the per-step table reports separately as load seconds.
  - Everything the model wrote is recorded, and every decision code made (drops, corrections, reclassifications) is recorded in `local_flow.json` and `steps.jsonl`.
  - **Measured (Step 3b counted run, seed 5).** 1 of 15 attempts ACCEPTED (target 4): 709 calls, 181 min, no paid calls. Ideas stopped most often at C3 (17 of 45) and D (12). See `docs/evidence/step3b/STEP3B_RESULTS.md`.

## ADR-029: Step 3c local-flow tuning: structured cases, single-case repair, a smaller D job, bounded calls

- **Context.**
  - Step 3b's counted run (seed 5) ACCEPTED 1 of 15 attempts.
  - C3 stopped 17 of 45 ideas, mostly on mechanical faults: non-literal expected values, call cases without an expression, `TypeError` cases the pin also raises, duplicate inputs, CLI cases without a command, mocking the code under test.
  - D stopped 12 ideas, with a 42% first-try pass rate.
- **Decision.** Four switchable changes (`factory generate --flow local --tuning none|cases|all`; `none` is exactly Step 3b):
  1. **Structured cases (C3a and C3b).** The model writes one call or CLI pattern per rule with named `{slots}` (C3a). Per case it then fills JSON slot values and exactly one expected result: returns, returns_bytes, raises, or cli (C3b). Code renders the Python.
     - Rendered cases are ordinary `CaseItem`s, so D, E, F and arbitration are unchanged.
     - Code derives boundary inputs: n-1 and n+1 for integers the rule states, and the empty list and one item for lists. The model gives their results (C3b-fill).
     - Fixes found live: a quoted Python string inside a JSON value is unwrapped, and a returned tuple is compared as a list, because JSON has no tuples.
  2. **Repair singly.**
     - Code drops duplicate inputs itself.
     - Every case runs at the pin right after C3b. A behaviour case that already passes there, or a guard that fails there, goes back to C3b alone (C3b-one), at most twice.
     - When E3 would have to fail the idea over a drop, it asks once for a replacement for that (rule, kind). The 20% and coverage limits are unchanged.
  3. **A smaller D job.**
     - For one function, code writes the skeleton: the def line from C1's signature, existing decorators, and a docstring with the rules and public examples. The model returns only the body (D-body), plus optional helper edits.
     - Best-of-6, then up to 5 repairs from the candidate passing the most public cases. That candidate sees its own previous code.
     - Feedback shows whitespace (`·`, `→`, `↵`) and the first differing position.
     - New classes and `@overload` stubs fall back to whole-block edits.
     - `qwen2.5-coder:32b` was tested against `gemma4:26b` on two replayed D inputs and was not better, so D stays on gemma4.
  4. **Bounded calls.**
     - `keep_alive` 30m on every request; our models are unloaded at the end.
     - The thinking steps' first try runs at temperature 0.2.
     - A thinking cap of 10,500 tokens leaves about 1,500 of the 12,000-token budget for the answer; a capped try is retried without thinking. A 6,000-token cap cut off answers that would have succeeded.
- **Consequences** (measured: `docs/evidence/step3c/STEP3C_RESULTS.md`).
  - **Same acceptance, higher cost.** On the same 11 cells (seed 5, the counted run's plan), `--tuning all` accepted 1, the same task as Step 3b (`click-format-help-list`). It used 529 calls and 163 min; Step 3b used 475 calls and 126 min. The run stopped at its time box after 11 of 15 attempts, and no ablation was run.
  - **The case changes removed the faults they targeted.** Five of Step 3b's six C3 fault types fell to 0, from 72 failed checks. `TypeError` the pin also raises fell from 21 to 12. E3 stops fell from 8 to 2, through 7 replacements. C3 now stops ideas on kind coverage (9) and slot discipline (4), so C3 stops went from 13 to 15.
  - **D remains the bottleneck.** It stopped 7 of the 10 ideas that cleared C3. 24 of 78 samples passed every public case, and 0 of 33 repairs from the best did.
  - **Model loading** rose from 50 s to 1262 s, because other clients shared both GPUs. `keep_alive` cannot stop eviction by other clients.
  - **Switchable.** `--tuning none` remains the default and is Step 3b's flow unchanged. The direct flow and the cloud backends are untouched.
  - **Next.** Move kind coverage into a C3b-one fill. Let code drop unused slots. Move D's repair budget to sampling, and send a case that every sample fails the same way to arbitration. Re-measure on a quiet GPU, with the `cases` ablation.

## ADR-030: Both flows run as steps through one stepper; every model call passes a gate (branch `integrate/debugger`)

- **Context.** The owner needs to step through either pipeline from its first step, one step at a time, to see where it works and where it breaks. The two flows were monolithic: `LocalFlow._attempt`/`_realise` and `scripts/research/pipeline.py`'s `_main`. They could only be observed after the fact, through the trace tool.
- **Decision.**
  1. **Stepper** (`src/repoforge/stepper/`). A step wraps existing code and declares:
     - its canonical step;
     - the state keys it reads and writes;
     - whether it may call a model;
     - its loops, and what pass and fail mean.

     A flow is the ordered steps, plus loop definitions and failure routing. The engine runs a flow in **batch** (no checkpoints, exceptions propagate as before) or in a **session**:
     - each step's state is checkpointed by content hash;
     - undeclared keys are refused;
     - any step can be re-run from the checkpoint before it, edited, or forked.
  2. **One code path.** `LocalFlow.attempt` (so `factory generate --flow local`) and `pipeline.py` run their steps through the engine in batch mode. The step bodies are the former function bodies, cut at their stage boundaries in the same order (`LocalFlow.s_*`, `pipeline.s_*`). CLI interfaces are unchanged.
  3. **Model gate** (`stepper/gate.py`). `Drafter.call` calls `gate.complete(backend, ...)`, which with no gate installed is `backend.complete(...)`, so batch runs and their records are unchanged. A session installs a gate for its worker thread. It pauses each call for the owner, who can:
     - send it live;
     - edit, then send;
     - use the recorded response for the same prompt;
     - paste a response.

     The gate also has an auto-send mode, and a test mode that replays a recorded attempt's calls in order and stops where a prompt differs.
  4. **Debug tab** in `repoforge ui`. It is served on 127.0.0.1 only. POSTs need a per-launch token embedded in the page, the page's own Origin, and its Host.
- **Evidence:** `docs/debugger/DEBUGGER_RESULTS.md`:
  - byte-for-byte rebuilds of the 11 accepted research tasks, old code against new;
  - a recorded Step 3c attempt replayed through a session in test mode.
- **Consequences.**
  - Local-flow state that lived on `LocalFlow` (`_patterns`, `_replaced`, `_ctx`, `_baseline_pass`) is mirrored into the step state after each step and rebuilt on restore. The per-patch local-run cache is not checkpointed, so a restored session may re-run a local check (same result, more time).
  - Sub-step hooks (`gate.substep`) report model tries, local runs and settle rounds to a session; outside a session they do nothing.
  - `LocalFlow` gained an optional `examples_root`, so a session can replay a recorded run with that run's worked-example sources (read-only); batch runs do not pass it.

## ADR-R1 (research track, branch `research/phase0` only): feature IR, spec interpreter decides expected outcomes, per-repo bindings

Numbered `R1` so it cannot collide with ADRs added on the hackathon branches.

- **Context.** Step 3 drafts contracts with LLMs and accepts them only on verifier evidence. Phase 0 asked whether a **deterministic-first** path can do the same: a feature written once as a typed spec, with everything else derived by code and no model call.
- **Decision.**
  1. **IR (`src/repoforge/ir/`).**
     - A feature is a pydantic model (`repoforge-ir/1`) with three parts: the public API it adds, a fixture command, and a DAG of exactly ten operations.
     - The operations are read_source, resolve_precedence, parse, validate, conflict, require_together, accumulate, transform, format_error and record_state.
     - Each operation has typed parameters. Edges are typed (RAW / SOURCED / VALUE / CHECK / STATE / ERROR), and error edges lead to `format_error`.
     - Graph validation rejects cycles, untyped or cross-parameter edges, unknown references, unavailable template fields and out-of-range parameters.
     - Rules the catalogue cannot state go into `unexpressed`; they are never dropped silently.
  2. **Spec interpreter decides expected outcomes (`ir/interpreter.py`).**
     - It is pure Python and imports no CLI library.
     - It returns values plus sources, or the exact error (class, message, exit code).
     - Its laws are property-tested with Hypothesis: conflict symmetry and order independence, total and deterministic precedence, the accumulate bound, grammar round-trips, determinism.
     - Generated tests take their expected outcomes only from it.
  3. **Per-repo bindings (`src/repoforge/adapters/click_bindings/`).**
     - One code template per operation or API kind, with named holes.
     - Edits are made with libcst at AST anchors.
     - Holes are filled by enumerative search: insertion points, variables in scope, existing helpers. The first candidate that compiles and passes the IR's public cases wins. A hole with no candidate is `unresolved`; Phase 0 has no model fallback.
     - The patch is `git diff` from a pristine checkout.
     - Repository knowledge stays in `adapters/`, so `ir/` and `synth/` never name a repository (the existing `test_core_never_mentions_a_specific_repository` enforces this).
  4. **Wrong solutions are spec mutants.** One IR node is changed and compiled through the same bindings. A mutant is kept only if the generated tests catch it.
  5. **Contracts keep the existing schema.** The only schema change is an optional `extensions` table (D6), which carries `[extensions.repoforge_ir]`. `task build` and `task validate` are unchanged.
- **Evidence:** `docs/research/phase0/PHASE0_RESULTS.md`.
  - golden calibration: 172/172 after one spec fix;
  - golden synthesis: 27/27 and 27/29 of Step 2's hand-written tests;
  - 3 new tasks ACCEPTED by Harbor with a determinism ratio of 100%;
  - RQ1 coverage of real click commits: gate failed.
- **Consequences.**
  - The spec interpreter only covers what the catalogue can state. Declaration-time checks, help output, eager options and parse modes stay outside it.
  - Binding conventions (TypeError for bad names, resilient-parsing skip) are design choices, not IR-derived, and are documented as such.
  - Binding reuse makes generated tasks share anchors (D11).
- **Phase 1 addendum (branch `research/phase1` only).** Evidence: `docs/research/phase1/PHASE1_RESULTS.md`.
  - **Catalogue.** The 10 operations stay, and four are added, each logged against the dev commits it unblocks (`docs/research/phase1/catalogue-changes.md`):
    - `activate`: flag activation, with version-dependent rules;
    - `merge`: shared destinations;
    - `declare_check`: the declaration phase;
    - `help_fragment`: help records, with spec interpreter `ir/help.py`.

    Value-domain changes:
    - a three-state default (UNSET / None / value);
    - a field-rendering table (`ir/render.py`);
    - conditional error fields.
  - **The interpreter is checked against history.** `synth/replay.py` replays a real commit: the spec must be faithful at the commit C and the parent P. The compiled patch must then pass the upstream fail-to-pass tests with no regression. The spec interpreter stays authoritative for generated tests, but it is itself tested by replay.
  - **Platform lint and an equivalence filter** gate compilation. Since Phase 1, the filter also compares declarations and help records.
  - **Consequences.**
    - dev coverage is 14/26 encodable, but held-out coverage is only 1/14: the catalogue grown on dev did not transfer;
    - regression holds (172/172, 0 no-binding mutants);
    - four new tasks are ACCEPTED.

    Phase 2 should treat the target version as a spec input and add multi-site bindings before adding more operations.
- **Phase 2 addendum (branch `research/phase2` only).** Evidence: `docs/research/phase2/PHASE2_RESULTS.md`.
  - **The target version is a spec input.** `Feature.target {repo, version}` selects an era from a per-adapter table (`ir/eras.py`, `adapters/click_bindings/eras.py`; 9 eras, calibrated black-box against release tags). A spec states its delta against its era's baseline.
  - **Bindings may edit up to 3 anchors.** Fillings are searched jointly, at most 200 per binding, and the choice is recorded. Anchors are ordered alternatives derived from history.
  - **The renderer and the equivalence filter share one deriver registry** (`synth.cases.OBSERVERS`).
  - **The replay harness is layout-aware** for commits before click's `src/` move (P2-D12).
  - **New core ops**, each under the stopping rule: `help_option` (the implicit help option) and `prompt`.
  - **Long-tail extensions.** One core `extension` op plus a registry (`ir/extensions/`, with click bindings in `adapters/click_bindings/extensions/`). Each package brings its schema, semantics hooks, deriver, mutation operators, Hypothesis laws and a PROPOSAL. Two are provisional: `count_value` and `callable_default`.
  - **Blind protocol.** Three blind batches were measured after a freeze, with first-attempt and repaired verdicts committed before any diff was opened.
  - **Consequences.**
    - Held-out coverage stayed at 0/6 in B1, B2 and B3, while dev coverage rose. Every in-family blind spec was faithful at the first attempt, so the IR's semantics generalise and its bindings do not.
    - Extensions were confirmed 0/2 on B3. The long tail recurs, but in capabilities the extensions did not pick (`nargs`: 5 blind commits).
    - Both Stage 7 tasks were ACCEPTED.
    - Phase 3 should invest in bindings, synthesised per commit rather than templated, and in `nargs`.
- **Phase 3 addendum (branch `research/phase3` only).** Evidence: `docs/research/phase3/PHASE3_RESULTS.md`.
  - **A model rung writes code, and only code.** `synth/llm_patch.py` is repo-agnostic, with click hooks in `adapters/click_bindings/llm_hooks.py`. Its parts:
    - anchor-based context capped at 22,000 tokens;
    - strict SEARCH/REPLACE edits;
    - a counterexample loop of at most 4 rounds that returns only the first failing case;
    - a mechanical leak check of every prompt against what only the commit could tell.

    It sits after bindings and search in the ladder (`synth/compile.py`) and calls the hackathon's drafting client locally (`synth/model.py`: budget, call log, one-request lock). Spec, spec interpreter, tests, instruction and mutant semantics stay deterministic. Every model patch is accepted only by running code.
  - **Provenance.** `llm` artefacts record the model, seed, prompt hashes, rounds and tokens, and contracts carry `reference_provenance` and `wrong_patches_provenance`. Model output is not reproducible on long prompts at temperature 0 with a fixed seed (P3-D16), so the committed patch is the artefact, not its re-generation.
  - **Model-written wrong solutions** (`synth/llm_mutant.py`) are accepted iff they pass the mutated spec's tests and fail an original test.
  - **IR families** with no hand bindings: `nargs` / variadic arguments (era rules, era 8.0.1, `Feature.rules` deltas) and option-string checks (`decls_rule`).
  - **Consequences.**
    - Calibration was 10/27, benchmark 2/5 excluding possibly-recalled, and factory 3/6 ACCEPTED, with two tasks whose reference and wrong patches are model-written. Every target was missed.
    - Regression is unchanged: 172/172 and identical dev verdicts.
    - Phase 4 should fix the answer channel (format failures, output-cap loops) and give the model the spec delta per site before scaling the rung.

## ADR-031: Every run is a captured session (complete capture) (branch `integrate/debugger`)

- **Context.** The step debugger (ADR-030) could open only the two flows it was built around, and only from their start. Steps of other pipelines and runs, and the sub-steps inside a step (search tries, mutants, Harbor runs, commands), were seen only through their own logs, when those existed. The owner must be able to open any step of any run and re-run it alone.
- **Decision.**
  1. **Every entry point is a session** (`repoforge.stepper.entry`). It is wired in through:
     - `repoforge.cli:main`, for every pipeline command (`ui`, `trace` and `sessions` are tools and are not captured);
     - each research script's `__main__` (`run_script`);
     - `pipeline.py`, which is the spec-compiled flow itself.

     Any other entry point is the one-step `entry` flow. A flow that runs inside a session checkpoints into that session (`<n>-<flow>.<step>`); local-flow attempts in `factory generate --flow local` are an example. Output, exit codes and exceptions are the entry point's own.
  2. **Capture** (`repoforge.stepper.capture`) is on by default; `REPOFORGE_CAPTURE=0` turns it off. It records five things, inert outside a capture:
     - files, through an audit hook: reads hashed and stored, writes hashed (with earlier versions, renames followed, created files marked), secret-named files never read;
     - commands, through a `subprocess.Popen` subclass: argv, cwd, the names of environment overrides, exit code, duration, stdout and stderr (streamed pipes too), and the Docker image id;
     - model calls, from `Drafter._write`, with checks attached;
     - decisions (`capture.decision`), at the choice points listed in docs/debugger/CAPTURE.md;
     - sub-steps (`capture.substep`).

     Content is stored by hash in a shared, compressed, redacted blob store.
  3. **Re-run any step alone** (`repoforge.stepper.fromhere`, "Debug from here", `repoforge sessions rerun`). A new debug session starts from the step's `from` checkpoint. An entry step re-runs **protected**: the workspace files it writes are restored afterwards, and the files the original step created are hidden during the re-run. A protected re-run also puts back the recorded content of every input the step read that has changed since (code excluded), and restores the current files afterwards. A flow step gets the folders its state names copied in, with the paths rewritten, and rebuilds its runtime from `runtime_opts`, which every nested step checkpoint carries. Model calls can be answered from the run's own captured calls (test mode).
  4. **`repoforge sessions verify`** checks each step three ways: every capture field present, re-runnable from its checkpoint, reproducible. Reproducible means same bytes for code steps, and same verdict for model and Docker steps. Paths are compared in one spelling: the re-run session's paths are mapped back to the original's, and paths inside the repository are compared relative to it. `--step` results are merged into the session's last full report.
  5. **Storage:** `sessions du`, `sessions gc --keep-last N --keep-tagged`, `sessions tag`.
- **Consequences.**
  - The 11 accepted tasks rebuild identically with capture on (docs/debugger/CAPTURE_RESULTS.md).
  - Checkpointed state now keeps dict key order. Previously the store sorted keys, so a re-run from a checkpoint rendered a different prompt. This changes no batch output: batch runs never round-trip state through the store.
  - Debug sessions started from a given state (fork, from here) now restore the runtime from it: the local flow's drafter counters and calls.
  - Python file I/O is hooked process-wide. Its cost is a hash per file a step opens. Effects outside Python's own I/O are recorded as commands but not undone by a protected re-run: Docker images, `git` inside `workspace/`, and files a container writes.

## ADR-R4 (research track, branch `research/phase4`): the advisor (the model answers typed questions; code writes every edit)

Numbered `R4` to match the research phase. Earlier phases recorded their decisions in `docs/research/phase<N>/DECISIONS.md`.

- **Context.** In Phase 3 the local model wrote patches, and 22% of its outputs hit the output cap. Its patches were byte-identical across runs for only 2 of 5 items. Phase 4 tests LLM-Modulo: the model never writes code, specs or tests.
- **Decision.**
  1. **Candidates by code (`src/repoforge/advisor/candidates.py`, `templates.py`).**
     - An AST index and call graph list the sites reachable from the adapter's entries.
     - Positions in each site take one of 16 edit templates. Fills come from the scope, the spec's literals and standard-library helpers.
     - A candidate is a description (position, template, fills) with a stable id. Its source is made only when it is checked.
  2. **Typed questions (`questions.py`, `rankers.py`).**
     - The questions are locate, template, fill (a ranking of 3), diagnose and assign.
     - Each is a JSON schema whose ids are an enum of the listed candidates, sent as Ollama's `format`. An invalid answer is retried once, counted, and then replaced by the heuristic order.
     - The model sees no test source, no hidden case and no upstream diff, and each prompt passes the leak guard.
  3. **Controller (`controller.py`).**
     - Hierarchical search: site, then template, then fill.
     - Budgets: 25 compiles and 12 questions.
     - A ranker either asks the model or answers in code (heuristic: the generator's order; random: seeded).
  4. **Spec-interpreter checks (`oracle.py`).** The spec's full interpreter-derived test module runs with local pytest in pooled package copies. Acceptance stays with the replay or Harbor.
  5. **Decision log.** Every question, decision and verdict is captured (`advisor.*` events). `repoforge advisor replay <session>` rebuilds each accepted patch with no model and compares SHA-256.
  6. **Ladder.** The order is binding → search → advisor → Phase 3 writer. `compile_feature`'s `"advisor"` rung and `pipeline.py --advisor` record the rung per artefact, including wrong patches (P4-D22).
  7. **Repository knowledge stays in the adapter** (`adapters/click_bindings/advisor.py`): entries, terms, raise fills, package files. `advisor/` never names a repository, as `test_core_never_mentions_a_specific_repository` enforces.
- **Evidence:** `docs/research/phase4/PHASE4_RESULTS.md`; decisions P4-D1..D22 in `docs/research/phase4/DECISIONS.md`.

## ADR-R6 (research track, branch `research/lean`): Lean certificates for the IR

- **Decision:** add a Lean 4 layer (`lean/`, core Lean 4.36.0, no Mathlib).
  - A second, total interpreter of the IR, written in Lean, computes every committed test's expected outcome. The kernel proves each equal to the Python interpreter's (`decide +kernel`).
  - Each shipped wrong solution's spec mutant is proved to differ from the spec on a test that caught it.
  - Seven laws of the operations are proved for all inputs.
- **Pieces:**
  - the generator: `repoforge.lean.spec_to_lean`, which reads the committed test modules;
  - the commands: `repoforge lean gen|check|certify|crosscheck|summary`;
  - the Lean interpreter as a program: `lake exe rfeval`;
  - a `certify` step in the spec-compiled flow.
- **Boundaries:**
  - Lean proves nothing about the target repository's code; Harbor stays the judge of the code.
  - The certificates are evidence (`<evidence>/lean/`, the `lean` entry of pipeline.json), not part of any package. A paired session showed contracts and packages unchanged.
  - Without Lean the step is skipped.
- **Evidence:** `docs/research/lean/LEAN_RESULTS.md`; decisions LN-D0..LN-D26 in `docs/research/lean/DECISIONS.md`.

## ADR-R5 (research track, branch `research/phase5`): edits that create code, bundles, stacking, a strict gate

- **Context.** In Phase 4, finding the site was solved (site recall 89–100%); writing the edit was not. No candidate kind created code, such as a new keyword with its attribute. No single candidate expressed a fix that spans sites. The spec interpreter's tests accepted two patches that the replay then rejected. All three factory specs (max-value, variadic-min, count-cap) ended at the human rung.
- **Decision.**
  1. **Kinds that create code (`advisor/create.py`).**
     - The kinds: new keyword with its attribute and info entry, class attribute, module constant, a check reading the attribute, a transform gated by it, a help item from it, and reordering of same-test `if` blocks.
     - They are generated from the spec's own declarations (`new_parameter`, validate, transform, format_error, help_fragment), never from upstream code.
     - The adapter supplies conventions only: annotations, raise forms, message-field expressions, info method, op-family entries.
  2. **Bundles.** A candidate can be made of candidates. Parts are merged by line hunks against the pristine files, so overlapping parts are invalid. The id hashes the part ids, and the decision log and `controller.replay` rebuild a bundle with no model.
  3. **Stacking (`advisor/stack.py`).**
     - Each check returns a per-test vector (the whole module, no `-x`). A part that fixes failing tests and breaks none becomes a state.
     - Search is best-first: width 5, at most 4 sites, 40 compiles and 12 questions per item.
     - Needs are ordered: all declared keywords first, then checks and transforms in turn, then help items, then Phase 4's candidates.
     - The model answers `assign` (op to site) and `fill` (a ranking of 3) over lists code made.
     - A spec that declares a keyword the code lacks is stacked from the start; otherwise Phase 4's single-edit search runs first.
  4. **The bundle rung.** A bundle accepted by stacking is recorded as rung `bundle` (references and wrong patches). Spec mutants are compiled from the pin by the advisor alone before the Phase 4 reference-tree route, and the pipeline's kill check keeps a patch only if an original test fails.
  5. **Strict gate (`advisor/gate.py`).**
     - For a candidate the spec's tests pass, it runs the repository's existing test modules for the files the candidate changes (the adapter maps files to modules), plus the commit's fail-to-pass tests for replay items.
     - It runs locally and is a filter only: the replay and Harbor still accept. It is opt-in (`strict`).
  6. **Repository knowledge stays in the adapter**, as in ADR-R4: `guard_modules`, `op_entries`, `annotation`, `raise_forms`, `message_field`, `info_method`.
  7. **Sessions and replay** (added late in Phase 5).
     - An entry session keeps its `RESEARCH_*`, `ADVISOR_*` and `P4_*` settings in its initial state, with secret-like names excluded. Its run step sets them during a re-run, so `sessions verify` re-runs with the original settings (P5-D19).
     - The decision-log replay of a mutant regenerates the mutated spec by id and checks it against the recorded one (P5-D14).
     - Content-addressed blob writes tolerate concurrent identical writes on Windows (P5-D15).
- **Evidence:** `docs/research/phase5/PHASE5_RESULTS.md`; decisions P5-D1.. in `docs/research/phase5/DECISIONS.md`.

## ADR-R7 (research track, branch `research/specgen`): specs enumerated by code, chosen by the model

- **Decision:** `repoforge factory generate --repo <adapter>` produces specs with no human writing.
  - **Enumeration.** Code enumerates candidate specs per planner cell (`specgen/enumerate.py`): a target parameter, the class that gains the keyword, and 1–3 catalogue rules, with slot options from fixed tables.
  - **Filters** run in order (`specgen/filters.py`):
    1. schema and lint;
    2. interpreter;
    3. reachability, where every rule node must change an outcome;
    4. interaction, using the four-way definition;
    5. novelty, both at the pin and across upstream history;
    6. duplicate, on IR structure and on predicted sites over every site the code rung could choose.
  - **Choosing.** A model only chooses ids from those lists through JSON-schema enums: shape, names, values and templates (`specgen/choose.py`).
  - **Decision log.** Every choice is logged, and `repoforge specgen replay` rebuilds the spec byte for byte with no model.
  - **Pipeline.** The spec then runs through the captured spec-compiled flow: tests, mutants, instruction, Lean `certify`, the advisor code rung, build, and the full Harbor matrix.
  - **Duplicate gate.** The function-level and changed-line measures, at threshold 0.5, run on the real reference before a task is copied to `contracts/<adapter>/specgen/`.
- **Boundaries:**
  - The model never writes specs, code, tests or instructions.
  - The catalogue, rule tables and lexicon are a disclosed hand-written input.
  - Nothing repository-specific is in core: the pin comes from `study.json`, and sites come from the adapter's advisor module.
- **Lean** now models `transform` (lower, strip, clamp), as the interpreter does.
- **Outcome:**
  - 5 of 6 generated specs became Harbor-ACCEPTED, fully certified tasks. None passed the duplicate gate, because the catalogue's surface is saturated on click (KNOWN_LIMITATIONS).
  - Shape recall of the 27 dev specs is 0.
- **Evidence:** `docs/research/specgen/SPECGEN_RESULTS.md`; decisions SG-D1..SG-D19.

## ADR-R8 (research track, branch `research/specgen2`): new surfaces for generated specs, a pre-registered duplicate measure, re-runs from logs

- **Decision:** widen `factory generate` to keywords that live outside the parameter classes, and judge duplicates with a measure fixed before any generated task was scored.
  - **Type-owned keywords** (SG2-D8, D9): a `new_parameter` API item can name a builtin type class (`Path`, `Choice`) as its `owner`. The renderer passes those keywords to the type constructor. The code rung reads `self.<kw>` in the type's methods and goes through `self.type` from a parameter's methods. The interpreter and Lean semantics are unchanged.
  - **Context settings** (SG2-D15): a `new_parameter` owned by `Context` sits in `command.api_args`, renders into `context_settings`, and is reached from parameter methods through the adapter hook `owner_access`.
  - **Repository knowledge stays in the adapter:** `raise_forms(where="type")`, `message_field(where="type")` and `owner_access` (SG2-D13, D15).
  - **Pre-registration** (SG2-D4..D7, `PREREG.md`, frozen at `fdc26e1`): S_site, S_struct and S_behav, with calibration on known duplicates, synthetic controls and hand labels committed before scoring. The measure failed calibration, so by the rule fixed in advance the strict gate (S_site < 0.5) is the only gate, and the pre-registered verdict is reported for information.
  - **Re-running from logs after a generator fix** (`scripts/research/sg2_revalidate.py`): a counted spec is replayed from its decision log, checked byte-identical, and sent unchanged through the full pipeline on the fixed code. The earlier package moves to the run's `superseded/` folder. The run's own result is reported as it happened.
  - **Novelty is fixed at the run's start** (SG2-D18): `filters.Context(before_run=...)` ignores specs from that run or later, so replay rebuilds the same candidate lists after the run has published.
- **Boundaries:** no new catalogue ops. The model still only chooses ids from code-made lists.
- **Outcome:** 3 counted generated tasks (Path with 3 interacting rules, Choice, Context), each Harbor ACCEPTED, fully Lean-certified, strict-distinct against every accepted task, built twice identically, and replayed from its own log.
- **Evidence:** `docs/research/specgen2/SPECGEN2_RESULTS.md`; decisions SG2-D1..SG2-D20.

## ADR-UI-1 (branch `ui/revamp`): a product UI over committed evidence, with a static export

- **Context:** `repoforge ui` was a developer tool (trace, model calls, debugger). The submission needs pages a judge can read in five minutes, and a live demo, without inventing numbers.
- **Decision:**
  1. **Two functions, Code Factory and Research**, at `#/factory/*` and `#/research/*`. The old views and URLs are unchanged under a Developer menu.
  2. **Read-only data layer** (`ui/sources.py`, `content.py`, `metrics.py`, `factory_data.py`, `product_api.py`). Every number is computed from committed files when a page renders and carries its source and how it was computed.
     - Files on other branches (Phase 5, Wave 1) are read with `git show <branch>:<path>`. Nothing is copied.
     - Paths are checked: relative, no `..`, never `.env`, `.git`, `workspace/` or `repoforge-data/`.
     - A missing source shows "not measured yet".
  3. **Owner-edited content** in `ui/content/` (Markdown and a stdlib-parsed YAML subset), marked `status: draft`. Numbers appear only as `{{metric:<id>}}` placeholders, and a test fails if one is typed in.
  4. **Run it** drives the existing `spec_compiled` session through the existing debug endpoints, with no new write path.
     - `/api/p/live` reads each finished Harbor job's JUnit to fill the kill matrix.
     - `/api/p/recorded` rebuilds a run from committed evidence when Docker is busy and in the static export.
  5. **Static export** (`repoforge ui export`) bakes every response into `static/data.js`.
     - It replaces local home paths with `~`.
     - It refuses to write if its secret scan finds anything. The scan covers every decoded string in the data, plus high-confidence shapes in the shipped JS and CSS.
  6. **No dependencies:** standard-library server, plain HTML/CSS/JS, inline SVG built with DOM calls (never markup strings), and the same CSP as before. The Stitch SDK (`tools/stitch/`) is a dev-only design tool.
- **Consequences:**
  - The pages are as current as the committed evidence.
  - The per-test kill matrix of research tasks comes from the pipeline's Docker runs (pin, reference, mutants), because their per-test Harbor `validation.json` lives in git-ignored `repoforge-data/`. The page labels which source it shows.

## ADR-R9 (research track, branch `research/world`): a world context engine as the source of feature candidates

- **Decision:** build features from a world graph instead of the enumerator's grid:
  - **The world graph:** domains, applications and their capabilities, each backed by evidence (a verbatim docs quote or a code symbol).
  - **Fitting:** a target is fitted into the graph, and a capability that peers have and the target lacks becomes a gap.
  - **Hand-off:** gaps are mapped onto the IR catalogue and handed to the unchanged specgen pipeline (`factory generate --from-world`).
  - **Code:** in `src/repoforge/world/`.
  - **Repo-agnostic:** no core module names a repository, application or domain (`test_world_agnostic.py`). Repository knowledge lives in data files (`world/*.json`, `policy.toml`), in the language adapters and in the generator.
- **Grounding:** every model answer is an id from a code-made list, or a structured object that code checks.
  - Quotes must match the cache verbatim at their offset.
  - Examples must be literal.
  - A fit verdict needs a symbol that exists in the study, and an absence needs empty mechanical checks with a peer term.
  - A mapping is accepted only if the IR interpreter reproduces the capability's examples.
  - The model never judges correctness.
- **Guardrails:**
  - effect tags on every IR op, with forbidden classes in `world/policy.toml`, so an unsafe capability is not expressible;
  - policy invariants checked in code; I1, I3 (template half) and I4 proved ∀ in Lean (`Laws/Policy.lean`);
  - free text only filtered.
- **Replay:** every answer goes to a decision log keyed by the prompt hash, and every fetch to a cache with a committed index. The whole pipeline reruns with no model and no network.
- **Outcome:** 536 model calls (206 `gemma4:26b`, then 330 `gemma4:31b` on the owner's endpoint).
  - **Inventory:** 12 domains, 64 libraries.
  - **Capabilities:** 551, with 663 of 663 quotes verbatim.
  - **Fits:** click, zod and a blind C# repository.
  - **Tasks:** 0 of 13 click gaps map onto the catalogue, so no new task. The catalogue, not the source of ideas, is the bottleneck.
  - **Realism:** recall of click's 27 real 8.x features is 1 at 10 and 2 at 30, against random 0 and 1 and the enumerator 0 and 0.
  - **Replay:** a full rebuild from the cache and decision log is byte-identical (36 of 36).
- **Evidence:** `docs/research/world/WORLD_RESULTS.md`; decisions WC-D1..WC-D13; blockers B1 (resolved), B2.

## ADR-R10 (research track, branch `research/promote`): tier promotion, gate by gate

- **Decision:** a behaviour moves up a tier (model-led → hybrid → deterministic) only through gates that code decides. Code lives in `src/repoforge/promote/`; operations live in `src/repoforge/ir/extensions/<op>/` as extension packages.
  - **Demand (Stage 1):** demand items are model-led tasks with verified case tables, world catalogue gaps, and world candidates rejected for a missing operation.
    - Code groups them by behaviour class and example shape. The model may only name merges by id.
    - A deterministic score picks one group: items, verified items, estimated size, whether Lean can model it.
    - A seeded split holds one item out before anything is built.
  - **Gate A (model-led → hybrid):** an operation package (schema, pure semantics, laws, deriver, mutants, PROPOSAL) must:
    - reproduce every case of every calibration item after triage (interpreter bug / case error / spec ambiguity; tasks are never edited);
    - then, frozen (by commit and by a digest of its code), reproduce every case of the held-out item.
  - **The model** may draft the operation's interface, recorded per file as `model-drafted`. Only tests, calibration and replay accept it.
  - **Gate B (hybrid → deterministic):** target bindings that replay the item's cases. Not attempted; its needs are listed in the results.
- **New surface:** `repoforge.ir.function.FunctionSpec`, a pure API function whose return value one extension op computes, with Python's argument binding. Function-surface ops are registered apart from the CLI-parameter extensions (`extensions.FUNCTION_NAMES`), because they have no CLI binding yet.
- **Commands:** `repoforge promote status [--group]` and `repoforge promote calibrate --group`. Both run from committed files with no model and no network.
- **Outcome of the first run:**
  - **Group:** `g:text-layout:call`, two Harbor-ACCEPTED local-flow `format-help-list` tasks.
  - **Operation:** `wrap_bulleted_list`, with an interface drafted by `gemma4:31b` from the calibration item only. 6 laws pass and are proved ∀ in Lean (standard axioms); Lean and Python agree on 2,016 inputs.
  - **Calibration:** 4/10 → 10/10 after one fix.
  - **Held-out:** 5/6 with the operation frozen (an `indent` argument it cannot express).
  - **Gate A: FAIL.** Nothing was promoted, and no hybrid task was attempted. 4 model calls.
- **Evidence:** `docs/research/promote/PROMOTION_RESULTS.md`; decisions PR-D1..PR-D9; blockers P1 (resolved), P2.

## ADR-FX1 (branch `fixes/fresh-clone`): one settings file, loud endpoint failures, model runs write outside committed files
- **Settings file:** every model path reads `--env-file`, else `REPOFORGE_ENV_FILE`, else `.env` in the repository root. No code names another folder's `.env`.
- **Endpoint failures:** one error (`MODEL_ENDPOINT_UNAVAILABLE`, exit 6). An outage is never an invalid answer, a rejected idea, an empty result or a logged world answer.
- **Writes:** model runs write to git-ignored folders (`runs/`, new folders under `drafts/`); committed logs and outputs are read only.
- **Details:** `docs/release/fixes/DECISIONS.md` (FX-D1..D12), results in `docs/release/fixes/FIXES_REPORT.md`.

## ADR-IS1 (branch `research/ir-loop`): intent synthesis as the factory's first step
`factory run --repo <name>` goes from a repository pin to packages in `examples/factory-run/` (`counted = false`).
The model only chooses from lists that code builds (anchor, surface, rules, slot values), ranks or writes code where no
binding fits; code assembles the specification and decides every step. Every model answer is logged and a run replays
without the model. `--contracts` keeps the old behaviour. New code: `src/repoforge/intent/`. Results and
limits in `docs/research/intent/INTENT_RESULTS.md`.
In v1.8 (merged) it reads the one settings file, stops with `MODEL_ENDPOINT_UNAVAILABLE` when the endpoint is down,
writes new runs to `runs/factory/` and never resumes a committed run. The round-1 `irloop` commands are not registered.

## ADR-V181: a model-free factory run, and a strength flag for new runs

- `factory run --no-model` subclasses the proposal step (`intent/heuristic.py`): code ranks and chooses from the same lists, and every choice passes the same checks; the code step runs with `use_model=False`. The run records `no_model`, so a replay needs no log.
- New runs record `strength_gate`: the build step flags wrong solutions failing fewer than 3 feature tests and derives extra interpreter-judged cases (`intent/strength.py`, from `research/factory-set` b23ea635). Older runs have neither key and replay unchanged.

Public exports (the ZIP and the public snapshot) leave out `evidence/**/*.tar.gz` (`.gitattributes` export-ignore): raw Harbor run archives hold local paths. Code that reads them (the UI's replay of a wrong solution) says they are withheld.

## ADR-V181-E: set B's chooser profile, shown and not counted
- Copied from `research/factory-set` (18a7c545), not merged: `intent/{chooser,cloud,gates,naming,setb,setb_build,space}.py`, `tests/research/test_setb.py`, and set B's packages to `examples/factory-set/`.
- `factory run --chooser ...` and `--no-model` run that profile; `--no-model` is that profile's deterministic chooser: it replaces ADR-V181's chooser, whose module (`intent/heuristic.py`) is removed, so there is one implementation. The strength gate stays one module (`intent/strength.py`): the intent flow flags below 3 failing feature tests, this profile rejects.
- Two generator fixes the profile needs (a mixed-case member case; an argument named by its type's metavar) apply only to specs with `provenance: world-gap`, so every earlier spec renders byte for byte as before (319 committed specs checked).

## ADR-V19-1: catalogue extensions as new IR ops, gated by a byte-identical regression (branch `preview/v1.9`)
- v1.9 adds new operations to `repoforge-ir/1` (first: `config_lookup`, E1; design in `docs/v19/DESIGN.md`). Each new op comes with all of these: interpreter semantics, deriver cases, spec mutants, an instruction line, a hand-written click binding (`adapters/click_bindings/v19.py`), menu rules, a Lean op with laws, and the Lean translation. The factory's choosers pick it only from code-made lists.
- New Lean fields default to empty, and the translator emits them only for specs that use the new op. So every existing generated module is unchanged.
- `scripts/v19/regress.py` proves that existing specs, derived tests, Lean modules and packages are identical to a baseline recorded at `v1.8.5-submission`. It runs after every extension.
- `scripts/v19/crosscheck.py` cross-checks Lean against Python on v1.9 specs through a second registry (`RepoForgeIR/V19Registry.lean`), so the generated `Registry.lean` is untouched.
- (v1.9 Stage 8, V19-D25) The UI gains task creation as its own job (`ui/create.py`): two new POST routes (`create/start`, `create/cancel`), one global lock, a watchdog, input limited to `{repo, chooser}`. Specs made on the page live in `ui-` run folders, which every counted report skips (`setb.APART`).
