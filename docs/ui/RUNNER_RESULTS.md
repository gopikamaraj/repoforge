# RepoForge — See a task run: results

Branch `ui/package-runner`. Terminology: "oracle" is only Harbor's `-a oracle` run; RepoForge's own interpreter is the "spec interpreter".

## What was built (routes)

| Route | Content |
|---|---|
| `#/factory/package?id=<package folder>` (21 packages) | five tabs (instruction.md, solution/, tests/, environment/, task.toml) with file hashes, and "Run this package" |
| same page, `kind=nop|oracle|wrong:<id>` | live run (SSE, phases, log, Cancel, "busy" when a job or lock exists) or replay of the saved evidence; reward panel recomputes Harbor's reward (rule 6) and shows it next to the recorded one |
| `#/factory/interp?id=<package folder>` (14 spec-based packages) | IR graph with plain-language node labels; derived case table (invocation, guard, differential row, declaration, help); node-by-node evaluation with each node's input and output, first failing check and final outcome; the feature test (id, source lines), nop and oracle results and Lean certificate; each wrong solution's changed node, its answer and whether it catches the case; typed input (spec interpreter only) |
| `/api/p/package`, `/api/p/packages`, `/api/p/interp`, `/api/p/interp-eval`, `/api/runner/{plan,replay,result,state,stream,file}`, POST `/api/runner/{start,cancel}` | backing endpoints (127.0.0.1 only; POSTs need the per-launch token) |

## Live run through the UI (Docker free beforehand, `docker ps` empty; Path task `trim-value-min-size-value-regex`)

| Run | Phase starts (s) | Total | Recomputed reward | Recorded reward | Equal |
|---|---|---|---|---|---|
| oracle | building 0.0, starting 12.5, agent 18.3, tests 37.8, reward 62.0 | 75.2 s | **1.0** | 1.0 | yes |
| nop | building 0.0, starting 11.4, agent 17.2, tests 32.7, reward 59.6 | 72.7 s | **0.0** | 0.0 | yes |

Screenshots: `docs/ui/live/live-<kind>-<n>-<phase>.png` and `live-<kind>-final-reward.png`; numbers: `live-<kind>.json`. Phase times come from `docker events` and include Harbor's own housekeeping between markers (UR-D decisions). Earlier identical runs gave oracle 1.0 and nop 0.0 as well; the two above are the final code.
Live cancel (nop, cancelled in the agent phase): the page showed "Cancelled" after 0.6 s; `docker ps` was empty afterwards, the lock file was gone and Start was enabled again (`docs/ui/live/cancel-live.json`, screenshots `cancel-*.png`).

## Checks

| Check | Result |
|---|---|
| Replay reward = recorded reward, all 21 packages (nop, oracle, every wrong solution: 81 runs) | pass (`tests/unit/test_runner.py`) |
| Parsing on saved evidence, streaming with a fake Harbor, cancel, file-route safety, scrub | pass (`test_runner.py`, 28 tests) |
| Package view | pass (`test_package_view.py`, 24 tests) |
| Spec interpreter stepper's final answer = the interpreter's, every case of all 14 tasks; tests 1:1 with cases; wrong-solution catches vs. Harbor's saved wrong runs | pass (`test_interp_view.py`, 47 tests) |
| Full suite, run twice (`docs/ui/evidence/suite/`) | unit 657 passed, 1 skipped; research 305 passed, 6 skipped; security 37 passed, 1 skipped; verification 25 passed, 1 xfailed; integration 19 passed, 1 skipped; identical in both runs |
| Packages unchanged | all 21 hash identically to their content in `v1.6-submission`; `git diff v1.6-submission` of `tasks examples contracts evidence lean/certificates` is empty (`docs/ui/evidence/byte-identity.json`). **Caveat:** the `package_sha256` field in `tasks/MANIFEST.json` at v1.6 is stale for all 21 packages (see `RUNNER_BLOCKERS.md` UB1), so "equal to the manifest hash" is false at v1.6 itself; equality to the tag is what is verified |
| Secret scan (`scripts/release/secret_scan.py`) of `docs/ui`, `src/repoforge/ui`, `scripts/ui` | 0 hits. Raw `runs/ui/` (git-ignored) holds home paths inside Harbor's own files; the UI serves them scrubbed (checked on the result and replay APIs) |
| Screenshots | the PNGs were looked at; they show repository-relative paths only. Text OCR scan: not done (UNVERIFIED beyond viewing) |

## Known gaps (kept visible in the UI)

- option-example wrong solutions `m1-flip-precedence-timeout-src` and `m2-flip-precedence-user-src`: Harbor failed 12 and 10 more differential rows than the mutant's spec predicts (the Lean crosscheck lists the same gap). Every other one of the 40 wrong solutions matches exactly.
- Lean covers part of three tasks (count-range, default-context, count-cap) and the declaration cases of two others; those cases show "not certified".
- One earlier oracle run showed a 10 s "building" phase once; the cause was not found and it did not recur.

## Release record, v1.7 (written after the tag; this commit is not in the tagged tree)

| Item | Value |
|---|---|
| Branch | `release/submission` was not a direct ancestor of `ui/package-runner` (two docs-only v1.6 release-record commits came after the `v1.6-submission` tag), so `release/submission` was merged into `ui/package-runner` first (docs only, no conflicts), then `release/submission` was fast-forwarded to it |
| Tag `v1.7-submission` (annotated) | object `d080ee9e`, on commit `94de5f0d`. `v1.6-submission` (`f17e3886`) is unchanged |
| ZIP `dist/repoforge-submission.zip` (`git archive --format=zip --prefix=repoforge/ v1.7-submission`) | 72,191,477 bytes, 15,283 files, SHA-256 `036c9db099808746e406e223de7597e40e88da765aea1c5b8f774889ad4cf842` (`dist/repoforge-submission.zip.sha256`). Built in this worktree's git-ignored `dist/`; the v1.6 ZIP stays in `repoforge-release/dist/` as `repoforge-submission.zip` (not renamed here: that is another worktree) |
| ZIP verification (`scripts/release/verify_zip.py`) | 0 problems (`docs/ui/evidence/v17/zip-verify.json`) |
| Scan of the extracted tree (`docs/ui/evidence/v17/tree-scan.json`) | 0 tokens, 0 secret assignments; 5 tunnel-URL test fixtures in 4 test files and 13 personal-path lines in 4 files, all placeholders (as in v1.6: `someone`, `/home/u`, and the new scrub test's `someone`/`other`) |
| Public commit (`public/main`, local only) | `4f53ab6b`, no parent, tree `e0a4291a` = `v1.7-submission`'s tree; author and committer `gopikamaraj <gopikamaraj@users.noreply.github.com>`. It replaced the local, never-pushed `public/main` (`c463fe84`, v1.6's snapshot), after `git ls-remote origin` showed no ref containing "public" |
| Public tag `submission-v1.7-public` (annotated, local only) | object `948bc1d8`. `submission-v1.6-public` (`c463fe84`) is kept |
| Pushed | **nothing**. Push the v1.7 snapshot as FINAL_REPORT section 9 says, replacing `v1.6` by `v1.7` in the tag name |
| UNVERIFIED | the ZIP's SHA-256 above supersedes v1.6's; the full fresh-clone suite was not re-run for v1.7 (the worktree suite ran twice); PNG screenshots were viewed, not OCR-scanned |
