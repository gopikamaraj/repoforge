# Tier promotion — blockers

## P1. The prompt was cut off (resolved)
- The first paste ended mid-sentence. The owner then pointed to the full prompt (`promotion-prompt.txt` in the worktrees folder), and the run continued from it.

## P2. Stage 4.1 (one hybrid task): skipped, depends on a Gate A pass (open)
- Gate A failed (held-out 5/6, `evidence/03-gate-a.md`), so no item was promoted to hybrid, and there is no promoted item to run through the pipeline.
- A second obstacle, had the gate passed: the pipeline builds click tasks from a checkout in `workspace/` (and the Harbor image from it). This worktree has none, and this step allows no web access to make one (PR-D7).
- What would move it: F2 plus a new held-out item, then a Gate A pass; then a click checkout, and a surface binding for API functions (Gate B's work, see the results).

## P3. Stage 6 step 3, the final suite: stopped for low memory (resolved)
- **The first final run** was started in the background. Claude Code stopped its shell because the machine ran critically low on memory.
- **The pytest process kept running** and finished under that pressure: 28 failed, 729 passed, 5 skipped, 39 errors (`evidence/06-suite-final-killed-partial.txt`). The failures are resource failures, not code failures:
  - 40 at `git init` in test fixtures;
  - one child process exited with 0xC0000142, a Windows process-start failure;
  - 2 with WinError 10053.
  This run is not counted.
- **The re-run:** on "Resume Promotion", free memory was 0.4 GB of 15.7 GB, held by processes this session did not start (none was touched). A probe of 20 `git init`s succeeded, and the suite was then run in the foreground: **795 passed, 1 failed, 5 skipped** (`evidence/06-suite-final.txt`). The failure is the baseline's environmental one (PR-D7).
