# `wrap_bulleted_list`: proposal

Status: **provisional** (tier promotion, Gate A). Surface: **function** (`repoforge.ir.function.FunctionSpec`), not a CLI parameter.

## What it models
A library function that renders a list of text items as wrapped, bulleted text:
- each item becomes one entry;
- the entry's first line starts with a bullet prefix, and every continuation line starts with an indent prefix;
- lines are filled greedily with whole words, up to a maximum width that counts the prefix;
- entries are joined by newlines.

**Parameters:**
- `items`: the text items;
- `max_width`;
- `bullet_prefix`;
- `indent_prefix`.

A parameter's value in a spec is a literal or a reference to one of the function's arguments (`{"arg": "width"}`). Since fix **F1** (Stage 3 calibration), a text parameter may also be a concatenation of those (`{"concat": [{"arg": "bullet"}, " "]}`). The exact wrapping rule is in `semantics.py`.

## Demand items (Stage 1, `docs/research/promote/evidence/01-demand.md`)
Group `g:text-layout:call` holds two Harbor-ACCEPTED model-led tasks, both from the local flow:
- `task:step3c:format-help-list` (Step 3c): the calibration item;
- `task:step3b:format-help-list` (Step 3b): the held-out item, chosen with seed 20261201.

Both were drafted by a local model, which wrote their rules and cases. Code rendered their tests, and Harbor checked them.

## Motivating commit
None. The demand comes from two verified model-led tasks, not from a commit of the target repository. This is the difference from the Phase 2 extensions, which were motivated by commits and accepted by commit replay. This op is accepted by the promotion gates (calibration, then the held-out item).

## Why the existing ops cannot express it
The catalogue describes **command-line parameters**:
- reading sources and resolving their precedence;
- parsing, validating and transforming values;
- reporting errors;
- help fragments.

Each op takes a parameter's value and returns a value or an error. There is no surface for a plain library function with arguments and a return value, and no op that lays out text. The nearest op, `help_fragment`, produces a structured help record rather than text, and has no wrapping.

The world engine could not map the 13 click gaps for the same reason: they are not keyword-with-check-or-transform behaviours.

## Provenance (per file)
| Part | Provenance |
|---|---|
| interface: the parameter set and the wrapping rule | **model-drafted** (`gemma4:31b`, 2 calls: 1 retry after the session's form check rejected a template answer, PR-D8; `promote/op-draft.json`). The model saw only the calibration item (PR-D6) |
| `schema.py`, `semantics.py` | human-authored, implementing the draft as written |
| `deriver.py`, `mutants.py`, `laws.py`, `__init__.py`, this file | human-authored |

One change was made after the draft: **F1**, concatenation in text values. It was forced by 6 of the calibration item's 10 cases (bullet `*` and `+`) and made before the freeze. Changes are listed in `docs/research/promote/evidence/03-gate-a.md`, each with the calibration case that forced it.
