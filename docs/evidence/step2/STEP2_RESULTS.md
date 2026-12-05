# Step 2 results: from one hand-made task to a factory

Branch `step2-factory`, 2026-11-24. Host: Windows 11, Docker Desktop (Engine 28.5.1), Harbor 0.25.0 (`00-environment.txt`). Repository: pallets/click 8.5.1 at `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`.

## Summary
- **What RepoForge now does.** It turns a **feature contract** into a Harbor package and decides acceptance from real `harbor run` evidence. One command, `repoforge factory run`, does this for a whole directory of contracts.
- **The final clean run.** It built and validated all **5 click contracts** in **34.3 minutes** (2058.6 s):
  - Step 1's task, re-expressed as a contract;
  - the 4 new tasks the user picked (C1, C3, C5, C6).

  The run started from an empty `tasks/factory/`, with only Docker's image cache reused. **5 of 5 were ACCEPTED.**
- **No failed attempts.** All 27 Harbor runs succeeded on the first attempt; no infrastructure failure, no retry.
- **Every task passed the full matrix:**
  - **oracle:** reward 1;
  - **nop:** reward 0, every behaviour test failing and every guard test passing;
  - **wrong patches:** each scored 0 and failed exactly the tests its contract declares, nothing more or less;
  - **oracle repeat:** identical to the first oracle run;
  - **regression:** no run lost any of click's 2434 baseline-passing tests.
- **Golden check.** The generated `click-conflicts-with` package reproduces Step 1's hand-made one byte for byte in `instruction.md`, `solution/patch.diff`, `tests/test_feature.py` and both id lists (checked again after the final run).
- **Variation is measured** (`repoforge variation report`):
  - 3 task types, 5 code areas and all 10 rule kinds;
  - 4 of the 5 tasks edit `src/click/core.py`, but no two touch the same function.
- **Two of the new tasks fix real bugs at the pin.** The builder itself reproduces each bug before the fix and confirms the fix after it, and the output is stored in the package's build record.
- **Three wrong patches are ports of public rejected AI pull requests,** and each scores 0.

## What was built

| Command | Does |
|---|---|
| `repoforge task build CONTRACT --out DIR [--clone CLONE]` | Renders the Harbor package from the contract, using the adapter for everything repository-specific. Then it calibrates in Docker, using the package's own verifier image and `test.sh`, against the pristine checkout and against the reference patch, and runs the bugfix reproduction. It writes the id lists and `repoforge-build.json`. It fails loudly on any of these: baseline failures, a reference that fails or regresses, no discriminating test, guards without a `guard_note`, or a reproduction that does not show the bug and its fix. |
| `repoforge task validate PACKAGE --evidence-dir DIR` | Runs oracle, nop, every wrong patch (from a temporary renamed copy) and an oracle repeat through `harbor run`. It then prints `ACCEPTED`, `REJECTED` (with reasons) or `UNVERIFIED` (infrastructure failed twice), and writes `validation.json`, `summary.md` and each Harbor job as `tar.gz` (without the `/app` copy). |
| `repoforge factory run --contracts DIR ...` | Both steps for every contract, plus one report (`factory-report.md`). |
| `repoforge variation report --contracts DIR --clone CLONE` | Measured variation (`variation.md`, definitions in `docs/variation.md`). |

**Supporting pieces:**
- **Contract schema.** `src/repoforge/contracts/`; format described in `docs/contract-format.md`.
- **Adapter interface and the click adapter.** `src/repoforge/adapters/`. A unit test fails if the core names a repository.
- **Package templates.** `src/repoforge/packaging/assets/`.
- **Decisions.** ADR-023 (Windows) and ADR-024 (factory).

## Factory report (final clean run)

From `factory-report.md` (console: `09-factory-run-console.txt`; start 15:07:06Z, end 15:41:25Z):

| Contract | Type | Prior attempt | Verdict | Oracle | Nop | Wrong patches (derived from public PRs) | Wrong-patch rewards | Oracle repeat | Repro pin → ref | Build s | Validate s | Total s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `conflicts-with` | feature | none | **ACCEPTED** | 1 (behaviour 27/27 pass, no guards) | 0 (behaviour 0/27 pass, no guards) | 2 (0) | 0,0 | 1 (behaviour 27/27 pass, no guards) | - | 32.3 | 356.3 | 388.6 |
| `duration` | feature | none | **ACCEPTED** | 1 (behaviour 29/29 pass, no guards) | 0 (behaviour 0/29 pass, no guards) | 3 (0) | 0,0,0 | 1 (behaviour 29/29 pass, no guards) | - | 29.8 | 407.6 | 437.4 |
| `envvar-error-hint` | bugfix | none | **ACCEPTED** | 1 (behaviour 9/9 pass, guards 6/6 pass) | 0 (behaviour 0/9 pass, guards 6/6 pass) | 3 (0) | 0,0,0 | 1 (behaviour 9/9 pass, guards 6/6 pass) | exit 1 → 0 | 30.4 | 401.2 | 431.6 |
| `invoke-parameter-source` | bugfix | rejected_ai_pr | **ACCEPTED** | 1 (behaviour 13/13 pass, guards 5/5 pass) | 0 (behaviour 0/13 pass, guards 5/5 pass) | 3 (1) | 0,0,0 | 1 (behaviour 13/13 pass, guards 5/5 pass) | exit 1 → 0 | 31.4 | 395.3 | 426.7 |
| `metavar-ellipsis` | change | rejected_ai_pr | **ACCEPTED** | 1 (behaviour 6/6 pass, guards 7/7 pass) | 0 (behaviour 0/6 pass, guards 7/7 pass) | 2 (2) | 0,0 | 1 (behaviour 6/6 pass, guards 7/7 pass) | - | 29.6 | 344.8 | 374.3 |

- **Total wall time:** 2058.6 s, i.e. **34.3 min** for 5 tasks and 27 Harbor runs.
- **Per task:** 374–437 s. Builds take 30–32 s each. A Harbor trial takes 51–100 s, most of it click's full suite running twice (feature and regression).
- **Regression in every run:** 2434 passed, 0 lost.

### Wrong patches per task

| Task | Wrong patches | Derived from public rejected PRs | Failing tests (exactly as declared) |
|---|---|---|---|
| conflicts-with | 2 | 0 | 2, 2 |
| duration | 3 | 0 | 1, 1, 1 |
| envvar-error-hint | 3 | 0 | 1, 1, 1 (W1 and W3 are caught only by guards) |
| invoke-parameter-source | 3 | 1: W1 from [#3790](https://github.com/pallets/click/pull/3790) | 8, 4, 1 |
| metavar-ellipsis | 2 | 2: W1 from [#3839](https://github.com/pallets/click/pull/3839), W2 from [#3775](https://github.com/pallets/click/pull/3775) | 3, 3 (W2 is caught partly by guards) |

**Total: 13 wrong patches, 3 of them derived from public rejected PRs.**
- **How the ports were made.** Only each PR's change to `src/click/core.py` was ported to the pin; its tests were dropped. The #3790 port also adds the `INVOKE` enum member, so the tests compare recorded sources instead of failing on a missing name.
- **#3725 was not used separately.** It makes the same code change as #3839.
- **Every public PR checked violates our spec.** For each one the failing tests show which rule it breaks; none was set aside for agreeing with the spec.

### What the guard tests protect

Guards are feature tests that already pass at the pin. The validator requires them to pass in the oracle **and** the nop runs; the behaviour tests must pass in the oracle and fail in nop. The sentences come from each contract's `task.guard_note`, and the build refuses a package that has guards but no note.

- **conflicts-with, duration:** no guards. Every feature test needs the new API.
- **envvar-error-hint (6):** The guards keep an explicit envvar (string or list) taking priority over the derived name. They also keep error messages free of any env var hint in each of these cases: `show_envvar` is False, `allow_from_autoenv` is False, there is no prefix, or `get_error_hint` has no context. So a fix that names the variable too eagerly fails.
- **invoke-parameter-source (5):** The guards keep the calling context's own sources unchanged, and keep `None` for parameters with `expose_value=False` and for unknown names. They also keep a plain-callable `invoke` free of recorded sources, and keep command-line parsing and the values passed by `invoke`/`forward` exactly as at the pin.
- **metavar-ellipsis (7):** The guards keep everything outside repeatable value-taking options exactly as at the pin: single-value options, `nargs` options without `multiple`, flags and counters, argument usage forms and collected values. They also forbid a second ellipsis where the pin already shows one (`metavar='ITEM...'`, `nargs=2` with `multiple`), which is what catches the help-only patch from PR #3775.

### Bugfix reproductions (stored in each package's `repoforge-build.json`)

| Task | At the pin (exit 1) | With the reference (exit 0) |
|---|---|---|
| envvar-error-hint | `--help` shows `[env var: MYAPP_PORT; required]`, but the error is `Error: Missing option '--port'.` → `REPRODUCED` | `Error: Missing option '--port' (env var: 'MYAPP_PORT').` → `FIXED` |
| invoke-parameter-source | Direct call: `DEFAULT`; `ctx.forward`, `ctx.invoke(count=42)` and `ctx.invoke` all give `None` → `REPRODUCED` | `DEFAULT`, `INVOKE` and `DEFAULT` → `FIXED` |

## Variation (measured)

From `variation.md`, generated by `repoforge variation report`.

| Task | Type | Area | Rule kinds | API surface | Functions touched (reference) | +/- lines |
|---|---|---|---|---|---|---|
| conflicts-with | feature | core-parsing | source-precedence, cross-parameter, ordering, error-format | new-parameter | `Command._check_option_conflicts`, `Command.parse_args`, `Option`, `Option.__init__`, `Option.to_info_dict` | +54/-0 |
| duration | feature | types | parsing, boundary, ordering, error-format | new-type | `Duration.*` (6 methods), `DurationInfoDict`, `_format_duration`, `_is_whole_non_negative`, module level in `types.py` and `__init__.py` | +115/-0 |
| envvar-error-hint | bugfix | error-reporting | error-format, source-precedence, cross-command | changed-behaviour | `Option._auto_envvar_name`, `Option.get_error_hint`, `Option.get_help_extra` | +20/-8 |
| invoke-parameter-source | bugfix | core-context | state, source-precedence, ordering, compatibility | changed-behaviour | `Context._invoke`, `Context.forward`, `Context.invoke`, `ParameterSource` | +49/-2 |
| metavar-ellipsis | change | help-formatting | output-format, boundary, compatibility | changed-behaviour | `Option.make_metavar` | +17/-0 |

**Coverage:**
- **Task types:** 3 (feature, change, bugfix).
- **Areas:** 5.
- **Rule kinds:** all 10 the schema defines.
- **API surfaces:** 3 (new-parameter, new-type, changed-behaviour).

**Pairwise overlap (Jaccard):**
- **Functions touched:** 0.00 for every one of the 10 pairs.
- **Files:** 1.00 for the six pairs among the four tasks that edit `core.py`, and 0.00 for every pair with `duration`.
- **Test API,** without the shared harness (`click.command`, `click.option`, `CliRunner`, `.invoke()`): 0.00–0.38. The full pairwise table and the per-task API lists are in `variation.md`.

Line counts are non-blank lines. The size column in `08-task-candidates.md` was an estimate.

## Surprises and deviations

1. **Windows host (preflight, at the user's choice).**
   - **What failed.** 9 offline tests failed. Building the M1 test image for the first time then exposed 3 more failures, in Docker tests that had never run.
   - **The 3 Docker failures:**
     - a symlink check that missed links on Windows (a real G6 gap);
     - patches being read as text, which changed their bytes and hash on every OS;
     - a rename lock.
   - **Result.** All fixed (ADR-023); the suite now gives 234 passed (`03-*`).
2. **Bugs in my own factory code, caught by its own checks:**
   - the builder left `__pycache__` in the package and omitted Harbor's `.gitignore`;
   - the validator split test ids on whitespace and wrongly REJECTED the golden package (`06a-*`, evidence kept);
   - pytest's `Failed: DID NOT RAISE` was classified as OTHER, not as an assertion, which would have rejected correct wrong patches. Now ASSERTION, with unit tests.
3. **Guard tests (deviation from STEP2_PROMPT §4.1, ADR-024).**
   - **Why.** Change and bugfix tasks need tests that already pass at the pin, so "nop: all feature tests failing" cannot hold.
   - **The rule now.** Behaviour tests must fail in nop and guards must pass, each enforced separately, and the reward still requires every feature test.
4. **The public rejected PRs all break our specs.** That is partly by design: our specs state rules (an explicit metavar gets `...`, keyword arguments report `INVOKE`) that the PRs did not consider. The ports are labelled in the contracts, build records, summaries and this report.
5. **A side effect of the `INVOKE` design.** Inserting `INVOKE` between `ENVIRONMENT` and `DEFAULT_MAP` keeps the documented "most to least explicit" order, but shifts the integer values of `DEFAULT_MAP` (4→5) and `DEFAULT` (5→6). The instruction says so explicitly. Click's own suite passes.
6. **The first factory run was stopped by me, at the user's request for the behaviour/guard split.**
   - **Timing.** It was midway through the fourth task.
   - **What happened to its output.** Its partial output (3 ACCEPTED validations, 1 in progress) was moved, not deleted, to the git-ignored `build/aborted-factory-run-20261124T1439Z/`.
   - **The rerun.** The report above comes from a second clean run after the change.
7. **Development checks caught test mistakes before any Harbor run:**
   - a C3 test asserted a `metavar` key that `to_info_dict()` does not have;
   - a C5 test expected a period that click does not add.

   Both were fixed in the contract. No generated package was ever edited (`MANUAL_EDITS.md`).
8. **Sizes.** `duration` is +115 non-blank lines (+153 raw) against an estimate of 50–70.

## Limitations (also in `KNOWN_LIMITATIONS.md`)

- **KL-1: can code under test write `/logs/verifier/reward.*`?** Status: **yes, it can write there. Direct reward writes are mitigated, and one report-forgery variant remains a false pass.**
  - **Answered by experiment in Step 1, and re-confirmed in every Step 2 run.** Every Step 2 Harbor job, all 5 generated packages included, prints `logs dir: 777 root:root` and `KL-1 probe: uid 10001 CAN write to /logs/verifier`.
  - **Direct writes (Step 1 tamper run Ta):** reward 0. The generated `test.sh` keeps the same defence: pytest runs as uid 10001, every uid-10001 process is killed after each pytest run and after the precheck, and root then deletes and rewrites `reward.json` and `reward.txt`.
  - **JUnit-only forgery (Tb):** caught since v1.1.0, which rejects a pytest exit code that contradicts the report. Every generated package ships that `score.py`.
  - **JUnit forgery plus `os._exit(0)` inside pytest (Tc2):** **still reward 1 (false pass).** The fix is to judge outside the process that runs candidate code, which is not built yet.
  - **Not re-run in Step 2.** The tamper patches were not re-run against the generated packages. Their `test.sh` and `score.py` come from the same templates as Step 1's v1.1.0 task (differences listed in `04-golden-diff.txt`), so the status above is expected to carry over but is not re-measured.
- **The factory does not write contracts.** AI drafting was OFF, and Claude Code wrote the contracts in session. No LLM API call was made by RepoForge.
- **No real agent has run any task** (decision: OFF). Difficulty and instruction clarity are unmeasured.
- **One author wrote the tests and 10 of the 13 wrong patches.** The 3 PR-derived wrong patches are an independent check, and all were caught without changing the tests.
- **Contamination:**
  - three tasks have public issues (#3652, #3914, #2753);
  - two have public rejected PRs (#3839, #3775, #3725; #3790).

  This is declared in every `task.toml` as `public_prior_attempt`.
- **Some rules are our design, not upstream's:**
  - an explicit metavar gets `...`;
  - the position of `INVOKE` and its integer shift.

  An agent that follows the instruction can satisfy them; one that follows upstream habits fails.
- **Measurement limits:**
  - **Function mapping is Python-only.** The test API matches method names only (`CliRunner.invoke` and `Context.invoke` both count as `.invoke()`).
  - **Same file, separate functions.** Four tasks share `core.py` but no function; combining their patches was not tested.
- **The package environment is not fully pinned or locked down:**
  - **Agent user.** The agent runs as root; `harbor lint --select ALL` reports `root-agent` for every package, as in Step 1.
  - **System packages.** `apt-get` packages are not version-pinned.
- **Validation is slow:** about 6–7 minutes per task, run one after another.

## Evidence index

| Path | What |
|---|---|
| `00-environment.txt` | Tool versions, Docker check |
| `01-*`, `02-*`, `03-*` | Windows test failures, triage, and the passing suites after the fixes |
| `04-golden-diff.txt`, `05-harbor-lint-golden.txt` | Golden package vs Step 1, lint |
| `06a-*`, `06b-*` | Golden validation: wrongly REJECTED by a validator bug, then ACCEPTED |
| `07-candidate-repros-at-pin.txt`, `08-task-candidates.md` | Candidate research and reproductions |
| `09-factory-run-console.txt`, `factory-report.md` | The final clean factory run |
| `10-full-pytest-final.txt` | Final RepoForge suite: 287 passed, 1 skipped (network), 1 xfailed (KL-1) |
| `runs/<package>/<validation-id>/` | The final run's `validation.json`, `summary.md` and Harbor job archives |
| `validations/<package>/<validation-id>/` | Earlier per-task validations during development (all ACCEPTED except the golden validator-bug run) |
| `builds/<package>/` | Development-build records, including the reproduction outputs. The final run's records are in `tasks/factory/<package>/repoforge-build.json`. |
| `variation.md` | Measured variation |
| `../../../tasks/factory/` | The 5 generated packages, unedited |
