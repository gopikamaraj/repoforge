# Regression at the freeze (commit 079af8b)

Run by `scripts/research/p1_freeze.sh` on a snapshot of `src/` at the frozen commit (`workspace/snap/src`, `PYTHONPATH`). Raw output is in `run.log`. No foreign containers were running at the start.

| Check | Target | Result |
|---|---|---|
| Calibration: conflicts-with IR tests on the hand-written reference | all pass | 91/91 (pin: 88 failed / 3 guard passed) |
| Calibration: duration IR tests on the hand-written reference | all pass | 81/81 (pin: 81 failed) |
| **Calibration total** | 172/172 | **172/172** |
| Synthesis: conflicts-with, the hand-written Step 2 tests on the synthesised patch | 27/27 | **27/27** (15 tries, determinism 100%) |
| Synthesis: duration, the hand-written tests on the synthesised patch | ≥ 27/29 | **27/29** (1 try; the 2 failures are the same Phase 0 known spec-vs-hand-test differences: `test_invalid_bounds_raise_value_error`, `test_negative_or_fractional_timedelta_is_rejected`) |
| Mutant table: six Phase 0 specs | ≤ 2 mutants without binding | **0 without binding**; every compiled mutant killed (conflicts-with 9/9, duration 13/13 + 1 equivalent, all-or-none 5/5, max-uses 9/9, key-value 5/5 + 1 equivalent, together-with 5/5) |
| Determinism | 100% | 100% for every synthesised patch |

Dev replays on the frozen code: `dev-replays.log`, which updates `evidence/replay/*.json`. They were run from the working tree at the frozen commit, which was clean and byte-identical to the snapshot. Running them under the snapshot `PYTHONPATH` failed: `replay.py` locates `workspace/` relative to its own module, and under the snapshot that resolved to `workspace/snap/workspace`. That first failed attempt is the reason for the note in `08/FROZEN`.
