# Release report: `release/submission` → `v1.0-submission`

Branch `release/submission` (worktree `..\repoforge-release`, `core.autocrlf false` and `core.longpaths true` in this worktree only), created from `research/specgen2` at `a10c1a7`. Release work ran on 30 Nov 2026. Nothing was pushed.

## Summary

- **18 counted tasks plus 5 reference examples ship in `tasks/`.**
  - **23 of 23 were ACCEPTED by Harbor** on this branch: oracle 1, nop 0, every wrong patch 0, oracle repeat 1. The baseline passed click's 2,434 tests every time.
  - **23 of 23 built twice identically.**
- **Lean** fully certifies 11 of the 14 IR-spec tasks and partly certifies the other 3, covering 808 of 877 cases and 34 of 40 mutants.
- **0 model calls** in the release, and **0 manual edits** to generated artefacts.
- **Offline suite:** 841 passed, 0 failed.
- **Clean-machine test:** passed on the final code (`a7d83fe`). In a fresh clone, following the README: the 5-minute Harbor check (oracle reward 1, nop reward 0) and the quickstart (`max-uses` built and validated, **ACCEPTED**, 887 s).
- **Secret scan of the whole history:** no tokens, keys, secret assignments or `.env` files. The scan did find absolute personal paths. As the release rules require, I stopped and asked, and the owner chose to fix forward and keep the history (details below).
- **ZIP:** `dist/repoforge-submission.zip`, built from the tag and verified. It is 78,021,680 bytes, with SHA-256 `b5ad044ec87a642f4aa4656cfa86c0bac5e659be4df6c9a493e2eed977e9bf12`. It holds 12,894 files and nothing failed verification. An archive cannot contain its own hash, so this was recorded in a documents-only commit after the tag.

## Stage 0: branches and merges

The details are in `docs/release/MERGE_NOTES.md`.

**Ancestry.** `research/phase4`, `phase5`, `lean`, `specgen` and `integrate/debugger` are all ancestors. So are all of the LLM-first flow branches: Step 1 to Step 3c.

| Branch | Result |
|---|---|
| `main` | **skipped**: it has 0 commits outside the base |
| `ui/revamp` | **merged** (`8f7ea62`, `--no-ff`, 6 commits). Its results file was committed and its worktree was clean. 3 append-only conflicts, all kept from both sides. |
| `research/wave1` | **skipped**: its `WAVE1_RESULTS.md` was never committed, and its worktree has 28 uncommitted changes |
| `overnight-extras` | not on the Stage 0 list, so not merged |

## Suite results (`pytest -m "not docker and not network"`)

| State | Passed | Failed | Skipped |
|---|---|---|---|
| base `a10c1a7` | 765 | 1 (the Windows stepper socket race) | 1 |
| after the `ui/revamp` merge | 837 | 0 | 1 |
| after Stage 1, 3 runs in a row | 838 / 838 / 838 | 0 / 0 / 0 | 1 |
| after the Stage 2–3 code changes (`f281ee3`) | 841 | 0 | 1 |
| final code (`a7d83fe`) | 841 | 0 | 1 |

The one skip is `tests/security/test_no_secrets.py`, which needs a local `.env`. This worktree has none, and the release rules forbid opening one.

## Stage 1: hygiene

**Line endings.**
- `.gitattributes` sets `* text=auto eol=lf`, plus explicit `eol=lf` for diff, patch, sh, toml, py and lean.
- Binary files are declared binary.
- `drafts/** -text` keeps the recorded drafts byte-exact.
- Check (`git ls-files --eol`): every text file in the index is LF, except one draft that is `-text` on purpose.

**`.gitignore`.** It now also ignores caches (`.hypothesis/`, `.mypy_cache/`, `.ruff_cache/`), `node_modules/`, `/out/` and `*.log.tmp`. No cache, environment folder or `.env` is tracked.

**Dependencies.** `pyproject.toml` declares the runtime dependencies the code imports: `pyyaml`, `libcst`, `hypothesis` and `python-dotenv`.

**Flaky Windows socket tests: fixed.**
- **The fault:** the UI server refused some POSTs (403 or 413) before reading the request body. On Windows that resets the connection (WinError 10053).
- **The server fix:** `src/repoforge/ui/server.py` now reads the bounded body before any refusal.
- **The test fix:** the tests share one helper, `tests/unit/_uiserver.py`. It uses port 0, waits until the server is ready, closes every response, and joins the server thread.
- **Result:** each of the formerly flaky tests passed 20 of 20 isolated runs (`docs/release/evidence/flaky-tests-20x.txt`).
- **Control:** a new large-body test fails 5 of 5 against the old server (`flaky-control-old-server.txt`).

## Stage 2: the set, the rebuild and the drift

**The set** (`tasks/SUBMISSION_SET.md`, `tasks/set.json`, `tasks/MANIFEST.json`):

| Tier | Count |
|---|---|
| Generated, LLM-first flow (Step 3) | 4 |
| Spec-compiled (hand-written IR spec) | 8 |
| Phase 5, advisor | 3 |
| Generated, spec generation round 2 | 3 |
| **Counted** | **18** |
| Reference examples (Step 2, hand-written, not counted) | 5 |

**How tasks were chosen.** The selection walked every accepted contract in the order it was first accepted. A task joins the set if two things hold:
- the current code rebuilds it with no model;
- its strict score S_site is below 0.5 against every task already in the set.

**The result.** The nearest pair within the set scores 0.333.
- **`strip-value` is flagged** as a behavioural duplicate of round 1's Option strip task, which is not shipped. It counts on code sites alone.
- **`option-example`'s wrong patch `m2-flip-precedence-user-src` is labelled** as broader than its spec mutant.

**Excluded (11).**
- **9 strict duplicates:**
  - step3c `format-help-list`;
  - research-ir `conflicts-with`, `duration`, `together-with`, `envvar-default`, `option-hint`;
  - Phase 5 `max-value`, `strip-length`, `argument-lowercase`.
- **2 with model-written references:** `argument-hint` and `argument-envvar-help`. The current code did not rebuild them without a model, at compile budgets of 40 and 200.
  - A model-backed rebuild needs the main checkout's `.env`, which the release rules forbid opening. **This is left to the owner.**

**Old packages removed.** The excluded tasks' old packages, and Step 1's hand-made package, were removed from `tasks/` (`43fd82d`). They remain in history.

**Rebuild and drift** (`docs/release/DRIFT.md`).
- **Contracts:** 15 IR contracts were rebuilt from their specs with no model.
  - The 3 round-2 contracts came out byte-identical.
  - The Phase 5 decision logs no longer answer the current advisor's questions, so those 3 references were rebuilt with the heuristic ranker. `value-pattern`'s reference changed; the other two came out the same.
  - 5 contracts gained the new test helpers (+12/-1 each).
  - `option-example`'s tests were fully regenerated, going from 81 to 87 feature tests.
  - `key-value`, `max-uses` and `option-example` have new wrong-patch sets.
- **Packages:** every package was rebuilt from its contract.
  - The 5 Step 2 packages gained the builder changes made after Step 2: apt version pins (`a257eec`) and a non-root agent user (`ce36f4f`).
  - The 4 LLM-first packages came out identical.
- **No hand edits.**

## Stage 3: validation

Evidence: `evidence/VALIDATION_SUMMARY.md` and `evidence/repeatability.md`.

**Harbor.** Each task was built twice and both builds went through the full Harbor matrix: 270 Harbor runs in all, and 17.1 hours of task time across two queues.
- **The result:** 23 of 23 ACCEPTED and 23 of 23 identical.
- **Where the evidence is:** under `evidence/validation/<task>/`. The oracle and nop verifier logs are copied out under plain names (`oracle-feature-tests.txt`, `nop-feature-tests.txt`, `oracle-reward.txt`, `*-harbor-console.txt` and so on).

**Lean** (`evidence/lean/summary.json`).
- **Coverage:** 14 IR-spec tasks, of which 11 are certified and 3 partial (`count-range`, `default-context`, `count-cap`: they use spec operations the Lean model does not cover).
- **Totals:** 808 of 877 cases and 34 of 40 mutants. The proofs use the standard axioms only.

**Sessions** (`docs/release/evidence/sessions/`).
- **The check:** `sessions verify --no-rerun` on one session per tier found every step captured: 1 of 1, 1 of 1, 9 of 9, 9 of 9 and 9 of 9.
- **Not checked:** whether the steps re-run (see UNVERIFIED).
- **Model calls:** all 142 release sessions record 0.

## Stage 4: documents

- **New:** `README.md` (prerequisites, install, a 5-minute Harbor check, quickstart with measured times, full commands, troubleshooting), `docs/ARCHITECTURE.md`, `DISCLOSURE.md`, `LIMITATIONS.md`, `docs/RESULTS.md` and the final `PITCH_NUMBERS.md`. They match `tasks/SUBMISSION_SET.md`.
- **UI:** the Code Factory key numbers and the brief and stack form texts now read the release set. `docs/site/` was re-exported, and the export's own secret scan came back clean.

## Stage 5: release checks

### Clean-machine test

`scripts/release/clean_machine.sh` clones the branch into an empty temporary folder, then follows the README word for word:
- a fresh venv;
- `pip install -e ".[dev]"`;
- the 5-minute check;
- the quickstart.

It runs with Lean off and no Ollama. Its log is redacted.

| Run | Commit | Result |
|---|---|---|
| 1 | `f4fe467` | **failed at checkout:** `Filename too long`. Evidence paths reach 187 characters inside the repo, which is too long for a Windows clone in a temporary folder. **Fixed:** the README now clones with `-c core.longpaths=true`. Log: `clean-machine-run1-failed.txt` |
| 2 | `c341fb9` | **passed.** Install 155 s; build 73 s; validate 944 s; **ACCEPTED**. Log: `clean-machine-run2.txt` |
| 3 | `3a7646f` | **passed.** 5-minute check 144 s + 129 s (oracle 1 with 58/58 feature tests; nop 0); install 159 s; build 109 s; validate 894 s; **ACCEPTED**. Log: `clean-machine-run3.txt`. The README times come from this run. |
| 4 | `a7d83fe` (final code; later commits change only documents and evidence) | **passed.** 5-minute check 125 s + 114 s (oracle 1, nop 0); install 186 s; build 64 s; validate 823 s; **ACCEPTED**; whole test 1336 s. Log: `clean-machine-run4.txt` |

All runs used the release machine's Docker host, so images and layers were cached. A fresh Docker host's first build was not measured.

### Secret scan (`scripts/release/secret_scan.py`)

**History** (`release/submission` at `a7d83fe`, every commit; `docs/release/evidence/secret-scan/history-scan-final.json`; the first scan, at `285dca2`, is `history-scan.json`):

| Category | Hits |
|---|---|
| Tokens: GitHub, OpenAI, Anthropic, Google, Slack, AWS, Hugging Face, Stripe, npm, JWT, private keys | **0** |
| `.env`-style secret assignments | **0** |
| Committed `.env` files | **0** |
| Tunnel URLs | 5, all test fixtures in 4 test files |
| Absolute personal paths | 1,405, in 517 files and 62 commits: evidence logs, build records, session captures. The first scan found 1,315 in 57 commits; the rest come from release commits made before the portable-path fixes, including a clean-machine log committed mid-run before its redaction (`a152d6b`). |

**What I did about the paths.** I stopped and reported them, as the release rules require. **The owner chose "fix forward, keep history":**
- new records are repo-relative;
- the release's own records were made portable, with the changes listed in `DISCLOSURE.md`;
- history and earlier branches' evidence keep their paths.

**Tree** (the extracted ZIP; `docs/release/evidence/secret-scan/zip-tree-scan.json`):
- **0 tokens, 0 secret assignments, 0 `.env` files.**
- 5 tunnel URLs, all test fixtures.
- Personal paths in 383 files, all from earlier branches' evidence:
  - `docs/research/` 326;
  - `docs/evidence/` 40;
  - `docs/debugger/` 13;
  - `drafts/dev/` 3;
  - one test fixture whose user name is the placeholder `someone`.
- None in `tasks/`, `evidence/`, `docs/release/`, `docs/site/`, `src/` or `scripts/`.
- Text files only: the binary Harbor run archives were not scanned.

### Tag and ZIP

- **Tag:** `v1.0-submission` (annotated) on `8addd6b`. The branch head is one later commit, which adds only this ZIP record (`zip-verify.json`, `zip-tree-scan.json` and this report). It differs from the tested code commit `a7d83fe` only in five release documents and evidence files (`git diff --stat a7d83fe v1.0-submission`).
- **ZIP:** `dist/repoforge-submission.zip`, made with `git archive --format=zip --prefix=repoforge/ v1.0-submission`.
  - 78,021,680 bytes (74.4 MB), with SHA-256 `b5ad044ec87a642f4aa4656cfa86c0bac5e659be4df6c9a493e2eed977e9bf12`. The hash is also in `dist/repoforge-submission.zip.sha256`.
  - 12,894 files, 221 MB uncompressed. The largest file is the 10.3 MB debugger tour video; no file is over 50 MB.
- **Verification** (`scripts/release/verify_zip.py`, `docs/release/evidence/zip-verify.json`): **0 problems.** The script checked that:
  - every CRC is correct;
  - the file list equals `git ls-tree -r v1.0-submission`;
  - every file's bytes match `git archive`;
  - there are no cache or environment folders and no `.env` file.
- **Clones:** on Windows, extract with a tool that supports long paths (7-Zip, `tar -xf`), or into a short folder. Evidence paths reach 187 characters inside the archive.

## UNVERIFIED (not run, or run only in part)

- **`sessions verify` re-runs.** Only capture was checked (`--no-rerun`), because Docker was busy with validation.
- **First run on a fresh Docker host.** Every clean-machine run reused the release host's image cache.
- **Linux and macOS.** Everything was run on Windows 11 with Docker Desktop.
- **Lean cross-check for the round-2 tasks.** `lean certify` certified them (see above), but the separate cross-check run in earlier phases was not repeated in the release.
- **The live UI in a clone without the research branches.** Some research-page metrics read `research/phase5` with `git show`. The static export in `docs/site/` has them baked in, but a public clone of this branch alone shows "not in this clone" for those metrics.
- **Wave 1 (agent runs against the tasks).** It is not merged, and none of its numbers are claimed.

## Incidents

**Concurrent duplicate runs.**
- **What happened:** while I worked on another task, my resume commands for the validation queue were also run from the owner's terminal. The duplicate run of `metavar-ellipsis` removed the first run's evidence.
- **What I did:** I deleted that task's evidence and result row and re-ran it alone; it was ACCEPTED and identical. Every other task's evidence was then checked: each run folder named in the results exists, and there are no stray folders.

**Images removed mid-run.**
- **What happened:** the first validation run crashed when Harbor's cleanup removed an image before its file tree was exported.
- **What I did:** `validate_set.py` now inspects each image right after its build, and rebuilds if the image has gone (`f46d8cb`).

**Phase 5 log replay.** The log-replay ranker raised `LogMiss`, because the candidate lists changed in SG2-D1. The fallback was the heuristic ranker, as recorded in `DRIFT.md`.

**Queue overlap.** Queue 1's task list also contained the three round-2 tasks, which queue 2 validated. I stopped queue 1 after `value-pattern` (TaskStop), and confirmed that no queue-1 process or container remained and that the round-2 evidence was untouched.

**Windows path length.** See clean-machine run 1.

## Personal paths: what stays

**Clean.** These shipped files contain no absolute home path:
- the packages (`tasks/`);
- the release records (`evidence/`, `docs/release/`);
- the UI export (`docs/site/`);
- `src/` and `scripts/`.

**Still contain paths:**
- **Git history.** 1,405 path hits, as listed above.
- **Earlier branches' evidence**, 382 files in the shipped tree: `docs/research/` 326, `docs/evidence/` 40, `docs/debugger/` 13 and `drafts/` 3. One test file also holds a fixture path.
- **The Harbor run archives** (`evidence/validation/**/runs/*.tar.gz`). These are binary and were not rewritten.

**The owner's option.** If the public repository must not show them, publish a squashed copy of the tag (see the to-do list).

## Owner's to-do

1. **Push** (I did not push):
   ```bash
   git push origin release/submission
   git push origin v1.0-submission
   ```
   **Optional:** a single-commit public branch without the older history and its paths:
   ```bash
   git switch --orphan submission-public && git checkout v1.0-submission -- . && git commit -m "RepoForge v1.0 submission"
   git push origin submission-public
   ```
2. **Make the GitHub repository public.** Then check, logged out, that the README, `tasks/` and `evidence/` open. Set the default branch to the release branch or tag.
3. **Demo video:** record it, upload it, and paste the link. The 5-minute check and the UI (`repoforge ui`, or `docs/site/index.html`) make a short walkthrough.
4. **Deck PDF:** export the 11-slide IDEA SUBMISSION deck to PDF (5 MB or less). Use the numbers in `PITCH_NUMBERS.md`.
5. **Upload the ZIP**, `dist/repoforge-submission.zip`, where the sheet asks for it. Check its SHA-256 against `dist/repoforge-submission.zip.sha256`.
6. **Your decisions:**
   - allow or skip a model-backed rebuild of `argument-hint` and `argument-envvar-help` (it needs `.env`);
   - merge Wave 1 once its results are committed;
   - publish the full or the squashed history.
7. **Clean up** the leftover temporary folders under `%TEMP%`: `release-val-*` and `repoforge-clean-*`. They hold clean clones and validation scratch.
8. **Form texts** (each under 1024 characters; also on the UI's Submission tab):

**Prototype brief** (916 characters):

> RepoForge is a reusable factory that turns a pinned commit of a real repository (pallets/click 8.5.1) into validated Harbor v0.25 feature tasks. A feature is written once as a typed spec. Code then derives what decides correctness: an interpreter computes the expected outcomes, tests and plausible wrong patches (spec mutants) are generated from it, Lean 4 certifies them, and the reference patch comes from a code ladder (bindings, search, then a model that may only choose among code-listed edits). Model-drafted contracts pass the same gate. Only Harbor evidence accepts a task: click's 2,434 tests pass at baseline, oracle reward 1, nop 0, every wrong patch 0, oracle repeat 1. Release: 18 counted tasks plus 5 reference examples, 23 of 23 ACCEPTED, 23 of 23 built twice identically, and 14 of 18 counted references contain no model-written code. Variation is measured with a strict duplicate gate, not claimed.

**Technology stack** (855 characters):

> Python 3.12 (Typer CLI, Pydantic). Harbor 0.25.0 for task packaging and validation; Docker for sandboxed builds and runs; pytest and JUnit for test evidence. A typed feature spec (IR) with a spec interpreter that decides the expected outcomes; Hypothesis for interpreter laws; libcst for code edits at AST anchors; enumerative search and a bundle advisor for reference patches. Lean 4 (v4.36.0, core only) certifies expected outcomes and mutants. Local models through Ollama (gemma4:26b) only choose ids from code-made lists, with JSON-schema answers and a decision log that replays without the model; Step 3 drafting also used Gemini and claude-cli. Captured sessions with a step debugger. UI: a standard-library HTTP server with plain HTML, CSS and JavaScript (no CDN, no build step) and a static export. Google Stitch was used only as a dev design tool and is not shipped.
