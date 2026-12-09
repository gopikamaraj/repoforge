# v1.8.5: judge usability

Tag `v1.8.5-submission` (`2184291a`), branch `release/v185`, from `release/v184` (v1.8.4 plus its records). Public snapshot
`submission-v1.8.5-public` = `52e77cf0a4ebcae90ef45c15603c4625845b673d`, one child of `558c7d53` (v1.8.4), tree `6f84a6b1`. Nothing pushed.
No change under `tasks/`, `examples/`, `evidence/` or any package. No cloud model built any release package.

## 1. Cloud chooser
**What `--chooser cloud` called before:** `intent/cloud.py` took the first provider with a key in the settings file (Anthropic, then Gemini),
only behind `--allow-cloud`, through the drafting backends (`GeminiBackend` / `AnthropicBackend`), which also demand a configured
price per token. Logged to `cloud-calls.jsonl`. `auto` tried it last, after the heuristic.

**Now:** `--chooser cloud --provider anthropic|gemini` (implies the permission), keys `ANTHROPIC_API_KEY` / `GEMINI_API_KEY` from the
environment or settings file, models `REPOFORGE_ANTHROPIC_MODEL` (default `claude-haiku-5-5`) / `REPOFORGE_GEMINI_MODEL`
(default `gemini-3.8-flash`, the id in DISCLOSURE.md). `--chooser auto`: local model, then a cloud key if present, then code.
Own thin client on the shared HTTP layer (no price needed): temperature 0, schema forced (Anthropic tool input_schema / Gemini
responseJsonSchema), the answer validated against the schema here (invalid ones rejected, logged with `invalid`), then code's gates
check every id; every call logged (provider, model, prompt hash, answer, tokens); `--replay` answers from the log, no key.
Missing key with `--chooser cloud`: stops before anything runs.
**Live-tested providers: none.** The env file holds neither key (checked by provider name only, no value read or printed), so both
providers are tested with mocked HTTP only (`tests/unit/test_cloud_chooser.py`, 10 cases). No cloud call was made.

## 2. Free-RAM thresholds found
| Where | Was | Now |
|---|---|---|
| `src/repoforge/irloop/stages.py` `wait_for_docker` (factory run builds and validation) | 3 GB | **2 GB**, `REPOFORGE_MIN_FREE_GB` overrides |
| `src/repoforge/instance/run.py` `wait_for_docker` (also used by `scripts/release/v181_validate.py`, `v183_validate.py`) | 3 GB | **2 GB**, same variable |
| `scripts/agents/run_one.py`, `run_one_lib.py` | 3 GB | 2 GB |
| `scripts/research/var_job.py` | 6 GB (a cleanup trigger, not a start gate) | **unchanged** (research script) |
| UI and the package runner | none | none |
| `scripts/demo/record_take.py` (video branch) | 3 GB | 2 GB (v1.8.4 session) |

## 3. Speed (opt-in)
- `factory run --validate quick|full` (default full). Quick: spec tests and wrong solutions with local pytest on the pinned checkout
  (2 to 3 s a run; its counts match the Docker record for the task I compared), then one official Harbor oracle and one nop.
  Verdict `QUICK_OK` (never `ACCEPTED`); the run summary, build record, validation summary and `provenance.json` say `quick`.
- Harbor environment reuse: Harbor deletes a run's environment by default. `--no-delete` keeps the cached layers and changes no
  package file. One oracle run on a set-B package: default 98.4 s, 96.1 s; `--no-delete`: 99.5 s (first), 80.9 s, 76.6 s. Enabled
  in `validate._harbor`; `REPOFORGE_HARBOR_DELETE=1` restores the default. It leaves cached images (shared layers) behind.
- `factory run --repo click --no-model --ideas 1`: **full 698 s** (build 636 s, 7 Harbor runs, ACCEPTED); **quick 510 s** (build 377 s,
  2 Harbor runs, QUICK_OK, includes two RAM waits). One run each, one machine.
- Rebuild of `max-uses` with no model (README row 7): 40 s, byte-identical (clone `workspace/click-full`).
- The README line "all 21 about 21 min" is not what the records say: v1.6 estimated about 21 min per package and the 21 took about
  7 hours with waits; the README says that. Rows 1 to 7 "about 7.5 min" is the earlier figure, not re-measured.

## 4. Checks
Full suite: **1,168 passed, 2 skipped, 1 xfailed (KL-1), 1 deselected** (21 min). Deselected: `test_capture_pipelines.py::test_spec_compiled_pipeline`,
which fails identically on the untouched v1.8.3 tree here (also deselected in v1.8.4). UI: static site opened, Process flow for four tasks correct, no errors.
ZIP `dist/repoforge-submission.zip`: 78,430,841 bytes, 18,558 files, SHA-256 `59921c8930963a0ea79b203a722bd5c15eda2c2271dc653d073a708f826372fa`;
`verify_zip.py` against the public tree and against the snapshot commit: 0 problems; identity scan of the ZIP and of the snapshot: 0 hits.
Previous ZIPs kept (`-v1.8.3`, `-v1.8.4`).

## Not done
Live cloud test (no key); no push; the 21 min and 7.5 min README figures not re-measured; `var_job.py` left at 6 GB; quick mode covers
`factory run --repo` only, not `factory run --contracts`; the fresh-clone README run was not repeated for this release.
