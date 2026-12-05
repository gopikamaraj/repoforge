# Stage 4 — stretch

## 4.1 One hybrid task: **skipped**
Gate A failed (`03-gate-a.md`), so no item was promoted to hybrid (BLOCKERS P2). The pipeline would also need a click checkout, which this worktree lacks; making one needs web access (PR-D7).

## 4.2 Lean: **done** (port, laws, cross-check)
The frozen operation (`55ae2bc`) is ported to Lean 4.36.0, core only, in the existing `lean/` library:
- `RepoForgeIR/Ops/Wrap.lean`: `joinWith`, `go` (the greedy fill), `lines`, `wrapItem`, `render`, on `Txt` (code points) and `Txt.splitWs` (`str.split()`, Python's whole whitespace set, already in the library);
- `RepoForgeIR/Laws/Wrap.lean`: the laws;
- `WrapEval.lean`: the `wrapeval` executable, used for the cross-check.

Only the op is ported. The function surface (argument binding, F1 concatenation) stays in Python: the cross-check feeds Lean the bound arguments and the evaluated prefixes.

### Laws proved (∀ inputs, standard axioms only; `04-lean-axioms.txt`)
| Law | Theorem(s) | Axioms |
|---|---|---|
| L1 determinism | `render_deterministic` | none |
| L2 blocks (concatenation, hence permutation, of items) | `render_append` | propext |
| L3 width: every line fits, or holds at most one word | `lines_fit`, with `lineText_length` (a line's text length is its `lineLen`) | propext, Quot.sound |
| L4 words: the lines' words are the item's `str.split()` words, in order | `lines_words` | propext |
| L5 boundary: an exact fit stays on one line; one character over, with ≥ 2 words, takes ≥ 2 lines | `fits_one_line`, `over_two_lines` | propext, Quot.sound |
| L6 empty | `render_nil` | propext |

**6 of 6 laws proved.**
- No `sorry`, `admit` or `native_decide` in the three files (scanned).
- `lake build` of the op, the laws and `wrapeval` succeeds (`04-lean-build.txt`). It leaves one deprecation warning: the name `ite_cond_eq_false` in one proof step.

### Cross-check: Lean against Python (`scripts/research/promote_lean_crosscheck.py`, `promote/lean/crosscheck.json`)
| Inputs | Count | Disagreements |
|---|---|---|
| Every case of the group's items, bound through their specs (Step 3c 10, held-out Step 3b 6) | 16 | **0** |
| Seeded random inputs (seed 20261201): 0–5 items of 0–9 words from ASCII and non-ASCII letters, separated by runs drawn from Python's whole whitespace set; widths 0–50; 9 prefix forms, including a non-breaking space | 2,000 | **0** |
| **Total** | **2,016** | **0** |

Lean reproduces Python's miss on the held-out case `R2-interaction-1`, as it should: it models the frozen operation, not the task.

**What Lean does not prove:**
- that the Python interpreter equals the Lean model (the cross-check measures this; it does not prove it);
- anything about click's code;
- the function surface's argument binding.
