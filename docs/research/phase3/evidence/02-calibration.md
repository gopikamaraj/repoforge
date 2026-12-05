# Stage 2: calibration, model only (bindings and search off)

Model `gemma4:26b` (local; P3-D1). Every patch below was written by the model and accepted only by running code: the interpreter-derived tests in the rung, then the replay's checks (spec tests on the patched parent, upstream fail-to-pass, the parent suite with P2-D4's reproduction rule).

## Result
| | format 1 (`02-format1/`) | **format 2 (`02/`), reported** | either run |
|---|---|---|---|
| dev specs oracle-accepted (in at most 4 rounds) | 12/27 (44%) | **10/27 (37%)** | 13/27 |
| of those, **encodable** (also upstream fail-to-pass + no regression) | 9 | **10** | 11 |
| oracle-accepted but regressions in the parent suite | 3 (047adef2: 22, 70c673d3: 1, 985ca165: 1) | 0 | – |
| rounds needed (accepted) | 1×8, 2, 3, 3, 4 | 1×9, 2 | |
| backend calls | 65 | 66 | |
| tokens in / out | 1,128,689 / 87,868 | 1,133,758 / 130,557 | |
| model seconds | 822 | 1,319 | |
| runs stopped on a repeated prompt (P3-D7) | 8 | 6 | |
| golden: conflicts-with hand tests | no patch (malformed, `/app` paths, P3-D9) | **no patch** (3 SEARCH texts not in the file) | hand bindings: 27/27 |
| golden: duration hand tests | no patch | **no patch** (tests failed, then SEARCH not in the file) | hand bindings: 27/29 |

**Target: at least 70% oracle-accepted within 4 rounds. Missed: 37% (format 2), 44% (format 1), 48% in either run.**

Why the two runs differ:
- Format 2 (P3-D12) removed the most common format failure: several blocks under one `FILE:` line. Malformed rounds fell from 35 to 22, and did-not-apply rounds rose from 4 to 14.
- The model is not deterministic on long prompts (P3-D16), so a single run per spec is a sample, not a fixed value. Format 1 accepted 047adef2, 70c673d3 and a6e0d293, which format 2 did not. Format 2 accepted 2c70a0c1 and turned 985ca165's patch from regressing to encodable.

Leak checks: every prompt was checked before it was sent. In format 2, one prompt was refused (271effb3, round 2): the hit was the model's own round-1 signature line, the reason for P3-D15. 271effb3 was re-run after the fix, see below.

## Per spec (format 2; format 1 in `02-format1/replay/`)
| spec | format 1 | format 2 |
|---|---|---|
| 00393594 | no patch (4 rounds) | no patch (4 rounds) |
| 047adef2 | faithful-only: accepted in 3 rounds, 22 regressions | no patch (4 rounds) |
| 06847da9 | no patch (4 rounds) | no patch (4 rounds) |
| 0b7a9acc | no patch (4 rounds) | no patch (4 rounds) |
| 0f71fe77 | no patch (repeated prompt) | no patch (repeated prompt) |
| 144f3701 | no patch (4 rounds) | no patch (4 rounds) |
| 17874977 | no patch (4 rounds) | no patch (repeated prompt) |
| 1b0e19f5 | **encodable** (4 rounds, overlap 0.0) | **encodable** (1 round, 0.0) |
| 271effb3 | no patch (repeated prompt) | refused by the leak check (P3-D15), re-run below |
| 28082793 | no patch (4 rounds) | no patch (4 rounds) |
| 2c70a0c1 | no patch (repeated prompt) | **encodable** (1 round, 0.0) |
| 2cc7244b | **encodable** (1 round, 0.5) | **encodable** (1 round, 0.5) |
| 3d029e03 | **encodable** (2 rounds, 0.0) | **encodable** (1 round, 0.0) |
| 4271fe28 | no patch (repeated prompt) | no patch (repeated prompt) |
| 607316f9 | no patch (repeated prompt) | no patch (4 rounds) |
| 61f8101f | **encodable** (1 round, 0.0) | **encodable** (2 rounds, 0.0) |
| 6c4a77ba | no patch (repeated prompt) | no patch (repeated prompt) |
| 70c673d3 | faithful-only: accepted in 1 round, 1 regression | no patch (repeated prompt) |
| 8967b81b | **encodable** (3 rounds, 0.333) | **encodable** (1 round, 0.333) |
| 985ca165 | faithful-only: accepted in 1 round, 1 regression | **encodable** (1 round, 0.286) |
| a6e0d293 | **encodable** (1 round, 0.0) | no patch (4 rounds) |
| aa6f3601 | no patch (4 rounds) | no patch (4 rounds) |
| b36e3ede | no patch (repeated prompt) | no patch (4 rounds) |
| bb7be1f6 | **encodable** (1 round, **1.0: possibly-recalled**; a revert) | **encodable** (1 round, **1.0**) |
| bf1e8be9 | **encodable** (1 round, 0.125) | **encodable** (1 round, 0.0) |
| c653ec82 | no patch (repeated prompt) | no patch (repeated prompt) |
| daa2d8e4 | **encodable** (1 round, 0.25) | **encodable** (1 round, 0.25) |

## Contamination (line overlap with the upstream diff)
The overlap of each accepted patch is the share of its added lines (whitespace-normalised, blank and comment lines dropped) that are also added lines of the upstream diff. Format 2's ten accepted patches: 0.0 ×5, 0.25, 0.286, 0.333, 0.5, 1.0. Only **bb7be1f6** is over 0.8, so it is flagged `possibly-recalled`. It is a revert commit, so its "upstream" lines are the parent's own earlier code, which the model can read in context. **Excluding it: 9/27 encodable.**

## What fails
Format 2's 17 unaccepted specs:
- 11 ran out of 4 rounds;
- 6 stopped on a repeated prompt (the same rejected answer twice).

Round outcomes, format 2:

| outcome | rounds |
|---|---|
| tests failed | 20 |
| malformed | 22 (mostly the model's own commentary, "Wait, I see …", between blocks) |
| did not apply (a SEARCH text not in the file, e.g. lines merged from two places) | 14 |
| accepted | 10 |

The hand-bound golden tasks need coordinated edits at three or more sites (conflicts-with: Option keyword, info dict, Command check, parse_args call). The model could not produce a SEARCH text that applies for all of them in 3–4 rounds.
