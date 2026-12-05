# Extension proposal: `count_value`

Status: **provisional** (see `docs/research/phase2/evidence/07-extensions.md`). Provenance: **human-authored** (this session is the proposer; no model was called).

## What it models
The value domain and the help range item of a `count=True` option:
- The value is a non-negative integer.
- The command line gives the number of occurrences.
- A default-map, envvar or declared-default value is converted by the option's implicit `IntRange(min=0)`: an int stays an int, and a digit text becomes its int.
- The help record's bracketed extra list may include the range item `x>=0`. The library puts it after the default item and before `required`.
- Whether the item is shown is the op's `range_help` (`shown` / `hidden`), optionally enabled per option by a new Option keyword (`keyword`).

## Motivating commit
click `3d029e03` ("count help doesn't show default range type", CHANGES: "An option with `count=True` will not show "[x>=0]" in help text"). Phase 1 held-out verdict: not-yet. Phase 2 class: IR gap (count value domain, `evidence/05-in-family.md`).

## Why the existing ops cannot express it
- **Value domain.** `ParamSpec.count` makes the tokenizer count occurrences, but the case deriver samples a count option's non-command-line sources as text (`'alpha'`). The interpreter keeps them as given. The library rejects them (`'alpha' is not a valid integer range`), so 18 spec tests failed at C in Phase 1. No op says "this parameter's type is the implicit IntRange(min=0)". `validate` with a `range` predicate checks a value; it does not convert one or change what the deriver samples.
- **Help.** `help_fragment` has no range slot or key. Its `extra` keys are envvar, default, required and attr. A range item is the library's own rendering of the type, not an attribute.
- **Stopping rule.** One commit in the dev set needs it, so a core op-family entry would fail the stopping rule. That is why it is proposed as an extension.

## Package
| Part | File |
|---|---|
| schema | `schema.py` (`Args`: `range_help`, `keyword`, `keyword_effect`) |
| semantics | `semantics.py` (`convert`, `help_items`) |
| laws | `laws.py` + `tests/research/test_extensions.py` (Hypothesis) |
| deriver | `deriver.py` (samples 1..3, `-v` × n tokens, config/env/default cases) |
| mutation operators | `mutants.py` (`flip-range-help`, `drop-keyword-effect`) |
| click binding | `src/repoforge/adapters/click_bindings/extensions/count_value.py` |

## Not modelled
- Range errors (negative or non-numeric values) are outside the IR.
- Range items of explicit `IntRange` / `FloatRange` types.
- `count` with `max` (a closed range).
