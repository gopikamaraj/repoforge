# Path redaction (final merge, Stage 4.4)

`python scripts/release/redact_paths.py docs/release/evidence/final/04-redaction.json`: in every **tracked text file under `docs/` and `evidence/`**, the absolute home-directory prefix (`C:\Users\<name>`, `C:/Users/<name>`, JSON-escaped `C:\Users\<name>`, `/c/Users/<name>`, `/home/<name>`, `/Users/<name>`, Windows short names included) was replaced by `<HOME>`. The rest of each path, and every other byte, is unchanged.

| Folder | Replacements | Files |
|---|---|---|
| `docs/research` | 524 | 332 |
| `docs/debugger` | 275 | 13 |
| `docs/evidence` | 134 + 21 | 39 + 1 |
| `evidence/` (top level) | 0 | 0 (already portable since the release) |
| **total** | **954** | **385** |

**Three passes:**
1. **Pass 1** (`04-redaction.json`): 933 prefixes in 384 UTF-8 files.
2. **Pass 2** (`04-redaction-2.json`): 21 prefixes in `docs/evidence/step2/01-offline-pytest.txt`. Pass 1 had skipped this file as binary, but it is Latin-1 text; the Stage 6 tree scan found it. The script now reads such files as Latin-1, so every other byte round-trips.
3. **Pass 3** (FM-D8): the account name inside pytest's temporary folder name, `pytest-of-<name>`, became `pytest-of-<USER>`. That is 89 occurrences in 2 files (`docs/evidence/step2/01-offline-pytest.txt` 16, `docs/research/promote/evidence/06-suite-final-killed-partial.txt` 73). Container logs' `pytest-of-root` is not personal and is left alone.

A final run of the script changes nothing (`04-redaction-idempotence.json`: 0 replacements).

**Left unchanged:**
- binary files and Harbor run archives (`runs/*.tar.gz`): 573 tracked files under `docs/` and `evidence/`, not read as text;
- files outside `docs/` and `evidence/` (for example the one test fixture whose user name is the placeholder `someone`);
- git history.

The release's own earlier redaction used `<home>` (lowercase); those strings are left as they are.

## v1.3 (1 Dec 2026): `drafts/dev/` and two leftovers

The sections above describe the v1.1 passes. v1.3 changes four more files, 7 lines, and nothing else in them.

| File | Replacement | Count | Scope approved by the owner |
|---|---|---|---|
| `drafts/dev/20261125T013840Z-generate-8ec925/a04/package/repoforge-build.json` | home prefix → `<HOME>` | 3 | in the v1.3 instructions |
| `drafts/dev/report-dev8.md` | home prefix → `<HOME>` | 1 | in the v1.3 instructions |
| `drafts/dev/20261125T012551Z-generate-accd55/a04/attempt.json` (line 368) | home prefix → `<HOME>` | 1 | asked and approved during v1.3 |
| `docs/research/promote/evidence/06-suite-final-killed-partial.txt` (lines 2106, 2107) | account name in a truncated `…st-of-<name>` pytest folder → `<USER>` | 2 | asked and approved during v1.3 |

**How:**
- The first two files used `redact_text` from `scripts/release/redact_paths.py`, unchanged.
- That script's patterns match neither of the last two, so they were replaced by a one-off script that expected exactly 1 and 2 matches.
- Both JSON files still parse.

**Why the last two were missed:**
- `attempt.json` holds the path JSON-escaped twice (four backslashes per separator). `redact_paths.py` and the `personal_path` pattern of `secret_scan.py` match at most two, so **the v1.1 and v1.2 scans did not report it**.
- pytest cut the middle out of a long line, so `pytest-of-` reads `…st-of-`.

Neither script was changed (no code changes in v1.3), so the same limit applies to later scans with them.

**Readers of `drafts/dev/`** (checked before editing): `repoforge trace import` for the `step3`, `localflow` and `localflow-tuned` flows reads the run folders `drafts/dev/2*` under the `--root` it is given (`src/repoforge/trace/importers/__init__.py`). It can read `attempt.json` there; it does not open the other two `drafts/dev/` files. `scripts/step3c_d_side_test.py` writes new runs to `drafts/dev/`. Repository-wide secret scanners read every tracked file; apart from those, no test reads this worktree's `drafts/`, no Markdown or HTML link points into it, no `manifest.json` names it, and no tracked file records a hash of the first two files.

**Where the account name still is, in the v1.3 tree:**
- inside Harbor run archives (`*.tar.gz`), home paths included: 2,202 files inside 367 archives, left unchanged (the copy under the `v1.3-submission` tag gave the wrong unit);
- one comment in `src/repoforge/stepper/capture.py` that gives the Windows short form of the name as an example (code, left unchanged);
- the git history.

## v1.4 (1 Dec 2026): Harbor run archives withheld

The v1.3 list above describes the v1.3 tree. For v1.4:

- **Archives removed:** all 367 tracked `.tar.gz` files (266 under `evidence/validation/`, 93 under `docs/evidence/`, 8 under `docs/release/evidence/`), with `git rm`. Each was checked to be a Harbor job archive. No other file was removed. They remain in the git history, for example under the tag `v1.3-submission`.
- **JUnit copied out first:** 92 XML files, for the 23 shipped tasks' build-1 oracle and nop runs (feature and regression), as `evidence/validation/<task>/{oracle,nop}-{feature,regression}-junit.xml`. Bytes are unchanged and equal the archive members (`v14-junit-extract.json` gives the source and SHA-256 of each). None holds a home path or the account name, so nothing was redacted.
- **No longer in the tree:** the raw logs of the wrong-patch runs, the oracle repeats, the second builds and the earlier branches' archived runs. Their `validation.json` and `summary.md` stay.
- **Code comment:** the Windows short name in `src/repoforge/stepper/capture.py` became `<USER>`. Only the comment changed.
- **Links:** no tracked Markdown or HTML link pointed into an archive, so none was changed.
- **Scripts that read the archives** (`scripts/release/validate_set.py`, `reextract_plain_logs.py`, `finish_stopped_validation.py`) work on newly made validations; on this tree they cannot re-extract from the removed ones.

## v1.4 (1 Dec 2026): account name masked in screenshots and the tour video

Earlier searches read bytes and text, so they missed paths **drawn** in pictures. The owner chose to mask them.

- **Screenshots:** 125 grey `<USER>` boxes in 18 PNGs under `docs/debugger/` (`manual/img/` and `screens/`). A script painted them at positions found by template matching and checked that no pixel outside the boxes changed.
- **Tour video:** `docs/debugger/manual/video/repoforge-debugger-tour.mp4` was re-encoded with the same boxes on 1,607 of its 8,463 frames. Frame count, size, duration and the subtitle track are unchanged. The `.srt` file was not touched.
- **One place the matcher missed:** a line scrolled half under the page header (frames 6828 to 6843) still showed the name after the first render. A box was added at a position chosen by eye (frames 6826 to 6843), and the video was rendered again from the original.
- **Checks on the final video:** offline OCR (the engine built into Windows) on all 1,720 distinct frames found no match for the account name, its short form or the work email domain; the same pattern matched 90 times in OCR of 339 unmasked frames sampled once a second. Before the added box, template look-alikes, path-like lines and clipped lines at the top and bottom edges were also reviewed by eye.
- **Limits:** these checks are automated search plus spot review, not a frame-by-frame viewing. A one-pixel sliver of a clipped line, which cannot be read, remains under the header in some frames.
- **Record:** `v14-picture-mask.json` (boxes, frame spans, SHA-256 before and after). The git history keeps the unmasked files.
