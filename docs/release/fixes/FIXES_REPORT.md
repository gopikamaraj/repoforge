# Fresh-clone and model-path fixes (4-5 Dec 2026)

**Result.** All nine fixes are done, each with a unit test seen failing before and passing after. They are on branch `fixes/fresh-clone`, based on tag `v1.7.2-submission` (6d6133d5). `git diff v1.7.2-submission -- tasks contracts evidence lean` is empty. Nothing was pushed. The source of the problems is the smoke test (`MODEL_SMOKE.md` on `research/agents`).

## The fixes

| # | Fix | Before | After | Test (`tests/unit/`) |
|---|---|---|---|---|
| 1 | Specgen on a fresh clone | `git apply` crash: zod contracts measured against the click checkout | only the pinned repository's contracts are measured (41 click contracts, 38 distinct task names) | `test_fx01_specgen_sites.py` |
| 2 | Replay without a model | `--replay-from` alone called the model | selects the replay drafter itself; another `--drafter` is refused; specgen refuses the option; the ladder's `--advisor log:` refuses `--model` | `test_fx02_replay_without_model.py` |
| 3 | One endpoint source | `../repo-forge/.env` hard-coded in several paths; `REPOFORGE_ENV_FILE` ignored | `--env-file`, else `REPOFORGE_ENV_FILE`, else `.env` in the repository root, for every path; offline model label from `REPOFORGE_DEFAULT_MODEL` | `test_fx03_one_endpoint_source.py` |
| 4 | Windows line endings | README command did not keep `autocrlf=false`; a 2.9 MB rebuilt reference | `git clone -c core.autocrlf=false`; a CRLF checkout is refused (`CHECKOUT_HAS_CRLF`); the derived worktree is forced to LF | `test_fx04_crlf_checkout.py` |
| 5 | Endpoint failures are loud | ladder and world exited 0; local flow said "no idea passed the filters" after 405 s | exit 6, one message naming `OLLAMA_BASE_URL` and `REPOFORGE_OLLAMA_MODEL`, in 1-4 s when the endpoint is down at the start | `test_fx05_endpoint_failures_are_loud.py` |
| 6 | Stale locks | silent wait up to 3600 s | a dead owner's lock is cleared; a live one is reported every 30 s | `test_fx06_model_locks.py` |
| 7 | World engine outages | failed calls stored in the decision log as answers | never logged; the stage stops | `test_fx07_world_outage_not_logged.py` |
| 8 | Specgen finds nothing | exit 0, `attempts: 0` | "No new candidates ... --ranker model was not needed", exit 5; README says so | `test_fx08_specgen_nothing.py` |
| 9 | No writes to committed files | model runs appended to committed logs and overwrote committed outputs | they write under `runs/` and new folders in `drafts/`, both git-ignored | `test_fx09_no_writes_to_committed_files.py` |

Before/after test counts per fix are in `PROGRESS.md`; choices made along the way in `DECISIONS.md`.

## Fresh-clone test

A temporary clone of the branch (`git clone -c core.autocrlf=false`, 28 s; 0 CRLF files), installed as the README says (100 s), with click cloned twice into `workspace/` (43 s). No Docker (`DOCKER_HOST` pointed at a closed port). The clone was deleted afterwards. It was made at 7917443c; the later change dd66a5c3 (fix 5, unconfigured endpoint) was pulled into it for the checks marked †.

**Offline suite** (710 s), no tracked file changed:

| Folder | Result |
|---|---|
| unit | 715 passed |
| integration | 19 passed, 1 deselected |
| verification | 26 deselected (all need Docker) |
| research | 304 passed, 5 skipped, 2 deselected |
| security | 37 passed, 1 skipped |

**`factory generate`:**

| Run | Result | Time | Model calls |
|---|---|---|---|
| specgen, `--repo click --ranker model`, endpoint dead | no crash with no site cache; "No new candidates: 940 enumerated; duplicate 95, interaction 120, reachability 44"; exit 5; git status clean | 586 s | 0 |
| direct flow, 1 attempt, `gemma4:31b` | spec passed, tests drafted, then `docker command failed` (expected: no Docker); git status clean | 71 s | 2 |
| `--replay-from` that run, endpoint dead, no `--drafter` | same verdict and reason; **9 of 9 model-derived artefacts byte-identical** (brief, spec and tests records and prompts, spec, plan, settings, study) | 5 s | 0 |

**Not byte-identical:** `a01/attempt.json` differs, only in timings (`seconds`, `stage_seconds`) and call bookkeeping (server, model, context, `replayed`); the replay also adds `replay.json`. A run's timing record cannot be reproduced, so "byte-identical" holds for everything the model's answers produce, not for that file.

**Endpoint down** (empty settings file / URL on a closed port):

| Path | Empty | Dead |
|---|---|---|
| `config smoke` | exit 6, 1 s † | exit 1, 10 s: the smoke report, whose error is the same message |
| `factory generate` direct | exit 6, 1 s † | exit 6, 3 s |
| `factory generate --flow local` | exit 6, 1 s † | exit 6, 3 s |
| ladder, `--advisor model` | exit 6, 3 s | exit 6, 4 s |
| ladder, `--model` | exit 6, 2 s | exit 6, 4 s |
| `world gaps --mode live` (cached answer removed) | exit 6, 2 s | exit 6, 3 s |

None of these runs reached a model. Not shown live: specgen's chooser (click has nothing to choose, so it never builds a client; it uses the same client as the ladder) and the step debugger (interactive).

## Other live checks (`gemma4:31b` only, one call at a time)

| Run | Result | Calls | Replay with the endpoint dead |
|---|---|---|---|
| `world gaps --mode live`, 1 scenario | exit 0; wrote only `runs/model/world/` | 1 | gaps file byte-identical |
| ladder `pipeline.py count-cap --advisor model` | reference **unresolved** (`budget: compiles`); wrote only `runs/` | 3 | not run |
| the smoke test's ladder driver, same spec | same three answers, unresolved | 3 | identical outcome with `--advisor log:`, on this branch and on the unchanged base tag |

The smoke test resolved `count-cap` this way yesterday. It does not now, and these changes are not the cause: the base tag accepts the recorded run's log without a `LogMiss`, so it asks the identical three questions, and reaches the same result. The model's answers differ; why is not known (server state or context size are candidates). The heuristic ranker still produces the committed patch byte for byte.

Nine generation calls in all. The first two were sent with `num_ctx` 32768 while the shared server showed `gemma4:31b` loaded at 49152, which may have made it reload for the other session; the other seven used 49152. No unload was sent.

## Full suite and secret scan

**Offline suite, twice, in the worktree** (`-m "not docker and not network"`, at dd66a5c3 and again with the report draft committed):

| Folder | Run 1 | Run 2 |
|---|---|---|
| unit | 717 passed | 717 passed |
| integration | 19 passed, 1 deselected | 19 passed, 1 deselected |
| verification | 26 deselected | 26 deselected |
| research | 305 passed, 4 skipped, 2 deselected | 305 passed, 4 skipped, 2 deselected |
| security | 37 passed, 1 skipped | 37 passed, 1 skipped |
| **Total** | **1078 passed, 5 skipped, 29 deselected** (760 s) | **1078 passed, 5 skipped, 29 deselected** (604 s) |

The 29 deselected tests need Docker or the network and were not run.

**Secret scan** of the branch's commits since the base tag (added lines and commit messages): the release scanner's patterns (tunnel hosts, tokens, `.env` assignments, home paths), the user's name, and the configured endpoint URLs and hosts, plain and base64. **0 hits.** The only other URL-like text is a regular expression in the fix 4 test.

## Package diff

`git diff v1.7.2-submission -- tasks contracts evidence lean` is empty. `specs/` and `tasks/MANIFEST.json` are unchanged too.

## Changed behaviour to know at integration

- A single timed-out call now stops a ladder or world run (they allow one try); rerun to continue.
- The local flow still pauses and retries when the endpoint drops **mid-run**, and stops only after the pauses. The fast failure applies when it is down at the start.
- An unconfigured endpoint is now `MODEL_ENDPOINT_UNAVAILABLE` (exit 6) where it was `DRAFTING_FAILED` (exit 1).
- `factory generate` writes its report, progress log and validation evidence to `runs/factory/` by default.
- Call budgets of the research scripts and the world engine are counted over the new logs, so they start from zero.
- `.env` is looked for in the repository root (or via `REPOFORGE_ENV_FILE`), not in the current directory or `../repo-forge`.

## Not fixed

- The local flow still unloads its model from a shared server when it finishes (smoke item 10; not on the list).
- `docs/site/static/data.js` (the exported UI) still holds the old README text with `git -c core.autocrlf=false clone`; it was not re-exported.
- Empty answers that past outages left in committed world decision logs are still there; removing them would change replay.
- `scripts/agents/*` keep their own `.env` lookup in the current directory (they already read `REPOFORGE_ENV_FILE`).
- A live world stage 4 followed by live stage 5 reads its own mirror; a **replay** of such a chain reads the committed inputs and would stop on a question the log does not hold.
