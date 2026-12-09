# Extension proposal: `callable_default`

Status: **provisional** (see `docs/research/phase2/evidence/07-extensions.md`). Provenance: **human-authored** (this session is the proposer; no model was called).

## What it models
A declared default that is a callable: a plain function, or an object with `__call__` and `__str__`.
- **Value.** When the declared default is used, the library calls the callable. Whether it passes the context is the `pass_ctx` rule (the pin: never). The value is the callable's return value.
- **Help.** A shown default is read without calling. A function shows as `(dynamic)`. An object shows as `(dynamic)` or as its `__str__`, per the `help_object` rule (the pin: `__str__`).

## Motivating commit
click `28082793` ("Allow a callable default to have its own string representation"; CHANGES: "A callable default value can customize its help text by overriding `__str__` instead of always showing `(dynamic)`").
- Phase 1 held-out: no spec ("the value domain has no callable objects").
- Phase 2 class: IR gap.
- A second dev singleton with a callable value is `546f2851` (a callable `flag_value`). It is a different capability (flag activation instantiating a class) and is not claimed.

## Why the existing ops cannot express it
- A spec's `default` is a YAML literal, so the IR's value domain has no callables.
- The interpreter would need to know that the default is *called* and with which arguments.
- The help oracle would need to render a callable that is *not* called.
- The renderer would need to declare a callable in the fixture.
- Expressing the rule with existing ops was attempted in Phase 1 (`08-heldout.md`) and failed. One dev commit needs it, so it is proposed as an extension.

## Package
| Part | File |
|---|---|
| schema | `schema.py` (`Args`: form, params, returns, returns_ctx, text, help_object, pass_ctx) |
| semantics | `semantics.py` (`raw`, `default_text`, `passes_ctx`) |
| laws | `laws.py` + `tests/research/test_extensions.py` (Hypothesis) |
| deriver | `deriver.py` (called / overridden cases) |
| mutation operators | `mutants.py` (`flip-help-object`, `alter-pass-ctx`) |
| click binding | `src/repoforge/adapters/click_bindings/extensions/callable_default.py` (renders the callables; edits the help test and the call site) |

## Not modelled
- A callable that raises.
- Callables for `flag_value`.
- Callables on arguments.
- A callable default read through `default_map`.
