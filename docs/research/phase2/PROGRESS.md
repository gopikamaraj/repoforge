# Phase 2 progress (resumable)

Worktree `../repoforge-research-p2`, branch `research/phase2` (from `5e003b2`). Venv: `.venv/Scripts/python.exe` (P2-D1). Clone: `workspace/click-full`.
Re-read this file and `git log` after any context loss; never redo completed work.

## Blind batches (`evidence/batches.json`)
B1: 985ca165 94cc293e e389b5ee 9f9b149e 3d3ea9c6 d314f45b
B2: 05c38db2 75b708a1 af24c8de f1a41de4 a2b13e9b 27ec9387
B3: 6d64ca5d b4df3b9c 25a88794 32eec714 83af9bb5 7de47088
Era-stress: 38b3b415 1ac1fb35 f7c124ed 2be59231 5381d65d 81930b58 2e8354a8 02ea9ee7
Reserve (never measured): e79c2b47 1cb86096
**Open nothing of a batch beyond `evidence/01/read*/<sha8>.txt` until its measurement stage commits its verdicts.** Status: B1, B2 and era-stress measured and opened (dev now). B3 measured and opened (dev now). No blind batch left (reserve e79c2b47, 1cb86096 never measured).

## Stages
- Stage 0: **done**. Suite 408/2/1 (`evidence/00-full-pytest.txt`). Dev set 44 (`evidence/dev-set.json`). Baseline replays 14 encodable / 3 faithful-only (`evidence/00-baseline-replay/`; 00393594 needed P2-D4's reproduction check).
- Stage 1: **done**. Pool, scope, batches committed (141e3bf).
- Stage 2: **done** (`evidence/02-generalise.md`). Era laws 41/42; dev 15/17 encodable; 7 in-family held-out: 3/7 encodable (target 5 missed; 9caedb92 faithful, binding > 3 anchors); regression unchanged.
- Stage 3: **done** (`evidence/03-b1.md`). Freeze d33e726. B1 0/6 (binding 3, IR 3); era-stress 0/8. Verdicts 7f82a30.
- Stage 4: **done** (`evidence/04-help-option.md`). help_option op; law 14/14; 047adef2, 0b7a9acc, 70c673d3 encodable.
- Stage 5: **done** (`evidence/05-in-family.md`). prompt op (law 15/15); 985ca165, a6e0d293, 607316f9 encodable; dev 25/46.
- Stage 6: **done** (`evidence/06-b2.md`). Freeze 7b071c9. B2 0/6 (binding 1, version 1, IR 4). Verdicts 854e158. Then P2-D12 (layout-aware harness, a56f722).
- Stage 7: **done** (`evidence/07-extensions.md`). count_value and callable_default provisional; 3d029e03 and 28082793 encodable; count-range and default-context ACCEPTED (58768b7).
- Stage 8: **done** (`evidence/08-b3.md`). Freeze 58768b7 (specs f5f92c8). B3 0/6 (binding 1, IR 5); verdicts 33d9712; 0/2 extensions confirmed.
- Stage 9: **done except 9.4** (`evidence/09-tasks.md`; B-1). Changed-line D7 (P2-D14); envvar-default excluded (P2-D15); survivor equivalent as compiled.
- Stage 10: **done** (`PHASE2_RESULTS.md`). Full suite 535 passed, 2 skipped, 1 xfailed (`evidence/10-full-pytest.txt`). ADR-R1 Phase 2 addendum and IMPLEMENTATION_STATUS research section written.

## Long-running jobs
(none running)
