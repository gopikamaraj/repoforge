# Specgen Stage 0: inventory

Pin: click 8.5.1 (cf19179). Branch `research/specgen` = `research/lean` + `research/phase5` (merged, `MERGE_NOTES.md`). The tables are read from code (`repoforge.ir.models`, `adapters/click_bindings`, `advisor/create.py`, `lean/`, the contracts and `docs/evidence/step3/study.json`), not from memory.

## 1. The catalogue: typed signatures

The output and input kinds come from `models.OUTPUT_KIND` and `INPUT_KINDS`; the fields from `FIELDS_BY_OP`.

| Op | Output | Consumes (`after`) | Can fail | Fields it offers an error | Parameters it needs |
|---|---|---|---|---|---|
| `read_source` | RAW | – | no | – | param, source ∈ {cli, env, config, default} |
| `resolve_precedence` | SOURCED | RAW of the same param | no | – | param, order (a permutation of the sources read) |
| `activate` | RAW | RAW | no | – | param (flag), env rule |
| `parse` | VALUE | RAW / SOURCED / VALUE | yes | param.opts, raw.repr, raw.str | param, grammar (number_with_units, list_with_separator, key_value) |
| `transform` | VALUE | SOURCED / VALUE | no | – | param, fn ∈ {lower, strip, clamp} |
| `validate` | VALUE | SOURCED / VALUE | yes | bound, choices, count, limit, param.opts, raw.*, value.* (by predicate) | param, predicate ∈ {range, one_of, regex, length, required} |
| `accumulate` | SOURCED | SOURCED | yes (when max_count) | count, limit, param.opts | param (multiple/count), max_count, inclusive, count_sources |
| `conflict` | CHECK | SOURCED / VALUE | yes | first.opts, second.opts | params (≥2), symmetric, explicit_sources |
| `require_together` | CHECK | SOURCED / VALUE | yes | first.opts, given.opts, missing.opts | params (≥2), explicit_sources |
| `merge` | SOURCED | SOURCED / VALUE | yes (policy error) | first.opts, second.opts | dest, params, policy, by_source |
| `record_state` | STATE | SOURCED / VALUE | no | – | param |
| `format_error` | ERROR | (reached by `on_error`) | no | – | error_class ∈ {usage, bad_parameter}, template, fields, exit_code |
| `declare_check` | DECL | – | – (declaration phase) | – | when tests, error_class ∈ {TypeError, ValueError}, template |
| `help_fragment` | HELP | – | no | – | slot ∈ {names, help, extra, hidden}, key, attr, template |
| `help_option` / `prompt` | HELP / RAW | – | no | – | era settings |
| `extension` | EXT | – | – | – | ext (count_value, callable_default), args |

**What can feed what** (typed edges): RAW → `resolve_precedence` / `parse` / `activate`; SOURCED → `parse`, `transform`, `validate`, `accumulate`, `conflict`, `require_together`, `merge`, `record_state`; VALUE → `parse`, `transform`, `validate`, `conflict`, `require_together`, `merge`, `record_state`. Every op that can fail needs `on_error` → a `format_error` whose placeholders are exactly its fields, each offered by every op routed to it.

## 2. Per op: code and Lean coverage

| Op | Deterministic binding (`click_bindings`) | Phase 5 candidate kinds that create its code | Lean (`research/lean`) |
|---|---|---|---|
| `read_source` / `resolve_precedence` (standard order) | yes (`precedence_units`) | `reorder` (no accepted patch uses it) | yes |
| `resolve_precedence` (one param's order flipped) | binding only for an envvar-first style keyword | none (flip-precedence mutants do not compile, P5) | yes |
| `activate` | yes (`activate_units`) | – | yes (env rule only) |
| `parse` list_with_separator / key_value | yes (`new_type_unit`, key_value type) | – | yes |
| `parse` number_with_units | yes (duration's `new_type_unit`) | – | **no** |
| `transform` | – | `transform-attr` (lower, strip, clamp) | **no** (not modelled; no certified task used it) |
| `validate` range / length / one_of / regex | `option_check_unit` (range/length on Option) | `new-kwarg` + `check-attr` | yes (range, length, one_of, regex `[A]+`, required) |
| `accumulate` | `option_check_unit` | `check-attr` | yes |
| `conflict` / `require_together` | `cross_check_unit`, `command_api_unit` | – | yes |
| `merge` | `merge_units` | – | defined, not in `eval` |
| `record_state` | – (no code: an observation) | – | yes (no effect) |
| `format_error` | message expressions in each unit | the message is part of `check-attr` | yes (template id plus arguments) |
| `declare_check` | `declare_units` | – | yes (no placeholders, no decls_rule) |
| `help_fragment` extra | `help_units`, `argument_help_units` | `help-append` | yes (record level) |
| `help_option` / `prompt` | `help_option_units`, `prompt_units` | – | **no** |
| `extension` | its own bindings | – | **no** (out of scope) |
| new keyword (`api: new_parameter`) | `api_param_unit` | `new-kwarg`, `class-attr`, `module-const` | n/a (code only) |

## 3. The coverage grid

**Axes** (`generation/planner.py`):
- task type: feature, change, bugfix;
- area: the adapter's areas;
- primary rule kind: the contract rule kinds;
- API surface: new-parameter, new-type, new-function, changed-behaviour;
- rule count: 1–3.

A feature adds API; a change or bugfix changes behaviour.

**Areas** (from `study.json`): core-context, core-parsing, decorators, error-reporting, help-formatting, shell-completion, termui, testing, types.

**Cells the existing tasks occupy** (type / area / API surface / rule kinds, from each contract's `[task.variation]`):

| Task | Type | Area | Surface | Rule kinds |
|---|---|---|---|---|
| the 11, plus together-with, envvar-default, conflicts-with (IR) | feature or change | core-parsing (key-value: types) | new-parameter (key-value: new-type) | cross-parameter, error-format, output-format, parsing, source-precedence, boundary, compatibility, state |
| Phase 5: variadic-min, count-cap, value-pattern, max-value, strip-length, argument-lowercase | feature | core-parsing | new-parameter | boundary, error-format, source-precedence (count-cap and max-value also output-format; strip-length and argument-lowercase parsing) |
| Step 2: conflicts-with, duration, envvar-error-hint, invoke-parameter-source, metavar-ellipsis | feature, bugfix, change | core-parsing, types, error-reporting, core-context, help-formatting | new-parameter, new-type, changed-behaviour | – |
| Step 3/3b generated: format-help-list, format-test-result, missing-prerequisite-error, pass-meta-key-factory | feature, change | help-formatting, testing, error-reporting, decorators | new-function, new-type, new-parameter | – |

Every IR task is in **feature / core-parsing / new-parameter** (key-value and duration: types / new-type). The IR's operations all act on a command's parameters, so the IR reaches the parsing and help areas only (§5).

## 4. API surfaces a new feature can attach to (`study.json`)

| Owner | Existing keyword parameters at the pin |
|---|---|
| `Option` | param_decls, show_default, prompt, confirmation_prompt, prompt_required, hide_input, is_flag, flag_value, multiple, count, allow_from_autoenv, type, help, hidden, show_choices, show_envvar, deprecated |
| `Argument` | param_decls, required, help |
| `Parameter` (base of both) | param_decls, type, required, default, callback, nargs, multiple, metavar, expose_value, is_eager, envvar, shell_complete, deprecated, help |
| `Command` | name, context_settings, callback, params, help, epilog, short_help, options_metavar, add_help_option, no_args_is_help, hidden, deprecated |
| `Context` | command, parent, info_name, obj, auto_envvar_prefix, default_map, terminal_width, max_content_width, resilient_parsing, allow_extra_args, allow_interspersed_args, ignore_unknown_options, help_option_names, token_normalize_func, color, show_default |

The new keywords the existing tasks added (they are taken at the generator's novelty check):
- max_uses, min_uses, hint, example, env_presence, envvar_first, all_or_none, conflicts_with, together_with;
- show_count_range, show_envvar on Argument, min_values, max_count, value_pattern, max_value, strip, max_length, lowercase.

## 5. What the touched functions say about duplicates (D7, function level)

These are the functions each existing reference patch touches (`packaging.variation.measure` on the 30 contracts). A new keyword task touches `{Owner.__init__, <site>}`, and D7 is the Jaccard of these sets. The pairs already taken:

| Pair | Taken by |
|---|---|
| `Option.__init__` + `Parameter.process_value` | count-cap |
| `Option.__init__` + `Option.process_value` | strip-length; max-uses also adds `to_info_dict` |
| `Argument.__init__` + `Parameter.process_value` | variadic-min, argument-lowercase |
| `Parameter.__init__` + `Parameter.process_value` | value-pattern, which also adds `<module>` |
| `Option.__init__` + `Option.get_help_record` | option-example, option-hint |
| `Argument.__init__` + `Argument.get_help_record` | argument-hint, argument-envvar-help |
| `Option.__init__` + `Option.get_help_extra` | count-range |
| `Option.__init__` + `Option.value_from_envvar` | env-presence |
| `Option.__init__` + `Parameter.consume_value` | envvar-first |
| `Command.__init__` + `Command._check_*` + `Command.parse_args` | all-or-none, conflicts-with, together-with |

So the generator cannot get novelty from a new keyword name alone: the same shape at the same site scores D7 = 1.0. It must come from shapes whose code lands on a different pair. That is a property of what the spec makes the code do, and the enumerator's duplicate filter (Stage 1, filter 6) predicts it from the bindings and the candidate generator's locate list.
