# Stage 2 — the operation `wrap_bulleted_list`

**Package:** `src/repoforge/ir/extensions/wrap_bulleted_list/`:
- `schema.py`, `semantics.py`, `deriver.py`, `mutants.py`, `laws.py`;
- `PROPOSAL.md`, `__init__.py`.

**New surface:** `src/repoforge/ir/function.py`. A `FunctionSpec` is a pure API function whose return value one extension op computes, with Python's argument binding rules. Function-surface ops are registered in `repoforge.ir.extensions.FUNCTION_NAMES`, apart from the CLI-parameter extensions (`NAMES`), because they have no CLI binding yet (that is Gate B).

## How the interface was made (PR-D6)
- **The interface was drafted by the model.** `gemma4:31b` drafted it in 2 calls (1 retry, PR-D8) (`scripts/research/promote_draft_op.py`; answer in `promote/op-draft.json`). It saw only the calibration item: Step 3c's signature, rules and 10 cases, plus a generality requirement that names no other item.
- **The draft:**
  - parameters `items`, `max_width`, `bullet_prefix`, `indent_prefix`;
  - each value is a literal or an argument reference;
  - greedy fill of whole words, width counting the prefix, words never broken, items joined by newlines, an empty list giving `""`.
- **The implementation:** written by hand, exactly as drafted. This version is **v0**.
- **PR-D8, the prompt's own constraint:** the question required each value to be a literal or one argument. The model's first answer used a template, `"{bullet} "`; the session's form check rejected it, and the retry gave the literal `"- "`. v0's missing concatenation therefore comes from the session's constraint, not from the model.

## Parts
| Part | What | Provenance |
|---|---|---|
| IR schema | `Args(items, max_width, bullet_prefix, indent_prefix)`; values are literals or `{"arg": name}` | model-drafted interface, human-authored code |
| semantics | `wrap_item`, `render`, `evaluate`: pure, no repository import (checked by a test) | model-drafted rule, human-authored code |
| laws | L1 determinism, L2 order (items render as independent blocks that concatenate and permute), L3 width, L4 words preserved, L5 boundary (exact fit vs one under), L6 empty | human-authored |
| deriver | 11 boundary calls: empty list, short item, several items, collapsed whitespace, no words, exact fit, one over, multi-line, long word, smallest width, mixed items | human-authored |
| mutation operators | `same-prefix` (continuation repeats the bullet prefix), `no-continuation-indent`, `ignore-width` (the width argument replaced by 78); each is observed by at least one derived case (tested) | human-authored |

## Runs (no model, no network)
`tests/research/test_promote_wrap.py`: **10 passed** (`02-laws-v0.txt`):
- 6 laws (150–200 Hypothesis examples each);
- the deriver;
- the mutants;
- argument binding;
- package completeness and no target import.

**One law statement was corrected during the first run.** Hypothesis found that an item with no words renders as its bare prefix, which can be wider than `max_width` (`x=''`, `w=1`). That is the drafted rule. L3's exception now covers a line with at most one word; the semantics were not changed.

## A first calibration check (recorded as Stage 3's "before")
The model's own spec for Step 3c binds `bullet_prefix` to the literal `"- "`, because a value can only be a literal or one argument, and Step 3c's first line is the `bullet` argument plus a space. On Step 3c's case table this gives **4 of 10** (`promote/calibration/v0-step3c-format-help-list.json`). Stage 3 triages it.
