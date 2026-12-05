# Tier promotion — progress

## Done
- **Stage 0:** worktree `repoforge-promote` (`research/promote`, base `ce5f119`), own `.venv`, model `gemma4:31b` (PR-D1). Baseline suite: 778 passed, 1 failed (needs a `workspace/` click checkout, PR-D7), 5 skipped. `evidence/00-setup.txt`.
- **Stage 1:** 15 demand items, 11 code groups. Chosen `g:text-layout:call` (score 10). Held-out `task:step3b:format-help-list`. `evidence/01-demand.md`.
- **Stage 2:** op `wrap_bulleted_list`: model-drafted interface (PR-D6), function surface `ir/function.py`, 6 laws plus unit tests passing. `evidence/02-operation.md`.
- **Stage 3:** Gate A **FAIL**. Calibration 4/10 → 10/10 after F1. Op frozen at `55ae2bc`. Held-out 5/6. `evidence/03-gate-a.md`.
- **Stage 4:** 4.1 hybrid task skipped (BLOCKERS P2). 4.2 Lean done: 6/6 laws proved, cross-check 0 disagreements on 2,016 inputs. `evidence/04-lean.md`.

- **Stage 5:** `repoforge promote status [--group]` and `repoforge promote calibrate --group` (no model; tested), `PROMOTION_DEMO.md`, run times in `evidence/05-demo-run.txt`. PR-D8 (the prompt shaped the draft) and PR-D9 (the freeze digest covers code only).

- **Stage 6:** PROMOTION_RESULTS.md, ADR-R10, IMPLEMENTATION_STATUS and PITCH_NUMBERS. Final suite 795 passed, 1 failed (baseline, PR-D7), 5 skipped (BLOCKERS P3 resolved). DONE.

## Next action
- None: the run is complete.

## Long-running processes started
- None running.

## Model calls
- 4 of 300 (s0 check, s1 merges, s2 op draft: 2 tries).
