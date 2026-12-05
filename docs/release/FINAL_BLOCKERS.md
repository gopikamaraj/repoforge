# Final merge: blockers (FB*)

## FB1. The Path task's build 2 Harbor matrix was cut off (resolved 1 Dec 2026, 12:53 IST)
- **What happened:** `scripts/release/validate_set.py` (build twice, then the full Harbor matrix on both builds) ran in the background. On 1 Dec 2026, around 10:25 IST, Claude Code stopped it because the machine was critically low on memory. This is not a failure of the run; free memory had been 0.4–2 GB all morning, mostly taken by other applications.
- **The harness rule:** the run must not be restarted without the owner. It was not restarted.
- **What was finished:**
  - **Both builds:** made. Their package files (14) and their build records, minus volatile fields, are identical (`scripts/release/finish_stopped_validation.py`).
  - **Build 1:** its full Harbor matrix is **ACCEPTED**: oracle 1 (61/61), nop 0 (4/61), 4 of 4 wrong patches at 0, oracle repeat 1, and click's 2,434 tests at baseline.
  - **The shipped package:** build 1 is shipped, and its plain oracle and nop logs were re-extracted from its run archives.
  - **Evidence:** `evidence/validation/trim-value-min-size-value-regex/build1/…/20261201T044437Z-cbddb7`.
- **What was not finished, and is UNVERIFIED:**
  - build 2's Harbor matrix: 3 of 7 runs finished before the stop (`build2/…/20261201T045657Z-9c9e8c`, kept as partial evidence);
  - the image-tree comparison of the two builds.
- **How it shows:** `evidence/VALIDATION_SUMMARY.md` says "22 of 23 built twice identically", and the Path row says "UNVERIFIED (build 2 not finished)".
- **To finish it (owner, about 25 minutes, Docker):**
  ```bash
  python scripts/release/validate_set.py docs/release/evidence/final/02-validate-plan.json evidence/validation/results-policy-fix.json trim-value-min-size-value-regex
  python scripts/release/validation_summary.py && python scripts/release/submission_set.py && python scripts/release/manifest.py tasks/set.json tasks/MANIFEST.json
  ```

### FB1, second attempt (1 Dec 2026, 12:29–12:33 IST, on the owner's request): paused for memory, still open

**The owner's rules for this attempt:**
- run FB1, then FB2, one at a time;
- check `docker ps` and RAM before each;
- if available RAM drops below 2 GB during a run, let the current Harbor run finish and pause instead of starting the next;
- change no code, task, tag or ZIP.

**What was run, and why not the command above.** The command above (`validate_set.py`) rebuilds both packages, copies one into `tasks/` (a new build id in the shipped `repoforge-build.json`) and writes outside `docs/release/evidence/final/`. Both are forbidden by those rules. Instead, the original build-2 package, which was still in the stopped run's temporary folder, was validated directly:
- **Command:** `repoforge task validate <build 2> --evidence-dir docs/release/evidence/final/fb1-build2-validation --json`.
- **Memory guard:** a small script (`fb1-memory-guard-script.py.txt`) that logs RAM and pauses between Harbor runs.

**Image comparison: not possible against the original builds.** All four images of the original two builds (env and verifier, each build) no longer exist; later builds replaced them. A comparison now needs two fresh builds of the contract, each exported right after its build. That was not reached.

**What happened** (`fb1-memory-guard.txt`):
- **The wait:** the start waited until RAM was ≥ 2.3 GB available with no containers. RAM is 15.7 GB in total; other applications held 6–7 GB, mostly Edge WebView2, VS Code and Chrome.
- **The start:** 12:29:46, at 2.32 GB available.
- **The drop:** the first run started at 12:29:51; 2 s later available RAM was 1.92 GB.
- **The pause:** that run finished at 12:31:14, at 0.81 GB available. The guard then stopped the validation, which exited 99 (paused).
- **The orphan run:** the `nop` run had been launched in the same second. Its parent was stopped, so it was left to finish (12:32:38) but was not scored. No container was left behind.

**Build 2's runs with a result so far.** These come from two separate interrupted attempts, so they are **not** one matrix and give no verdict:

| Run | Reward | Feature tests | Regression | Source |
|---|---|---|---|---|
| oracle | 1 | 61/61 | 2,434 | first attempt (`evidence/validation/…/build2/…/20261201T045657Z-9c9e8c`) |
| nop | 0 | 4/61 | 2,434 | first attempt |
| wrong m2-shift-boundary-token-length-min-min | 0 | 59/61 | 2,434 | first attempt |
| oracle | 1 | 61/61 | 2,434 | second attempt (`fb1-build2-validation/…/20261201T065949Z-563cda`) |
| nop (orphan, not scored by the validator) | 0 | 4/61 | 2,434 | second attempt (`fb1-build2-orphan-nop-score-summary.json`) |
| wrong m3, m5, m6, oracle repeat | — | — | — | not run |

**Status: FB1 is still open.** A Harbor run itself lowers available RAM by about 1–1.5 GB on this machine. So with 2–2.5 GB available at the start, the 2 GB rule pauses after the first run. Finishing it needs more free memory (other applications closed), or a relaxed rule.

### FB1, third attempt (1 Dec 2026, 12:43–12:53 IST, after the owner freed RAM): resolved

**Before the start:** `docker ps` was empty, and RAM was 15.7 GB in total with 5.26 GB available. The same guard as above ran; available RAM never fell below 2.10 GB, so it never paused (`fb1-memory-guard.txt`).

**Build 2's full Harbor matrix: ACCEPTED, all 7 runs in one validation.**
- **Command:** `repoforge task validate <build 2 package> --evidence-dir docs/release/evidence/final/fb1-build2-validation --json`.
- **What it ran on:** the original build 2 (`20261201T044330Z-2c83d6`) from the stopped run, whose files equal build 1's and the shipped package's.
- **Evidence:** `fb1-build2-validation/click-trim-value-min-size-value-regex/20261201T071325Z-d3420b/` (`validation.json`, `summary.md`, run archives) and the console `fb1-build2-validate-console-3.txt`.

| Run | Build 2 reward | Feature tests | Regression passed / failed | Build 1 (shipped) |
|---|---|---|---|---|
| oracle | 1 | 61/61 | 2,434 / 0 | 1, 61/61 |
| nop | 0 | 4/61 | 2,434 / 0 | 0, 4/61 |
| wrong m2-shift-boundary-token-length-min-min | 0 | 59/61 | 2,434 / 0 | 0, 59/61 |
| wrong m3-drop-validate-token-length-min | 0 | 58/61 | 2,434 / 0 | 0, 58/61 |
| wrong m5-drop-transform-token-strip | 0 | 58/61 | 2,434 / 0 | 0, 58/61 |
| wrong m6-alter-transform-token-strip | 0 | 58/61 | 2,434 / 0 | 0, 58/61 |
| oracle repeat | 1 | 61/61 | 2,434 / 0 | 1, 61/61 |

The verdict and every run's reward and test counts are the same for both builds.

**Image comparison: identical** (`fb1-image-compare.json`, `fb1-image-builds.txt`; script `fb1-image-compare-script.py.txt`, using `scripts/research/p5_build_twice.py`'s functions).
- **Why fresh builds:** the original builds' images no longer existed. The contract was built twice more into temporary folders (`20261201T072209Z-76070e`, `20261201T072300Z-b59902`, 50 s and 58 s), and each build's images were exported right after it.
- **Env image:** 9,654 entries in each build, identical (tree `d16bcc21c6657f88…`).
- **Verifier image:** 9,480 entries in each build, identical (tree `6866f2b996952b06…`).
- **Package files:** equal between the two fresh builds, and equal to the shipped package (and so to the original builds 1 and 2).
- **Build records:** equal, minus volatile fields, between the builds and against the shipped package.
- **Clean-up:** the temporary folders were deleted, and `tasks/` was only read.

**FB1 is resolved.** The Path task's build twice is now fully checked: package files, build records, image trees and the Harbor matrix. `evidence/VALIDATION_SUMMARY.md` and `evidence/repeatability.md` still show the Path row as UNVERIFIED. The owner's rules for this step forbid regenerating those shipped records and the tag, so this file and `FINAL_REPORT.md` carry the result.

## FB2. The clean-machine test's quickstart validation was cut off (resolved 1 Dec 2026, 13:06 IST)

**Second attempt (1 Dec 2026): not started.** After FB1's pause, available RAM was 0.8–1.6 GB, below the owner's 2 GB rule, and FB1 had not finished. The rule is FB1, then FB2, never in parallel. **FB2 is still open.**

**Third attempt (1 Dec 2026, 12:54–13:06 IST, after FB1): resolved.**
- **Before the start:** `docker ps` was empty; RAM was 15.7 GB in total with 3.02 GB available. Under the same guard, available RAM never fell below 2.50 GB (`fb2-memory-guard.txt`).
- **Command:** `bash scripts/release/clean_machine_offline.sh . release/submission docs/release/evidence/final/fb2-clean-machine.txt` (the offline variant, FM-D7). It ran on a fresh clone of `release/submission` at `fb267a5`, which is the tag's code plus record-only commits.
- **Log:** `fb2-clean-machine.txt`.

| Step | Result | Time |
|---|---|---|
| clone, code check, `--help`, harbor, docker, click clone and pin | all exit 0 | 26 s |
| 5-minute check: oracle | **reward 1** (58/58 feature tests; 2,434 regression passed, 0 failed) | 75 s |
| 5-minute check: nop | **reward 0** (3/58 feature tests; regression 2,434 passed) | 69 s |
| quickstart build (`contracts/research-ir/max-uses`) | exit 0 | 37 s |
| quickstart validate | **ACCEPTED**, exit 0: oracle 1 (55/55 behaviour, 3/3 guards), nop 0, 4 wrong patches at 0 (m1 50/55, m2 42/55, m4 33/55, m5 53/55 behaviour), oracle repeat 1; regression 2,434 / 0 in every run | 499 s |
| **quickstart (build + validate)** | | **536 s** |
| **whole test** | | **709 s** |

The temporary folder was deleted. **FB2 is resolved** for the offline variant. `pip install` is still not tested, because of no web access (FM-D7).
- **What happened:** the offline clean-machine test (`scripts/release/clean_machine_offline.sh`, FM-D7) ran in the background on a fresh local clone of `release/submission` at `2415617`. On 1 Dec 2026, about 11:23 IST, Claude Code stopped it because the machine was critically low on memory. As with FB1, it was not restarted.
- **What passed** (`docs/release/evidence/final/06-clean-machine.txt`):
  - **Setup:** the clone (10 s); the check that the clone's own code is the code that runs; `repoforge --help`; `harbor --version`; Docker; the click clone and the pin.
  - **The README's 5-minute check:** oracle reward 1 (58/58 feature tests, 2,434 regression tests pass) in 81 s, and nop reward 0 (3/58 feature tests, regression passes) in 72 s.
  - **The quickstart build:** `repoforge task build contracts/research-ir/max-uses …` exit 0 in 40 s.
- **What did not finish (UNVERIFIED):** the quickstart's `repoforge task validate out/click-max-uses …` was interrupted after 388 s. It exited 3, which is the command's UNVERIFIED code (no verdict), not REJECTED.
- **Clean-up:** the script's exit trap redacted the log and deleted the temporary folder. One Harbor verifier container from the interrupted run (`click-max-uses-m4-drop-validate…`) was left running; it was removed once it had stopped.
- **Not tested at all here:** `pip install -e ".[dev]"` (FM-D7, no web access).
- **To finish it (owner):**
  ```bash
  bash scripts/release/clean_machine_offline.sh . release/submission docs/release/evidence/final/06-clean-machine.txt
  ```
  This runs the offline variant, about 20 minutes. For the full test with GitHub and PyPI, run `bash scripts/release/clean_machine.sh . release/submission <log>`.
