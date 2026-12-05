# Stage 4: the binding-gap benchmark

**Set (`benchmark.json`).**
- The Phase 2 blind commits classed *binding*: 985ca165, 94cc293e and d314f45b (B1), f1a41de4 (B2), 32eec714 (B3).
- The Phase 1 held-out commit that was faithful but not encodable: 9caedb92.
- The era-stress commit classed binding or version: 81930b58.

Each one was replayed at its parent with the full ladder (bindings, then search, then the model; `--model`). The replay's acceptance is unchanged:
- the spec's tests pass on the patched parent;
- upstream fail-to-pass passes;
- no regression in the parent suite (P2-D4).

Records: `04/replay/<sha8>.json`, and the accepted patches are `04/replay/<sha8>.diff`.

## Result
| commit | title | verdict | rung | rounds / calls | line overlap with upstream |
|---|---|---|---|---|---|
| 32eec714 | A string show_default is shown even when the default is None | **encodable** | llm | 1 / 1 | 0.333 |
| f1a41de4 | A boolean flag's help default is shown as the flag name | **encodable** | llm | 3 / 3 | 0.2 |
| 985ca165 | An invalid default does not prevent showing help | **encodable** | deterministic (Phase 2 Stage 5 hand binding) | – | **1.0, possibly-recalled** |
| 94cc293e | A tuple default of a multiple option is its list of values | faithful-only | unresolved | 4 / 4 | – |
| d314f45b | An option given without its value uses flag_value | faithful-only | unresolved | 2 / 2, then a repeated prompt (after P3-D17 and P3-D18) | – |
| 9caedb92 | A flag's envvar is parsed as a boolean and reconciled with flag_value | faithful-only | unresolved | 3 / 3, then a repeated prompt | – |
| 81930b58 | Count options and integer ranges (click 0.x) | not-yet | unresolved | 4 / 4 | – |

**Phase 2 binding-class commits (5).**
- Encodable: **3/5**.
- Excluding possibly-recalled: **2/5**. Both are model-written patches, accepted in 1 and 3 rounds, with 0.333 and 0.2 overlap.

**Target: at least 3 of the Phase 2 binding-class commits encodable, excluding possibly-recalled. Missed: 2.**

985ca165 was already encodable before Phase 3. Its patch comes from a deterministic binding written by hand in Phase 2 Stage 5, after that commit had been seen. The overlap flag applies to every encodable patch whatever its rung (P3-D21), so it is excluded. Even counted, its credit would go to a hand binding, not to the model rung.

## How the failures fail
| commit | round outcomes |
|---|---|
| 94cc293e | malformed (unterminated: cut at the output cap), then three rounds of tests failed, each on the same first case `test_tag_src_cli_only_c001` |
| d314f45b | first run: the empty binding patch never reached the model (fixed, P3-D17). Second: the model edited `parser.py`, which was not in context (fixed, P3-D18). Third: tests failed twice on `test_name_act_bare_before_option_c009`, then a repeated prompt |
| 9caedb92 | did not apply ×3 (a SEARCH text not in the file), then a repeated prompt |
| 81930b58 | did not apply, then malformed ×3 (an unterminated block, an edit to `types.py` which was not in context, a stray `>>>>>>> REPLACE`). Rounds 2–4 each stopped at the 6,000-token output cap (P3-D20). It is a binding gap that is also a version gap: click 0.x has no `count=` keyword |

None failed on the leak check: every prompt was checked, with 10–105 forbidden lines per commit and 0 hits.

## Contamination
Line overlap is the share of the patch's added lines (whitespace-normalised, blank and comment lines dropped) that are also added lines of the upstream diff.
- The two model-written patches: 0.333 (1 of 3 lines) and 0.2 (1 of 5). The shared lines are short and generic (a `return` line, a condition).
- The deterministic patch of 985ca165: 1.0 (12 of 12). It was written to reproduce that commit.

## Cost
| | value |
|---|---|
| model calls | 21 (including the d314f45b re-runs) |
| tokens in / out | 333,948 / 34,201 |
| model seconds | 309 |
| calls per model-written encodable patch | 21 / 2 = 10.5 |

## Notes
- Two model-written encodable patches, f1a41de4 and 32eec714, close binding gaps that Phase 2 left open, with no hand binding.
- The d314f45b re-runs led to P3-D17 and P3-D18, two adapter or ladder causes that would have hidden any model ability on parser-level commits. With both fixed, the model still did not solve it.
