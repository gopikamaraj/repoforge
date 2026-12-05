# Final merge report: `v1.0-submission` → `v1.1-submission`

> **v1.6 (3 Dec 2026) is the current submission** (Track 1 compliance: 18 click tasks, the guide's package format and reward). Sections 1-8 and 10 record earlier releases as they were; **section 9 is the single current instruction** and **section 11 records v1.6**.

Branch `release/submission`, from `acc4fdc` (v1.0's head) to tag **`v1.1-submission` at `1adea3d`**, run on 1 Dec 2026 from `final-merge-prompt.txt`.
- **Decisions:** `FINAL_DECISIONS.md` (FM-D1..FM-D8).
- **Blockers:** `FINAL_BLOCKERS.md` (FB1, FB2, both open).
- **Progress log:** `FINAL_PROGRESS.md`.
- **Evidence:** `docs/release/evidence/final/`.
- **Remote:** nothing was pushed.

## 1. What changed between v1.0 and v1.1

**Research merged.** v1.1 adds the world context engine and tier promotion (`research/promote`, which contains `research/world`). Neither changes how any existing flow behaves, and neither adds a task: the engine mapped 0 gaps, and promotion's Gate A failed.

**Every package has a tier.** It is computed from provenance. The 18 counted tasks are **8 deterministic, 6 hybrid and 4 model-led**, plus **5 reference** examples. The old label is kept as `origin`.

**A secret-echo policy closes one leak.** A parameter whose name suggests a secret never has its value rendered in a message, help text or example. The policy is enforced in the spec lint, the specgen template filter and the instruction renderer. It removed the one echo the release shipped:
- **The leak:** the Path task's `'!!!' does not match the required pattern.` for `--token`.
- **The fix:** the task was regenerated from its decision log, with that one choice re-made by the heuristic ranker.
- **The checks:** Lean re-certified it and Harbor ACCEPTED it again.

**Everything else was re-checked.**
- **Packages:** all 23 were rebuilt with the merged code, and 22 are byte-identical to v1.0. The 23rd is the regenerated Path task.
- **Lean:** re-certified, and a clean `lake build` passes.
- **Promotion:** its FAIL verdict reproduces.
- **Suite:** 901 tests pass, 0 fail.
- **Paths:** home-directory paths were redacted in every tracked text file under `docs/` and `evidence/`.
- **Documents:** they now name the method (**intent compilation**) and describe the tiers, the engine, promotion and the guardrails.

**Two checks were cut short.** Both were stopped by Claude Code for low machine memory and are UNVERIFIED: the Path task's second build's Harbor matrix (FB1), and the clean-machine test's quickstart validation (FB2).

## 2. The merge

- **The command:** `git merge --no-ff research/promote` gave `8e30ead`. Its 195 incoming files are all additions; no existing line was removed.
- **The conflicts:** all three were append-only, and both sides were kept, release first (`docs/release/MERGE_NOTES.md`):

| File | Resolution |
|---|---|
| `.gitignore` | the release's hygiene block, then the world engine's `world/cache/` |
| `ARCHITECTURE_DECISIONS.md` | ADR-UI-1, then ADR-R9 and ADR-R10 |
| `PITCH_NUMBERS.md` | the release's numbers unchanged; the world and promotion sections moved under "Research results (not counted tasks)" |
| `src/repoforge/cli.py` | merged automatically: adds the `world` and `promote` command groups and the opt-in `factory generate --from-world` |

- **The CLI:** `repoforge --help` lists all 14 command groups. Every `world` and `promote` subcommand's `--help` exits 0 (`01-cli-help.txt`).
- **Suite after the merge:** 875 passed, 0 failed, 1 skipped (`01-suite-after-merge.txt`).

## 3. The token-echo fix

**The scan** (`02-secret-echo-scan.md`) covered all 23 shipped tasks: instructions, specs, tests, reference patches and example outputs.
- **Before:** 1 task echoed, the Path task.
- **After:** 0.

**Every hit, before and after:**

| Where | Before (v1.0) | After (v1.1) |
|---|---|---|
| Spec (`token_pattern_msg`) | `{value} does not match the required pattern.`, field `value = raw.repr` | `the value does not match the required pattern.`, no fields |
| Instruction example | `Error: Invalid value for '--token': '!!!' does not match the required pattern.` | `Error: Invalid value for '--token': the value does not match the required pattern.` |
| Test `test_token_pattern_mismatch_c017` | expects the echoed value | expects the redacted message |
| Reference and 4 wrong patches | `self.fail('{value} does not match …'.format(value=repr(value)), …)` | `self.fail('the value does not match the required pattern.', …)` |

**How it was regenerated** (FM-D2; `docs/release/DRIFT.md`, "Policy fix"):
- **The re-made choice:** the template filter replaced the two echoing pattern templates with redacted variants. The spec's decision log was replayed, and only `template2` changed; the heuristic ranker re-made it (0 model calls).
- **Replay:** the new log sits next to the original and replays byte for byte.
- **The contract:** rebuilt through the full pipeline: reference by the bundle rung (15 compiles), the same 4 wrong patches, and 8 spec mutants (v1.0 had 9; the one that altered the removed `{value}` field is gone).
- **Duplicate scores:** unchanged (`nearest.json` is byte-identical).
- **Lean:** **certified, 61/61 cases, 4/4 mutants**, standard axioms only (`02-lean-certify-path.txt`).

**The full Harbor matrix** (build 1, `evidence/validation/trim-value-min-size-value-regex/`): **ACCEPTED**.

| Run | Reward | Feature tests | Regression |
|---|---|---|---|
| baseline (pin, no patch) | — | — | 2,434 passed |
| oracle | 1 | 61/61 | 2,434 / 0 |
| nop | 0 | 4/61 | 2,434 / 0 |
| wrong m2-shift-boundary-token-length-min-min | 0 | 59/61 | 2,434 / 0 |
| wrong m3-drop-validate-token-length-min | 0 | 58/61 | 2,434 / 0 |
| wrong m5-drop-transform-token-strip | 0 | 58/61 | 2,434 / 0 |
| wrong m6-alter-transform-token-strip | 0 | 58/61 | 2,434 / 0 |
| oracle repeat | 1 | 61/61 | 2,434 / 0 |

**Build twice:**
- **Checked:** build 2's 14 package files and its build record equal build 1's.
- **UNVERIFIED (FB1):** build 2's Harbor matrix (3 of 7 runs had finished) and the image-tree comparison.

## 4. Tiers

**The rule** (written into `tasks/SUBMISSION_SET.md`, computed by `scripts/release/tiers.py`):
- **deterministic:** an IR spec, and every artefact made by code or search; any model choice replays byte for byte.
- **hybrid:** IR spec and code tests, but the reference or wrong patches come from the advisor or writer rung, or a model choice that does not replay.
- **model-led:** no IR spec.
- **reference:** hand-written, not counted.

A hand-written spec is the input, not a produced artefact (FM-D4).

| Tier | Counted | Packages |
|---|---|---|
| deterministic | 8 | 8 |
| hybrid | 6 | 6 |
| model-led | 4 | 4 |
| reference | 0 | 5 |
| **total** | **18** | **23** |

| Task | Tier | Origin | Rebuilt with the merged code |
|---|---|---|---|
| conflicts-with | reference | reference example | identical |
| duration | reference | reference example | identical |
| envvar-error-hint | reference | reference example | identical |
| invoke-parameter-source | reference | reference example | identical |
| metavar-ellipsis | reference | reference example | identical |
| format-test-result | model-led | LLM-first flow | identical |
| missing-prerequisite-error | model-led | LLM-first flow | identical |
| pass-meta-key-factory | model-led | LLM-first flow | identical |
| format-help-list | model-led | LLM-first flow | identical |
| all-or-none | deterministic | spec-compiled | identical |
| max-uses | deterministic | spec-compiled | identical |
| key-value | deterministic | spec-compiled | identical |
| env-presence | deterministic | spec-compiled | identical |
| envvar-first | deterministic | spec-compiled | identical |
| option-example | deterministic | spec-compiled | identical |
| count-range | deterministic | spec-compiled | identical |
| default-context | deterministic | spec-compiled | identical |
| variadic-min | hybrid | Phase 5 (advisor) | identical |
| count-cap | hybrid | Phase 5 (advisor) | identical |
| value-pattern | hybrid | Phase 5 (advisor) | identical |
| trim-value-min-size-value-regex | hybrid | specgen round 2 | **changed** (policy fix; identical to its re-validated v1.1 package) |
| trim-whitespace | hybrid | specgen round 2 | identical |
| strip-value | hybrid | specgen round 2 | identical |

The 6 hybrid tasks are hybrid because their references and wrong patches come from the advisor's bundle rung. The round-2 specs' model choices replay byte for byte.

## 5. Rebuild comparison

**Method:** `scripts/release/rebuild_compare.py` (`04-rebuild-compare.json`). Every package was rebuilt from its contract with the merged code (`repoforge task build`, Docker calibration, 883 s in all). It was compared by package tree hash with the Stage 0 baseline (`00-manifest-baseline.json`), and with the shipped package minus volatile build fields.

| | Count |
|---|---|
| identical to the shipped package | **23 of 23** |
| identical to the Stage 0 (v1.0) baseline | **22 of 23** |
| changed | 1: `trim-value-min-size-value-regex`. Reason: the policy fix (Section 3); it is identical to its re-validated package |

The 22 identical packages keep their v1.0 Harbor evidence. No package needed a new matrix for any other reason.

**Lean** (`04-lean-certify.txt`, `04-lake-build-clean.txt`):
- `repoforge lean certify` on all 14 IR tasks: every one exits 0. The result is 11 certified and 3 partial, 808/877 cases and 34/40 mutants, as in v1.0.
- `lake clean && lake build`: 82 jobs, 57 s. The merged Wrap and Policy law modules and both executables also build.

**Promotion** (`04-promote-calibrate.txt`): `repoforge promote calibrate --group g:text-layout:call` reproduces **VERDICT FAIL** with exit 1 in about 2 s.

## 6. Suite, clean machine, secret scans, ZIP

**Offline suite** (`pytest -m "not docker and not network"`):

| Run | Commit | Passed | Failed | Skipped | Time | Evidence |
|---|---|---|---|---|---|---|
| after the merge | `8e30ead` | 875 | 0 | 1 | 10 min 37 s | `01-suite-after-merge.txt` |
| Stage 4.5, run 1 | `48cffd7` | 901 | 0 | 1 | 8 min 10 s | `04-suite-run1.txt` |
| Stage 4.5, run 2 (in a row) | `48cffd7` | 901 | 0 | 1 | 5 min 1 s | `04-suite-run2.txt` |
| before the tag | `a18d98f` | 901 | 0 | 1 | 8 min 46 s | `06-suite-pre-tag.txt` |

The one skip in every run is `tests/security/test_no_secrets.py`, which needs a local `.env`. None of the runs failed for a missing click checkout: this worktree has `workspace/click-pin`.

**Clean-machine test** (offline variant, FM-D7; `06-clean-machine.txt`). It ran on a fresh local clone of `release/submission` at `2415617`, running the clone's own code; the README's 5-minute check and quickstart were run word for word.

| Step | Result | Time |
|---|---|---|
| clone, code check, `--help`, harbor, docker, click clone and pin | all exit 0 | 19 s |
| 5-minute check: oracle | **reward 1** (58/58 feature tests, 2,434 regression) | 81 s |
| 5-minute check: nop | **reward 0** (3/58 feature tests, regression passes) | 72 s |
| quickstart build (`max-uses`) | exit 0 | 40 s |
| quickstart validate | **cut off** after 388 s (exit 3, the UNVERIFIED code) when Claude Code stopped the run for low memory (FB2) | — |

The temporary folder was deleted. `pip install` was not tested, because of the no-web-access rule (FM-D7).

**Secret scans** (`scripts/release/secret_scan.py`):

| Scope | Tokens, keys | `.env` assignments | `.env` files | Tunnel URLs | Absolute home paths |
|---|---|---|---|---|---|
| New commits since `acc4fdc` up to the tag (`06-secret-scan-new-commits.json`) | 0 | 0 | 0 | 0 | 88 lines, all in the merged research commits (world and promote evidence); none in a final-merge commit before the tag; the tree copies are redacted |
| Tracked tree before the last redaction pass (`06-secret-scan-tree.json`) | 0 | 0 | 0 | 5, test fixtures in 4 test files | 29 in 5 files; that led to redaction passes 2 and 3 |
| Extracted v1.1 ZIP (`06-zip-tree-scan.json`) | **0** | **0** | **0** | 5, test fixtures in 4 files (listed) | **8 hits in 4 files**: 3 under `drafts/dev/` (outside the `docs/` and `evidence/` scope), and the test fixture with placeholder user `someone`. v1.0's ZIP had 874 hits in 383 files |

**Redaction** (`04-redaction.md`):
- 954 home-directory prefixes became `<HOME>` in 385 files.
- 89 `pytest-of-<name>` segments became `pytest-of-<USER>` in 2 files (FM-D8).
- Binary files and Harbor archives are unchanged.
- Disclosed in `DISCLOSURE.md`.

**Incident, after the tag.**
- **What happened:** commit `d00c32d` stored the ZIP scan record with the temporary extraction folder's absolute path, which names the home folder.
- **The fix:** `983cccb` fixed it forward. The history keeps it, as the owner chose for v1.0.
- **What is unaffected:** the tag and the ZIP were built before it and do not contain it.

**ZIP** (`dist/repoforge-submission.zip`, from `git archive --format=zip --prefix=repoforge/ v1.1-submission`; `06-zip-verify.json`):

| | v1.0 | v1.1 |
|---|---|---|
| bytes | 78,021,680 | **79,770,302** |
| files | 12,894 | **13,161** |
| uncompressed | 221 MB | 236 MB (235,909,134 bytes) |
| SHA-256 | `b5ad044e…77e9bf12` | **`8fffb6cef2f3bc6099f3c4fea2ca37f244ac9c701bb2df10028ca53cd6ef3318`** (also in `dist/repoforge-submission.zip.sha256`) |
| verification problems | 0 | **0** (CRCs, file list equals `git ls-tree`, bytes equal `git archive`, no cache or `.env`) |

The v1.0 ZIP is kept as `dist/repoforge-submission-v1.0.zip`. `dist/` is git-ignored.

**Tags.**
- `v1.0-submission` is unchanged: tag object `13651f1` on `8addd6b`.
- `v1.1-submission` is annotated, on `1adea3d`.
- The commits after the tag change only records: the ZIP verification and scan, this report, the progress file and `FINAL_DONE`.

## 7. UNVERIFIED

> **v1.2 (1 Dec 2026): the shipped summaries carry the FB1 result.** At the owner's request, the Path task's rows were changed from UNVERIFIED to FB1's results, with links to the evidence (`docs/release/evidence/final/fb1-build2-validation/…/validation.json`, `fb1-image-compare.json`):
> - `evidence/VALIDATION_SUMMARY.md`: build twice "identical (FB1 …)"; with the owner's agreement, its header count also goes from "22 of 23" to "**23 of 23 built twice identically**", because the UI's `release.identical` metric reads that line.
> - `evidence/repeatability.md`: env image identical (9,654 entries), verifier image identical (9,480), Harbor same.
>
> Nothing else in those files changed, and no code, task, spec or test changed. The v1.2 tag, the ZIP and the push options are recorded after the tag, in section 9 (an archive cannot contain its own hash).
>
> **Update, 1 Dec 2026, 13:06 IST: FB1 and FB2 are resolved** (`FINAL_BLOCKERS.md`). After the owner freed RAM, the runs did not pause.
> - **FB1:** build 2's full Harbor matrix is **ACCEPTED** with all 7 runs, each with the same reward and test counts as build 1. Two fresh builds' env and verifier image trees are **identical** (9,654 and 9,480 entries), and their package files equal the shipped package. The Path task's build twice is therefore verified: package files, build records, images and Harbor.
> - **FB2:** the offline clean-machine test passed. The 5-minute check gave oracle reward 1 (58/58) and nop reward 0. The quickstart's validate gave **ACCEPTED** in 499 s; quickstart 536 s, whole test 709 s.
> - **No shipped file changed:** no code, task, tag or ZIP. `evidence/VALIDATION_SUMMARY.md` (inside the tag) still reads 22 of 23 identical, with the Path row UNVERIFIED; the records here supersede that for the Path task.
>
> **Update, 1 Dec 2026, 12:33 IST.** A second attempt at FB1, on the owner's request with a 2 GB free-RAM rule, ran build 2's oracle (reward 1, 61/61) and then paused: available RAM fell to 0.81 GB during the run. FB2 was not started. Both remain open; details and every run so far are in `FINAL_BLOCKERS.md`. No code, task, tag or ZIP changed.

- ~~**The Path task's build twice (FB1)**~~: resolved; see the update above.
- ~~**The clean-machine quickstart validation (FB2)**~~: resolved (ACCEPTED, 536 s quickstart); see the update above.
- **`pip install -e ".[dev]"` on v1.1:** not run, because of no web access (FM-D7). `pyproject.toml` is unchanged since v1.0's passing clean-machine run 4.
- **Click's world-engine gap stage no longer replays** (`NotInLog`). Its prompts include click's contracts, which the release changed. Zod's and the blind repository's gaps replay byte for byte, and so do click's inventory and fit (`05-world-replay.txt`).
- **Carried over from v1.0:**
  - `sessions verify` re-runs;
  - a fresh Docker host;
  - Linux and macOS;
  - the Lean cross-check for round 2;
  - the live UI without the research branches.
- **Wave 1:** not merged.

## 8. The owner's to-do

> **Superseded (v1.1).** The hash `8fffb6ce...` and the push commands in this section are v1.1's and must not be used: they would publish the full history, the removed Harbor archives and older pictures. Item 1's checks were finished in later releases. Use section 9 for the push and the ZIP check; items 5 onwards (video, deck, form) still apply.

1. **Finish the two interrupted checks** when the machine has memory to spare (optional; about 45 min, Docker):
   ```bash
   python scripts/release/validate_set.py docs/release/evidence/final/02-validate-plan.json evidence/validation/results-policy-fix.json trim-value-min-size-value-regex
   python scripts/release/validation_summary.py && python scripts/release/submission_set.py && python scripts/release/manifest.py tasks/set.json tasks/MANIFEST.json
   bash scripts/release/clean_machine.sh . release/submission docs/release/evidence/final/06-clean-machine-full.txt   # full test, uses GitHub and PyPI
   ```
   If either changes a shipped file, re-tag is your decision. `v1.1-submission` should then be replaced by a new tag (for example `v1.1.1-submission`), not moved.
2. **Push** the branch and both tags to the public repository (I did not push):
   ```bash
   git push origin release/submission
   git push origin v1.0-submission v1.1-submission
   ```
   **Optional:** a single-commit public branch without the older history and its paths:
   ```bash
   git switch --orphan submission-public && git checkout v1.1-submission -- . && git commit -m "RepoForge v1.1 submission"
   git push origin submission-public
   ```
3. **Make the repository public.** Then, logged out, check that `README.md`, `tasks/`, `evidence/` and `docs/site/index.html` open.
4. **Upload the ZIP**, `dist/repoforge-submission.zip`. Check it first: `sha256sum dist/repoforge-submission.zip` must equal `8fffb6cef2f3bc6099f3c4fea2ca37f244ac9c701bb2df10028ca53cd6ef3318` (v1.1's ZIP, superseded: use the hash in section 9).
5. **Record the demo video from this branch.** Suggested path:
   - the 5-minute check (README);
   - `repoforge ui` (or `docs/site/index.html`);
   - `repoforge promote status` and `repoforge promote calibrate --group g:text-layout:call`, about 3 s and 2 s;
   - `repoforge world gaps --target zod --mode replay`, about 3 s;
   - the Path task's before and after (`docs/release/DRIFT.md`, policy fix).
6. **Export the deck PDF** (5 MB or less) using `PITCH_NUMBERS.md`. The tier table and the name "intent compilation" are new.
7. **Clean up** temporary folders under `%TEMP%`: `release-val-*` (including this run's `release-val-5irpkyg3`) and `repoforge-clean-*`.
8. **Fill in the form.** Both texts below are **drafts for you to rewrite**; each is under 1,024 characters.

**Prototype brief (draft, 940 characters):**

> RepoForge is a reusable factory that turns a pinned commit of a real repository (pallets/click 8.5.1) into validated Harbor v0.25 feature tasks. Its method is intent compilation: a feature is written once as a typed spec, and code compiles it into the instruction, the tests (expected outcomes from an interpreter), plausible wrong solutions (spec mutants) and the reference code; Lean 4 certifies the outcomes and mutants. Models may draft or choose among code-listed options, but only Harbor evidence accepts a task: click's 2,434 tests pass at baseline, oracle reward 1, nop 0, every wrong patch 0, oracle repeat 1. Release v1.1: 18 counted tasks (8 deterministic, 6 hybrid, 4 model-led, by a provenance rule) plus 5 reference examples, 23 of 23 ACCEPTED. A secret-echo policy now stops generated messages from printing token-like values. Research tracks (a world context engine, tier promotion) are reported with their negative results.

**Technology stack (draft, 902 characters):**

> Python 3.12 (Typer CLI, Pydantic). Harbor 0.25.0 for task packaging and validation; Docker for sandboxed builds and runs; pytest and JUnit for test evidence. A typed feature spec (IR) with a spec interpreter that decides the expected outcomes; Hypothesis for interpreter and operation laws; libcst for code edits at AST anchors; enumerative search and a bundle advisor for reference patches. Lean 4 (v4.36.0, core only) certifies expected outcomes, mutants and policy invariants. Local models through Ollama (gemma4:26b, gemma4:31b) only choose ids from code-made lists or draft checked structures, with JSON-schema answers and decision logs that replay without the model; Step 3 drafting also used Gemini and claude-cli. Captured sessions with a step debugger. UI: a standard-library HTTP server with plain HTML, CSS and JavaScript and a static export. Google Stitch was used only as a dev design tool and is not shipped.

## 9. How to publish v1.8.2 (the single current instruction)

**This step pushes nothing by itself.** The public snapshot is **one commit with no parent**, authored as `gopikamaraj <gopikamaraj@users.noreply.github.com>`: the tree of `v1.8.2-submission` without `evidence/**/*.tar.gz` (raw Harbor run archives hold local paths). It replaces the v1.8 instruction and its snapshot `5a64188c`, which contain those archives: **do not push `submission-v1.8-public` or any earlier public tag.**

The snapshot is built only after `git ls-remote <public>` shows that the repository is empty or absent. If it has commits, they hold the old archives: recreate the repository first. `docs/release/v182/V182_REPORT.md` says whether the snapshot has been built, with the ZIP's hash.

```bash
# From repoforge-release; <public> = https://github.com/gopikamaraj/repoforge (new and empty). Not origin.
git ls-remote <public>                        # must print nothing
git push <public> refs/heads/public/main:refs/heads/main
git push <public> refs/tags/submission-v1.8.2-public
```

The ZIP is `dist/repoforge-submission.zip`; its hash is in that report and in `dist/repoforge-submission.zip.sha256`. **Never** use `--tags`, `--follow-tags`, `--mirror` or `--force`, and never push `research/*`, `fixes/fresh-clone`, `release/submission`, any `v1.x-submission` tag or `origin`. Then make the repository public and, logged out, check that `README.md`, `tasks/`, `evidence/` and `docs/TECHNICAL_EXPLANATION.md` open. A root `LICENSE` file was not added (the owner decides); task materials are BSD-3-Clause in each `task.toml`.

### Earlier releases v1.2 and v1.3 (history, superseded by v1.5)

> **v1.3 (1 Dec 2026) replaces v1.2 as the submission.** The v1.2 record below is kept as it was, except option B and the note after it, which now describe v1.3.
>
> - **Change:** 7 lines in 4 files were redacted (`evidence/final/04-redaction.md`, `DISCLOSURE.md`). The v1.2 tree had a fifth real home-path line under `drafts/dev/`, in deeper escaping that the v1.2 scan did not report. No code, task package under `tasks/`, spec or test changed; one of the redacted files is a build record inside a draft run's `package/` folder, changed at the owner's request.
> - **Tag `v1.3-submission`** (annotated) is on **`90bb414`**.
> - **Offline suite on `90bb414`:** **901 passed, 0 failed, 1 skipped** (the known `.env` skip), 15 min 36 s (`evidence/final/v13-suite.txt`).
> - **ZIP to upload,** `dist/repoforge-submission.zip` (`git archive --format=zip --prefix=repoforge/ v1.3-submission`): **80,048,894 bytes**, 13,189 files, SHA-256 **`911d9c493f5b751758b8d50fd2e807d3c5fb94cd4681b23c8e288d29c26cda40`**; `verify_zip.py` 0 problems (`v13-zip-verify.json`). The v1.2 ZIP is kept as `dist/repoforge-submission-v1.2.zip`, with its `.sha256`.
> - **Secret scan of the extracted tree** (`v13-zip-tree-scan.json`; all 13,189 files read, long paths included): 0 tokens or keys, 0 secret assignments, 0 `.env` files; the same 5 tunnel-URL test fixtures; 6 personal-path hits in 3 files, all placeholders (`/home/u`, `C:\Users\someone`, `C:/Users/a`) in this report, one `drafts/dev/` file and `tests/unit/test_ui_product.py`.
> - **A wider check of the same tree** for the owner's account name, in the raw bytes of every file, found only the Windows short name in a comment in `src/repoforge/stepper/capture.py`. It does not unpack archives: the Harbor run archives still contain the name (2,202 files inside 367 archives, counted on the tracked files). The copy of `04-redaction.md` in the tag and ZIP says "2,202 lines"; the unit there is wrong, and it is corrected on this branch after the tag.
> - **Public branch:** the unpushed `public/main` (`3c7eee5`) and tag `submission-v1.2-public` were deleted with the owner's approval, after `git ls-remote origin` showed neither. `public/main` is now **`30b1d1c`**, "RepoForge submission (v1.3)", with no parent; its tree `a119ec2` is identical to `v1.3-submission^{tree}`. Tag **`submission-v1.3-public`** (annotated) points at it. Its scan (`v13-public-commit-scan.json`) gives the same 11 hits as the ZIP tree. The temporary worktree was removed.
> - **Option A** below does not list the new tag; add `refs/tags/v1.3-submission` if you choose it.

**Tag `v1.2-submission`** (annotated) is on **`7d73300`**. Since v1.1 it changes only records:
- the Path task's build-twice rows carry FB1's result;
- the validation summary reads 23 of 23 built twice identically;
- this report's notes.

No code, task, spec or test changed. The earlier tags are unchanged: `v1.1-submission` on `1adea3d`, `v1.0-submission` on `8addd6b`.

**Offline suite on `7d73300`:** **901 passed, 0 failed, 1 skipped** (the known `.env` skip), 7 min 41 s (`docs/release/evidence/final/v12-suite.txt`). A first attempt hit my 10-minute command limit at 37% and was discarded, not counted.

**ZIP**, `dist/repoforge-submission.zip`. It was built as before (`git archive --format=zip --prefix=repoforge/ v1.2-submission`); the v1.1 ZIP is kept as `dist/repoforge-submission-v1.1.zip`, with its `.sha256`.

| | v1.1 | **v1.2** |
|---|---|---|
| bytes | 79,770,302 | **80,043,825** |
| files | 13,161 | **13,185** |
| SHA-256 | `8fffb6ce…6ef3318` | **`af76b56303e86f2a86c4025de050b4568a89f56e3f1c175d6087b7f69c1c0bd8`** (in `dist/repoforge-submission.zip.sha256`) |
| verification (`scripts/release/verify_zip.py`: opens, CRCs, file list equals `git ls-tree`, bytes equal `git archive`, no cache or `.env`) | 0 problems | **0 problems** (`v12-zip-verify.json`) |

**Secret scan of the ZIP's extracted tree** (`v12-zip-tree-scan.json`):
- **0 tokens or keys, 0 secret assignments, 0 `.env` files.**
- 5 tunnel URLs: test fixtures in `tests/unit/test_drafting_config.py`, `test_trace.py`, `test_trace_live.py` and `test_ui_product.py`.
- 8 personal-path hits in 4 files:
  - 4 lines in 2 generated files under `drafts/dev/` hold the owner's real home path: `20261125T013840Z-generate-8ec925/a04/package/repoforge-build.json` (3 lines) and `report-dev8.md` (1 line);
  - the rest are placeholders: `/home/u` and `/home/user` in `drafts/dev/20261126T124106Z-…/a02/C2-rules-3.json`, and `C:\Users\someone` in `tests/unit/test_ui_product.py`.
- The `drafts/` files were outside the redaction scope (`docs/` and `evidence/`) and were left as they are.

**Single-commit public branch, `public/main`:**
- **The commit:** **`3c7eee5`**, "RepoForge submission (v1.2)". It has no parent, and it is the only commit on the branch.
- **How it was made:** with `git checkout --orphan public/main` in a temporary worktree detached at `v1.2-submission`. The worktree was removed afterwards.
- **Its tree:** `33ba95d`, identical to `v1.2-submission^{tree}`.
- **Tag:** `submission-v1.2-public` (annotated) points at it.
- **Scan of that one commit** (`v12-public-commit-scan.json`): the same result as the ZIP tree. That is 0 tokens, keys, secret assignments or `.env` files; 5 tunnel-URL test fixtures; 8 personal-path hits in 4 files, of which 4 lines in 2 `drafts/dev/` files are the owner's real home path and the rest are placeholders. No other commit's history comes with it.

*The push options that were here (A: full history; B: the v1.3 snapshot) are withdrawn: v1.3's snapshot and ZIP contain the Harbor run archives and pictures that show the account name. Do not push `public/main` at `30b1d1c` or the tag `submission-v1.3-public`.*

## 10. v1.5: v1.4 hygiene and the variety tasks, one submission

**What it is.** v1.4's hygiene (no Harbor archives, masked pictures, redacted comment) plus a merge of `release/v1.5-candidate` (v1.3 plus `research/variety`): **29 counted tasks (27 distinct specs) on 2 repositories (click 8.5.1, zod v4.6.7) and 3 task types (feature 20, change 2, bugfix 7)**, plus 5 reference examples: 34 packages. Decisions: `V15_DECISIONS.md`; progress: `V15_PROGRESS.md`; evidence: `docs/release/evidence/v15/`.

| Check | Result |
|---|---|
| Stage 0 (on `1bb0518`) | 0 tracked archives under `evidence/`; 0 links into archives and 10 unresolved template links in `src/repoforge/ui/static/index.html` (assets served from `static/`); DISCLOSURE states archives are withheld; `capture.py` comment `<USER>`; "2,202 files"; the `../repoforge-localflow` test skips with a reason; the 18 screenshots equal the last commit (they are the v1.4 masked ones) |
| Merge | one conflict (this file, section 9), resolved by keeping v1.4 text and the new section; `MERGE_NOTES.md` |
| Archives from the merge | 70 variety Harbor archives removed; 596 plain-text files from them copied unchanged next to each run folder first (`archive-extract.json`); links re-checked: 580 files, 172 links, 0 into archives |
| Tier counts of the 29 counted | 19 deterministic, 6 hybrid, 4 model-led. zod bindings are hand-written by a Claude Code session (`binding_provenance = human-authored`), disclosed |
| Lean across the 29 | 14 certified, 5 partial, 6 uncertified, 4 not covered; the 7 bugfix tasks: 0 certified, 2 partial |
| Rebuild of all 34 packages with the merged code | **23 identical** to the shipped packages (the v1.3 packages, including their build record minus volatile fields). **11 variety packages differ in `task.toml` only**; on the one inspected (`bug-01-era-prom`) the difference is one `repoforge_snapshot_id` line. The rebuilt `bug-01-era-prom` went through the full Harbor matrix: **ACCEPTED** (oracle 1 twice, nop 0, 4 wrong patches 0). The other 10 were not re-run (V15-D2). The zod rebuilds read the zod clone of the variety worktree, read only (V15-D1) |
| Lean | `repoforge lean certify` on the 14 counted click IR tasks: all exit 0; `lake clean && lake build`: 82 jobs, success; zod certificates for `zod-key-value` and `zod-trim-value-min-size-value-regex` are the click tasks' files unchanged (`lean-reuse.json`) |
| `promote calibrate --group g:text-layout:call` | FAIL, exit 1, as recorded (calibration PASS, held-out 5/6 FAIL) |
| Offline suite, merged tree | **918 passed, 0 failed, 1 skipped** (no `.env`), 11 min 02 s |
| Offline suite, fresh local clone (no sibling worktrees, no `.venv`, no `workspace/`) | **911 passed, 2 failed, 6 skipped.** Both failures are environmental: one test calls `<repo>/.venv/Scripts/repoforge`, the other reads `workspace/click-pin`; both are git-ignored and absent from a clean clone, and both pass (2 passed) with those folders linked in. The 5 extra skips need `workspace/` checkouts or `../repoforge-localflow` and say so. The clone was deleted |
| Identity search | account name, short form, work domain: **0 hits**, in bytes and in 213 pictures (OCR); home paths: 283 lines in 43 files, all placeholder user names; first name: 8 hits in 5 authorship notes (`identity-search.md`) |

**UNVERIFIED or not done.** Harbor matrices of the other 10 rebuilt variety packages; the two fresh-clone failures were not fixed in the tests (they need a test change, which this release was not allowed to make): they pass when the ignored folders exist; the `trim-value-min-size-value-regex` build-twice (second Harbor matrix unfinished, from v1.1); the 145 UI screenshots in `docs/ui/screens/` were OCR'd only; the tour video was masked by detection and OCR, not frame by frame by eye; no change task, no model-led flow on zod, Lean certifies 0 of the 7 bugfix specs in full. **Tag, ZIP and public commit:** see the table at the end of this section.

### The variation work as it was reported before the merge (kept for reference)


This candidate is `v1.3-submission` plus a merge of `research/variety`. (At that time nothing had been pushed, tagged or uploaded, and v1.4's commits were not used; v1.5 now contains both.)

**Variation.** The task set now varies along three axes the v1.3 set did not: task type (7 bugfix tasks on click's existing behaviour), repository (4 zod tasks) and behaviour family (15 families, from 12). `repoforge variation cards` computes one card per task (repository, type, API surface, behaviour family, rules, interacting rules, sources, phases, code sites), the family by type by repository grid, and an IR-structure distance (`docs/variation/VARIATION_CARDS.md`). The distance is descriptive: the strict code-site gate (S_site below 0.5) still decides what counts, unchanged.

| | v1.3 | v1.5 candidate |
|---|---|---|
| counted tasks | 18 | 29 (27 distinct specs) |
| repositories | 1 | 2 |
| bugfix tasks | 0 | 7 |
| families | 12 | 15 |
| occupied (family, type, repository) cells | 12 | 19 |
| median / minimum pairwise IR-structure distance | 0.60 / 0.167 | 0.75 / **0.0** |

The minimum is worse, not better, and is reported as such: two prompt bugfix tasks have identical operations (they differ in the altered rule and the code site), and a click and a zod task share a rule kind. Details, the new tasks' Harbor matrices, tiers and Lean results: `docs/research/variety/VARIETY_RESULTS.md`; the new tasks are listed in `tasks/SUBMISSION_SET.md` under "Variety additions".

**What was not done.** No change task was made (no implementable edit), the model-led flow was not run on new click families or on zod, and Lean certifies none of the 7 bugfix specs in full. The 23 shipped packages are byte-identical to v1.3; in v1.5 all 23 were rebuilt and came out identical (table above).

**History.** `research/variety` has one commit (`19a254fe`) that wrote an absolute home path into three Lean manifests; the files were regenerated afterwards. The public snapshot is a tree snapshot and does not contain this history.

### Release record (filled after the tag)

| Item | Value |
|---|---|
| Tag `v1.5-submission` (annotated) | object `59a35bb1`, on commit `98a495ff` |
| ZIP `dist/repoforge-submission.zip` (`git archive --format=zip --prefix=repoforge/ v1.5-submission`) | **72,023,857 bytes, 13,938 files**, SHA-256 **`64ec1107e1d4b3005219c51f39da8f4a6899dbfa2ec1832ec2df49d62bc30d73`** (`dist/repoforge-submission.zip.sha256`) |
| ZIP verification (`scripts/release/verify_zip.py`: opens, CRCs, file list equals `git ls-tree`, bytes equal `git archive`, no cache or `.env`) | **0 problems** (`evidence/v15/zip-verify.json`); contains **0 `.tar.gz`** (or any archive) and 0 files named `.env` |
| Secret and path scan of the extracted ZIP (`evidence/v15/zip-tree-scan.json`) | **0 tokens or keys**; 5 tunnel-URL test fixtures in 4 test files; 9 personal-path lines in 3 files, all placeholders (`/home/u`, a `Users` folder named `someone`, quoted in this report and in `drafts/dev/`) |
| Previous ZIPs | `dist/repoforge-submission-v1.3.zip` (80,048,894 bytes, SHA-256 `911d9c49...`, superseded and not to be uploaded); v1.0 to v1.2 kept |
| Public commit (`public/main`, local only) | **`fce9b050f21787160fe6f37058d09bd5e9c29408`**, no parent, tree `62bd08fb` = `v1.5-submission`'s tree; author and committer `gopikamaraj <gopikamaraj@users.noreply.github.com>` |
| Public tag `submission-v1.5-public` (annotated, local only) | tag object `4f626b09d2ffd6da90727972974bd53aa9fe0a58`, pointing at the public commit; tagger the same identity |
| Replaced | local branch `public/main` (`30b1d1c0`) and tag `submission-v1.3-public` (`b1b54d66`) were deleted after `git ls-remote origin` showed no `public/main` and no `submission-*-public` ref on the only remote; neither was ever pushed. The work e-mail address is in neither new object (checked). |
| Pushed | **nothing** |

## 11. v1.6: Track 1 compliance with the participant guide

**What it is.** The v1.5 tree reworked to meet the guide's rules (`docs/release/evidence/v16/00-compliance-audit.md`, decisions `V16_DECISIONS.md`, progress `V16_PROGRESS.md`): **18 counted tasks on one repository (pallets/click 8.5.1)**, 16 feature and 2 change, no bug-fix task, plus 3 reference examples. The 7 bug-fix packages and the 2 bug-fix references were removed from `tasks/` (the references to `examples/reference/`); the 4 zod packages moved to `examples/portability/zod/` (portability demonstration only). Every package was regenerated by the generator, with no hand edits, in the guide's format: `base_commit` (40 hex), a licence (BSD-3-Clause, the owner's decision), `tests/fail_to_pass.json`, `tests/pass_to_pass.json`, and the guide's reward (rule 6).

| Check | Result |
|---|---|
| Official `harbor run -p <task_dir> -a nop -k 1 -o <out_dir> --no-delete -y` | **reward 0.0 on 21 of 21**; every regression test passes (`evidence/validation/<task>/official/nop`) |
| Same with `-a oracle` | **reward 1.0 on 21 of 21** (`.../official/oracle`) |
| Reward recomputed from the recorded counts | equals Harbor's recorded reward in every run (`scripts/release/v16_summary.py`, 0 problems) |
| Wrong solutions of the 18 counted tasks | 53, **all below 1.0**: 6 at exactly 0.0, 47 fractional (best 0.985). Details: `evidence/VALIDATION_SUMMARY.md` |
| Build twice | 21 of 21 identical (package files and image file trees); Harbor ran on build 1 (V16-D4) |
| Time | about 18 min per task for the whole matrix; the two official runs 98 s and 104 s on average |
| Lean | re-run on the 14 spec tasks: 11 certified, 3 partial (808 of 877 cases, 34 of 40 mutants); no certificate changed (`docs/release/evidence/v16/lean/`) |
| Offline suite, worktree | **951 passed, 0 failed, 2 skipped, 1 xfailed** (954 tests), run per test folder |
| Offline suite, fresh clone (no `.venv/`, no `workspace/`), run per test folder | **943 passed, 0 failed, 10 skipped, 1 xfailed** (954 tests); skips are tests that need `workspace/` checkouts, a network flag, or a local `.env` |
| Model calls in the v1.6 work | 0 |

**Bugs found by the compliance run, fixed in code and not by hand:** the engine's gates decision passed `kind` twice (an error that only appeared when Docker tests ran); path protection in the step capture never matched when the repository sat at a drive root; `render.py` named repositories (the licence now comes from the adapter); the UI's tree walk descended into Harbor's per-run click copies (the tasks route took 107 s, now 2 s); two tests needed ignored folders (`.venv/`, `workspace/click-pin`) and now run or skip with a reason. One UI test hit a 120 s timeout in the first worktree runs, for that last reason; it passes after the fix.

**Removed from the tree:** the debugger tour video (`DISCLOSURE.md`: recordings withheld, available on request).

**UNVERIFIED or not done.** A run with the network disabled (the audit's static search found no test using the network); a fresh Docker host; the guide's licence-file wording (no root `LICENSE`, the owner decides); Harbor ran on build 1 only. The suite was run per test folder, not as one command, because a single 954-test run was stopped once by the host's low memory; the final tree differs from the one the fresh-clone folders ran on only in the UI change and documents.

### Release record, v1.6 (filled after the tag; this commit comes after `v1.6-submission`, so the tagged tree does not contain it)

| Item | Value |
|---|---|
| Tag `v1.6-submission` (annotated) | object `bf7bd761`, on commit `f17e3886` |
| ZIP `dist/repoforge-submission.zip` (`git archive --format=zip --prefix=repoforge/ v1.6-submission`) | **68,977,783 bytes, 15,221 files**, SHA-256 **`1f018b3891beade0562b54bc146c9068666acae9d0e9f27b4569fd474ec83dd8`** (`dist/repoforge-submission.zip.sha256`) |
| ZIP verification (`scripts/release/verify_zip.py`) | **0 problems** (`docs/release/evidence/v16/zip-verify.json`); file list equals `git ls-tree`; no cache folders, no `.env` |
| Secret and path scan of the extracted tree (`docs/release/evidence/v16/tree-scan-head.json`; the 15,221 files of `git archive` of the tagged commit) | **0 tokens or keys, 0 secret assignments**; 5 tunnel-URL test fixtures in 4 test files (as in v1.5); 10 personal-path lines in 3 files, all placeholders (`/home/u`, a `Users` folder named `someone`, as in v1.5) |
| Identity search over the tracked tree (account name, short name, work domain, home paths) | **0 hits**; the first name appears in 6 authorship notes, as in earlier releases |
| Previous ZIPs | `dist/repoforge-submission-v1.5.zip` (72,023,857 bytes, SHA-256 `64ec1107...c30d73`, superseded, not to be uploaded); v1.0 to v1.3 kept |
| Public commit (`public/main`, local only) | **`c463fe845d5f166cecadc2e30d6e825973413004`**, no parent, tree `1e7dd6af` = `v1.6-submission`'s tree; author and committer `gopikamaraj <gopikamaraj@users.noreply.github.com>` |
| Public tag `submission-v1.6-public` (annotated, local only) | tag object `df91db1cbd7b24300fdea1550f580de62621bb94`, pointing at the public commit; tagger the same identity |
| Replaced | local branch `public/main` (`fce9b050`) was recreated after `git ls-remote origin` showed no `public/main` and no `submission-*-public` ref on the only remote; it was never pushed. `submission-v1.5-public` is kept, unpushed |
| Pushed | **nothing** |

## 12. v1.7.1: agent evaluation, manifest fix, terminology

`v1.7.1-submission` is `v1.7-submission` (the package runner) plus the changes below. Every package file under `tasks/`, and `contracts/` and `lean/`, are byte-identical to v1.7.

- **Agent evaluation added** (files only, from `research/agents`): `docs/research/agents/`, `scripts/agents/`. `evidence/runs-superseded/` is left out. Declared in `docs/TECHNICAL_EXPLANATION.md` and `DISCLOSURE.md`.
- **UB1 fixed:** `tasks/MANIFEST.json` regenerated; only the 21 `package_sha256` lines changed. `tests/unit/test_manifest_hashes.py` recomputes every package hash.
- **Terminology:** where documents called RepoForge's IR interpreter "oracle", they now say "spec interpreter". Code identifiers and step names are unchanged; "oracle" otherwise means Harbor's `-a oracle` run.
- **Limitation added:** option-example's two flip-precedence wrong solutions (`LIMITATIONS.md`).

The suite counts, fresh-clone result, ZIP and public snapshot are in the release record below, which is committed after the tag.

### Release record, v1.7.1 (written after the tag; this commit is not in the tagged tree)

| Item | Value |
|---|---|
| Tag `v1.7.1-submission` (annotated) | object `601f4d77`, on commit `fc4d3d87`. The v1.6 and v1.7 tags are unchanged |
| Manifest test (`tests/unit/test_manifest_hashes.py`) | 2 passed; against the v1.7 manifest, 1 failed and 1 passed (negative control) |
| Full suite, run twice, per test folder, on `528967f5` | **1,052 passed, 0 failed, 2 skipped, 1 xfailed**, both times. After the redaction commit `fc4d3d87`, unit and integration were re-run: 679 passed, 1 skipped |
| Fresh clone of `528967f5`, installed as README says, offline suite per folder | **1,019 passed, 0 failed, 7 skipped, 29 deselected**; clone 9 s, venv 20 s, install 80 s, tests 572 s. Folder deleted |
| ZIP `dist/repoforge-submission.zip` | **75,141,160 bytes, 15,659 files**, SHA-256 `c9207c5e0ee6a43f3bdc12ad5397437dcf8aa0101c0ad4673f7a327abdb81c12`. The ZIP it replaced here (v1.6) is kept as `dist/repoforge-submission-v1.6.zip` |
| ZIP verification (`scripts/release/verify_zip.py`) | 0 problems (`docs/release/evidence/v171/zip-verify.json`) |
| Tree scan (`docs/release/evidence/v171/tree-scan.json`) | 0 tokens, 0 secret assignments. Known hits: 43 `/home/agent` lines (the sandbox user in the agent evidence); 5 tunnel-URL test fixtures; 14 placeholder or documented path lines |
| Identity search over the tree | account name, computer name, work domain, endpoint host names tried: 0 files, after redacting a home path and the computer name (`fc4d3d87`). The first name and the public name remain in authorship notes |
| Public commit (`public/main`, local only) | **`8e298f3c5a34ef0acfb311e0ad6467cf7993309f`**, no parent, tree `181fa381` = the tag's tree; author and committer `gopikamaraj <gopikamaraj@users.noreply.github.com>`. `git ls-remote origin` showed no public or v1.7 ref before `public/main` was moved |
| Public tag `submission-v1.7.1-public` (annotated, local only) | object `e819d62e` |
| Earlier public snapshots | `submission-v1.5/v1.6/v1.7-public` are kept locally. Do not push them: they predate this redaction |
| Pushed | **nothing**. Never push `research/agents` |

## 13. v1.7.2: fresh sealed instances, training pairs, score cards

`v1.7.2-submission` is `v1.7.1-submission` plus the changes below. `tasks/`, `contracts/`, `evidence/` and `lean/` are byte-identical to v1.7.1, so `tasks/MANIFEST.json` is unchanged. Nothing added here is a task or is counted.

- **Copied as files from `research/extras`** (no merge): `docs/research/extras/`, `examples/instances/`, `src/repoforge/instance/`, `src/repoforge/pairs/`, `tests/unit/test_extras.py`, the adapter's `extras.py`, and the small changes to `cli.py`, `packaging/render.py` (instance fields in `task.toml`) and `dockerrun.py` (container name prefix).
- **One fix made on this branch:** `instance new` now refuses to run without `workspace/click-pin` at the pin. Before, a missing checkout left the new-name check comparing against nothing. The four committed specs are unchanged by the fix.

The suite counts, fresh-clone result, ZIP and public snapshot are in the release record below, which is committed after the tag.

### Release record, v1.7.2 (written after the tag; this commit is not in the tagged tree)

| Item | Value |
|---|---|
| Tag `v1.7.2-submission` (annotated) | object `65e65ebb`, on commit `6d6133d5`. Earlier tags are unchanged |
| `git diff v1.7.1-submission -- tasks contracts evidence lean` | empty; `tasks/MANIFEST.json` unchanged |
| Full suite, run twice, per test folder, on `6d6133d5` | **1,061 passed, 0 failed, 2 skipped, 1 xfailed**, both times |
| Fresh clone of `6d6133d5`, installed as README says, offline suite per folder | **1,028 passed, 0 failed, 7 skipped, 29 deselected**; clone 15 s, venv 22 s, install 81 s, tests 595 s. Folder deleted. A first attempt was stopped for low memory before any test ran |
| README commands in that clone | `instance list`, `instance new --spec-only` (refused without `workspace/click-pin`, passed with it, cloned locally), `export pairs`: as documented. `score --junit` was given a wrong path by the test script; run on two committed reports in the release worktree it gave 1.0 (oracle) and 0.0 (nop) |
| ZIP `dist/repoforge-submission.zip` | **75,793,043 bytes, 15,995 files**, SHA-256 `e5b60dbf96c4ffcdf74b936fad7e605176b2cba107d4e035459d2a135e04a3b0`. The v1.7.1 ZIP is kept as `dist/repoforge-submission-v1.7.1.zip` |
| ZIP verification (`scripts/release/verify_zip.py`) | 0 problems (`docs/release/evidence/v172/zip-verify.json`) |
| Scan of the 344 files that differ from v1.7.1 before tagging | 0 hits in the copied files; 8 placeholder paths in this report |
| Tree scan (`docs/release/evidence/v172/tree-scan.json`) | 0 tokens, 0 secret assignments. 63 known hits: those of v1.7.1 plus one placeholder line in this report; none in `examples/instances/` or `docs/research/extras/` |
| Identity search over the tree, and in decoded base64 | account name, computer name, work domain, endpoint host names tried: 0 files. One agent log (already published in v1.7.1) holds an ngrok error page: it shows that a tunnel was used, with no host name |
| Public commit (`public/main`, local only) | **`2469dc8cd970bc01bbaef924977e7974f72c771d`**, parent `8e298f3c5a34ef0acfb311e0ad6467cf7993309f` (v1.7.1, already pushed by the owner), tree = the tag's tree; author and committer `gopikamaraj <gopikamaraj@users.noreply.github.com>` |
| Public tag `submission-v1.7.2-public` (annotated, local only) | object `bd94672b` |
| Pushed | **nothing**. Never push `research/agents` or `research/extras` |

## 14. v1.8: fresh-clone fixes, intent synthesis, round 2 agent results

`v1.8-submission` is `v1.7.2-submission` plus the changes below. `tasks/`, `contracts/`, `evidence/`, `lean/` and `specs` are byte-identical to v1.7.2. Nothing added here is a counted task.

- **Merged** `fixes/fresh-clone` (one endpoint setting, loud failures, replay without a model, model runs write to ignored folders).
- **Copied as files:** intent synthesis and the IR loop (`research/ir-loop`), and the round 2 agent results and model smoke test (`research/agents`).
- **Docs:** accuracy pass, "Verify our claims in 10 minutes", "Where the tasks are", the factory from a repository, using a local model.

Decisions, open points and the full report: `docs/release/v18/`. The suite counts, ZIP and public snapshot are in the release record below, which is committed after the tag.

### Release record, v1.8 (written after the tag; this commit is not in the tagged tree)

Full report: `docs/release/v18/V18_REPORT.md`.

| Item | Value |
|---|---|
| Tag `v1.8-submission` (annotated) | object `69e75f26`, on commit `6ee18316` |
| `git diff v1.7.2-submission -- tasks contracts evidence lean specs` | empty |
| Offline suite, twice | 1,097 passed, 0 failed, 1 skipped, both times |
| ZIP `dist/repoforge-submission.zip` | 78,744,566 bytes, 17,309 files; `evidence/v18/zip-verify.json`, 0 problems |
| Public commit (`public/main`, local only) | `5a64188cfacf7cd6b227545b76549e77d33f3949`, parent `2469dc8cd970bc01bbaef924977e7974f72c771d` |
| Public tag `submission-v1.8-public` | object `d8dddf17`, local only |
| Pushed | nothing |

## 15. v1.8.1: determinism-audit fixes, archives withheld

Full report: `docs/release/v181/V181_REPORT.md`.

### Release record, v1.8.1 (written after the tag; this commit is not in the tagged tree)

- Tag `v1.8.1-submission` on `c6052109`.
- ZIP: 77,341,461 bytes, 18,157 files, SHA-256 `80f5e5219147341c7d90e8a14293fdc4c66695757c6704a9aa815c9aba5ec914`, verified, 0 identity hits.
- **Public snapshot: not built** (no GitHub URL given). Tree `8cbce079`, to be committed with no parent. Nothing pushed.

