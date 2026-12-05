# Stage 4: click bindings and golden synthesis

**Question:** compile `conflicts-with` and `duration` from their IR through hand-written click bindings, with holes filled by enumerative search and no model. Then run **Step 2's hand-written feature tests**, written independently of the IR, against the synthesised patches.

## Machinery
- **Bindings:** `src/repoforge/adapters/click_bindings/bindings.py`. Templates have `<<hole>>` markers and anchors:

  | Template | Anchor |
  |---|---|
  | API keyword on `Option` | `Option.__init__` `**attrs`, the `super().__init__` call, the final `return` of `Option.to_info_dict` |
  | cross-parameter check (conflict / require_together) | a new `Command._check_<api>`, called from `Command.parse_args` |
  | per-option checks (accumulate / length) | `Option.process_value` |
  | new `ParamType` | after `class DateTime` in `types.py`, plus a sorted `from .types import X as X` re-export |

- **Edits:** `click_bindings/edits.py`. Each target file is parsed with libcst, edited as a tree and printed back. Snippets are parsed by libcst before use. There is no string surgery on click's files.
- **Search:** `src/repoforge/synth/compile.py`.
  - Candidate fillings are tried in `itertools.product` order. Each filling is applied to a copy of the pristine sources; the changed files must compile, and the feature's **public IR cases** (1 per rule) must pass under pytest + CliRunner, run locally against the patched sources. The first filling that passes wins.
  - The final edits are written into a pristine git worktree of the pin, and the patch is `git diff`.
- **Script:** `scripts/research/stage4_golden.py`. Raw outputs are in `evidence/04/<id>/{reference.diff, synthesis.json, hand-tests/, ir-tests/, summary.json}`.

## Holes and how they were filled

| Feature | Unit | Hole | Candidates (source) | Chosen | Position | Rung |
|---|---|---|---|---|---|---|
| conflicts-with | check:conflicts_with | raise | 2 (click helpers raising a usage error: `raise UsageError(msg, ctx=ctx)`, `ctx.fail(msg)`) | `raise UsageError(msg, ctx=ctx)` | 1 | search |
| conflicts-with | check:conflicts_with | ctx | 3 (parameters of `Command.parse_args`: `self`, `ctx`, `args`) | `ctx` | 2 | search |
| conflicts-with | check:conflicts_with | index | 10 (every statement boundary of `Command.parse_args`) | 4 (directly after the parameter-processing loop) | 5 | search |
| conflicts-with | api:conflicts_with | (template, no holes) | — | template | — | deterministic |
| duration | type:Duration | raise_bad_parameter | 2 (`self.fail(msg, param, ctx)`, `raise BadParameter(...)`) | `self.fail(msg, param, ctx)` | 1 | search |

- **conflicts-with:** 15 fillings tried, 25.1 s.
  - Tries 1–10: `ctx=self` fails at every index.
  - Tries 11–14: `ctx` placed before the processing loop fails, because no source is set yet.
  - Try 15 passes. The search independently chose the insertion point the hand-written reference uses.
- **duration:** 1 filling tried, 1.7 s.
- **Determinism ratio:** 100% for both features (0 unresolved holes). The full try log is in each `synthesis.json`.

## Step 2's hand-written feature tests against the synthesised patches (Docker, `research-click-env:8.5.1`)

| Feature | Hand-written tests passing | Failing | IR-generated tests (Stage 3) passing |
|---|---|---|---|
| conflicts-with | **27 / 27** (23 functions; parametrised cases counted) | — | 91 / 91 |
| duration | **27 / 29** | `test_invalid_bounds_raise_value_error`, `test_negative_or_fractional_timedelta_is_rejected` | 81 / 81 |

Both duration failures are rules the golden spec lists under `unexpressed` because the catalogue cannot state them:
- **constructor `ValueError`:** declaration-time validation;
- **rejecting negative or fractional `timedelta` inputs:** typed, non-text inputs.

The synthesiser had no way to know them, so failing these tests is the expected, honest outcome. RQ1 predicted exactly these two failures, and no others.

### Honesty notes: what made conflicts-with reach 27/27

Some of the passing hand-written tests check rules that are *not* in the IR's operations:
- **Binding conventions** (`bindings.py` docstring). They apply to every cross-parameter check, are not derived from this spec, and were written by this session after reading the Step 2 task:
  - raise `TypeError` for names that are not other options;
  - skip under `ctx.resilient_parsing`.

  They account for `test_invalid_conflict_name_raises_type_error[*]` (3 cases) and `test_resilient_parsing_skips_the_check` (1).
- **API metadata in the IR** (`api[].info_dict`, single-string normalisation in the names template): `test_info_dict_lists_conflicts_only_when_declared` and `test_single_string_is_one_name`.
- **Natural consequences of the binding's placement**, not separately designed:
  - eager `--help` exits before `parse_args` reaches the check;
  - each command checks only its own params;
  - `PROMPT` is not in the explicit-source set.

  These cover `test_help_still_works_with_conflicting_options`, `test_conflict_inside_group_subcommand` and `test_prompted_value_never_conflicts`.

Without the two conventions, the expected count would be 23 / 27.

## Patch size (non-blank changed lines)

| Feature | Step 2 hand-written reference | Synthesised |
|---|---|---|
| conflicts-with | +54 / −0 | +36 / −0 |
| duration | +115 / −0 | +80 / −0 |

The synthesised patches are shorter mainly because they have no docstring or `versionadded` prose and no `TypedDict` for info dicts.

**Style gaps a reviewer would notice:**
- `import re` is placed after the `gettext` imports, not in isort order;
- one long `raise UsageError(...)` line exceeds 88 columns;
- there is no blank line before the inserted call.

None of these change behaviour.
