# v1.9 design: extending the spec language from click's world-engine gaps

Source of demand: `docs/research/world/WORLD_RESULTS.md`, `docs/research/world/evidence/05-gaps.md` and `07-tasks.md`, and the gap data in `world/gaps/click.json` (pin 8.5.1, `cf19179e`). Every operation below is factory engineering, written in code. **No task spec is written here.** Specs come only from `factory run`: a chooser picks from code-made lists and code assembles the spec (Principle 1).

## 1. Click's eligible gaps and what blocks each

The world engine ranked 13 eligible click gaps. Stage 7 of that run asked the model which catalogue behaviour each gap lacked, from a fixed list; the answers were loose (07-tasks.md says so). This table keeps the model's label and adds this design's reading: which gap a new operation really answers, from the gap's evidence and scenario.

| Rank | Gap id | Gap | Model's missing label | Answered in v1.9 by |
|---|---|---|---|---|
| 1 | `scn:restrict-values-to-custom-enums:536dc332` | restrict values to custom enums | `validate:enum-of-values` | already `one_of` (set B); value mapping: **E5** |
| 2 | `scn:setting-default-values-for-processed-options:b56b1ebb` | default as the starting value of a processed option | `default:conditional-or-computed` | **E3** (`default-extend`) |
| 3 | `scn:customize-rendered-command-links:d6e62e85` | customise rendered command links | `source:file-or-config` | none: documentation generation, not input handling |
| 4 | `scn:disable-all-completion-descriptions:eefd2ffe` | disable completion descriptions | `source:file-or-config` | none: shell completion |
| 5 | `scn:support-foreign-enum-values:d2bf4eed` | map input strings to enum values defined elsewhere | `parse:structured-value` | **E5** (`value-map`) |
| 6 | `scn:enforce-mandatory-individual-flags:42aec1a6` | mark one flag as mandatory | `source:file-or-config` | **E4** (`required-message`: a mandatory option with its own error message); `required` itself exists |
| 7 | `scn:combine-multiple-argument-validation-rules:c970d9ec` | combine validation rules on arguments | `structure:nested-or-subcommand` | already (set B, new types with 2–3 rules); **E2** adds the command-group level |
| 8 | `scn:flag-value-file-completion-with-extensions:675750d2` | restrict a flag's file values to extensions | `validate:custom-predicate` | **E6** (`extensions`) |
| 9 | `scn:customize-documentation-output-via-callbacks:37e642bc` | documentation callbacks | `source:file-or-config` | none: documentation generation |
| 10 | `scn:inheriting-arguments-from-parent-parsers:1bcba855` | inherit arguments and defaults from a parent | `source:file-or-config` | **E1** (`config-section`, `config-key`) and **E2** (`pass-down`) |
| 11 | `cap:command-line-parsing:enabling-suggestions-for-mistyped-inputs` | suggestions for mistyped input | `structure:nested-or-subcommand` | none: click 8.5.1 already suggests mistyped commands and options (`NoSuchCommand`/`NoSuchOption` possibilities, `exceptions.py:254`); the gap's "absent" is one of the mechanical check's synonym misses |
| 12 | `cap:command-line-parsing:reporting-errors-during-argument-creation-or-usage` | report errors when declaring or using arguments | `error:message-customisation` | **E4** (`messages`) |
| 13 | `cap:command-line-parsing:prepend-content-to-rendered-files` | prepend content to rendered files | `source:file-or-config` | none: documentation generation |

**Enum-of-values is partly covered by `one_of`.**
- **Covered:** membership, case-sensitive or not, with the allowed values listed in the error (`choices`, `choices.repr`). Set B's `colorname`, `lowercasedcolorname` and the other one-of tasks use this.
- **Not covered:** turning the accepted text into a different value, the enum member. Clap's foreign enums and argparse's `type=Enum` do that. E5 adds it.
- **In short:** about half the capability: the check, not the mapping.

Four gaps (3, 4, 9, 13) are documentation or completion work. No input-handling operation answers them, and the design does not pretend one does. Gap 11 is already in click. The other eight are answered, two of them (1, 7) already by set B.

## 2. Shared rules for every extension

- **Typed IR.** Each extension adds an operation kind (or a predicate or grammar kind) to `src/repoforge/ir/models.py`, under `V19_OP_KINDS`, so existing specs keep parsing byte-identically. Existing literals are reused where they fit: `Source` (`config` is the default map), `kind` (option, argument), the `format_error` field library, `bad_parameter`/`usage` error classes.
- **Interpreter.** The semantics are total (every input gives a value, an error or `Unsupported` outside the invocation model) and deterministic (no randomness, no time, no I/O). A spec without the new op runs exactly as before: every new branch is guarded by the op's presence.
- **Cases.** The deriver adds the boundary cases and the precedence orderings listed per extension. Each expected answer is the interpreter's.
- **Reference code.** Hand-written click bindings with named holes, filled by the existing enumerative search (`synth/compile.py`), applied with libcst at the anchors listed. No model writes code.
- **Mutants.** Each mutant operator breaks one named rule. `strength.wrong_candidates` keeps those that are not equivalent, and the build keeps those that fail at least 3 feature tests.
- **Instruction.** One numbered rule line per behavioural op, written from the spec (`synth/instruction.py`). The leak check and `gates.instruction_problems` apply unchanged.
- **Lean.** A Lean model of the op in `lean/RepoForgeIR`, its translation in `spec_to_lean.py`, laws proved for all inputs (core Lean; no `sorry`, `admit`, `native_decide` or new axioms), and the crosscheck of at least 1,000 seeded inputs against the interpreter.
- **Chooser menus.** New rules join `intent/menu.py` with their slots, name stems and templates. The model's schema and the heuristic ranking read the same lists.
- **Gaps.** `gates.GAP_FIT` gains one entry per answered gap, saying which rule must be present.
- **Effect tags.** None of the ops reads files, the network or processes. "Configuration" means the context's default map (an in-memory mapping), so `gates.code_problems` (no `open(`, no subprocess) still holds.

## 3. E1 — `source:file-or-config`: `config_lookup`

**Behaviour family:** source (configuration). **Gaps unlocked:** `scn:inheriting-arguments-from-parent-parsers:1bcba855`. argparse's parents share arguments and their defaults. Here a parent section of the configuration supplies a value that many commands inherit, and a key path lets an option read a shared value.

**IR.** A new op kind `config_lookup`:

```python
class ConfigLookup(_Op):
    op: Literal["config_lookup"]
    param: str
    path: tuple[str, ...] = ()          # key path into the default map; () = not used
    section: str | None = None          # a parent section whose entry for the parameter is inherited
    order: Literal["path-first", "section-first"] = "path-first"
    own_entry: Literal["last", "first"] = "last"   # "first": a wrong solution's reading only
    split_path: bool = True                       # False: a wrong solution's reading only
```

It reuses `Source = "config"` (click's `ParameterSource.DEFAULT_MAP`) and the standard order cli > env > config > default. `OUTPUT_KIND` is `RAW`; it consumes nothing.

**Interpreter.** The config source of a parameter with a `config_lookup` has data from the first of these that is present:
1. the path, then the section, or the reverse under `section-first`;
2. then the parameter's own key, which is click's own lookup and is unchanged.

- **The path.** `path` = (k1, …, kn) is present when every prefix names a mapping that holds the next key.
- **The section.** `section` is present when `config[section]` is a mapping that holds the parameter's key.
- **Intermediate values.** An intermediate value that is not a mapping makes that lookup absent, never an error.
- **Source.** The value's source is `config`.
- **Domain.** Values are strings or ints. A mapping, a list or a callable where a scalar is expected is `Unsupported` (outside the invocation model, so never derived).

**Cases.**
- path present;
- path absent with the flat key present (the flat key is the fallback);
- an intermediate that is a string;
- section only;
- both present (the order decides);
- env set with the path present (env wins);
- cli given (cli wins);
- the value then checked by a later rule of the same option (a pattern or a range), from each of path and section.

**Reference code (click 8.5.1).**
- `Option.__init__` gains the keywords: `config_key: str | None = None` (a dotted path) and/or `config_section: str | None = None`. Both are stored after `super().__init__`.
- `Parameter.consume_value` gets one block inserted before its default-map step. The anchor is a statement-boundary hole, searched like `option_check_unit`. The block:

```python
if value is UNSET and ctx.default_map is not None:
    for path in getattr(self, "_config_paths", lambda: ())():
        config_value, found = ctx.default_map, True
        for part in path:
            if isinstance(config_value, cabc.Mapping) and part in config_value:
                config_value = config_value[part]
            else:
                found = False
                break
        if found:
            value, source = config_value, ParameterSource.DEFAULT_MAP
            break
```

- `Option._config_paths()` returns the paths in the spec's order.

**Mutants.**
- `drop-path`: `config_key` accepted but not read.
- `drop-section`: `config_section` accepted but not read.
- `swap-order`: section before own, or the reverse.
- `first-key-only`: only the path's first key is used.
- `section-shadows-env`: the section is read before the environment.

**Instruction.** One line per keyword. For example: "**Configuration (level_config).** When `--level` is not given on the command line or in `LEVEL`, its value comes from the context's default map at `server` → `level` (`config_key="server.level"`). If that entry is missing, the default map's own `level` entry is used, then the declared default."

**Lean.**
- **Data.** `Input` gains `cfgTree : List (List Txt × Val) := []`: the nested default-map entries, flattened to key paths, so existing input terms are unchanged.
- **The op.** `Op.configLookup (p : Nat) (path : List Txt) (section : Option Txt) (sectionFirst : Bool)`. `ReadSource` consults it before the flat `config` entry.
- **Laws (∀).**
  - Conservative: with no `configLookup` op, or an empty `cfgTree`, the config source is the flat entry.
  - Order: when both are present, path-first returns the path's value.
  - Precedence: a cli or env value is never replaced by a config value.

**Attach points and menu.**
- Attach points: `opt-text` and `opt-int`, keywords on Option.
- Rules: `config-key` (names `config_key`, `config_path`, `settings_key`, …; slot `key`: `section.<param>` or `<param>.value`) and `config-section` (names `config_section`, `inherit_section`, `parent_section`, …; slot `section`: `common` or `defaults`).
- Combinable with the option's existing check rules (pattern, length, range), so the config value is checked.

## 4. E2 — `structure:nested-or-subcommand`: `pass_down`

**Behaviour family:** structure. **Gaps unlocked:** `scn:inheriting-arguments-from-parent-parsers:1bcba855` (a subcommand inherits the parent's option, like cobra's persistent flags) and `scn:combine-multiple-argument-validation-rules:c970d9ec` (one rule applied at the group level to every subcommand).

**IR.**
- `CommandSpec.subcommand: SubcommandSpec | None = None` (name, params). The fixture becomes a group with one subcommand.
- A new op `pass_down(param, conflict: "last-wins" | "error")`: a group option declared with the keyword is also accepted after the subcommand name.

**Interpreter.**
- argv is split at the subcommand name. Group tokens go to the group's tokenizer.
- Subcommand tokens go to the subcommand's tokenizer, extended with the passed-down options' strings. Their occurrences are appended to the group parameter's own (last wins), or fail when both sides give one (`error`).
- **Values.** The group's values, then the subcommand's, under qualified keys.

**Cases.**
- the option before the name;
- after it;
- both (the policy decides);
- absent;
- with env;
- a passed-down option checked by its rule.

**Reference code.**
- `Group.__init__`/`Option.__init__` keyword `pass_down`.
- `Group.resolve_command`/`Command.make_parser` extended so the sub-context's parser knows the parent's passed-down options and writes their values to the parent's `params`.

**Mutants.**
- drop the pass-down;
- reverse the policy;
- pass down every option, not only the marked one.

**Lean.**
- Two-level tokenization: the split is structural recursion on argv.
- `Spec` gains an optional subcommand.

**Attach point.** Command or group level (new). **Menu.** Rule `pass-down` (names `pass_down`, `persistent`, `inherited`, …) on a new target `group-opt`.

**Cost note.**
- This is the only extension that changes the shape of the fixture: one command becomes a group and a subcommand.
- It touches the tokenizer in both interpreters, the test renderer (it must invoke a group) and the Lean tokenizer.
- If it cannot reach the bar at full depth, it is recorded as blocked, not shipped half-made.

## 5. E3 — conditional defaults: `default_rule`

**Behaviour family:** default. **Gaps unlocked:** `scn:setting-default-values-for-processed-options:b56b1ebb`. Commander passes the default as the starting value of a processed option, so given values accumulate onto it.

**IR.**

```python
class DefaultRule(_Op):
    op: Literal["default_rule"]
    param: str
    mode: Literal["extend", "when"]
    trigger: str | None = None                       # when: the parameter whose value picks the default
    table: tuple[tuple[str, Any], ...] = ()          # when: (trigger value, default)
```

**Interpreter.**
- **`extend`** (a multiple option): the declared default's items come first, then the given items from the winning source. Click replaces the default when any value is given. The source is that of the given items. With nothing given, the result is the default as today.
- **`when`**:
  - It applies when the parameter resolves to `default`. The trigger's processed value is looked up in `table`, and a hit replaces the declared default.
  - The trigger must be declared earlier. Click processes parameters given on the command line first, then the rest in declaration order, so a defaulted parameter always comes after its declared-earlier trigger.

**Cases.**
- extend: none given; one given; three given; given from env (split); given from config.
- when: each table row; a value not in the table; the target given explicitly (no effect); the trigger from env.

**Reference code.**
- extend: `Option.__init__` keyword `default_extend: bool`; `Option.process_value` prepends the default's items when the source is not DEFAULT. The index hole is searched as in `option_check_unit`.
- when: keyword `default_when: tuple[str, Mapping]`; `Option.consume_value` replaces the default from `ctx.params[trigger]`.

**Mutants.**
- extend:
  - append the default after the given items, not before;
  - keep only the given items;
  - extend even from the default source (the default twice).
- when:
  - ignore the table;
  - apply it even when the value was given;
  - read the trigger's raw text instead of its processed value.

**Lean.** `DefaultRule` in `Process`: list append and a table lookup. Laws:
- extend with nothing given is the identity;
- the result length is the default's length plus the given length.

**Attach points.**
- `opt-multi` (extend), a keyword on Option;
- `pair` (when), a keyword on Option that names another option.

**Menu.** Rules `default-extend` (`extend_default`, `default_first`, `accumulate_default`) and `default-when` (`default_when`, `default_from`, `default_by`; tables from a code list).

## 6. E4 — error-message customisation: `message_override`

**Behaviour family:** error-reporting. **Gaps unlocked:**
- `cap:command-line-parsing:reporting-errors-during-argument-creation-or-usage` (argparse lets the program word its usage errors);
- `scn:enforce-mandatory-individual-flags:42aec1a6` (a mandatory option with its own message).

**IR.** `FormatError` gains `override: MessageOverride | None = None`. The default is `None`, so existing specs dump unchanged.

```python
class MessageOverride(_Strict):
    keyword: str        # the Option keyword holding the program's templates, e.g. "messages"
    key: str            # which check this format_error words: "required", "pattern", "too_long", ...
```

**Interpreter.**
- When the failing parameter declares `api_args[keyword][key]` (a string), the error message is that string formatted with the op's fields (the same field library: `{value}`, `{limit}` and so on). Otherwise the built-in template is used.
- A template naming a field the op does not offer, or a malformed one, falls back to the built-in message. So the rule is total.
- The error class and exit code are unchanged.

**Cases.**
- no override (the built-in message);
- an override for the failing check;
- an override for another check only (no effect);
- an override using each offered field;
- an override with an unknown field (fallback);
- on a `required` option: missing, then given.

**Reference code.**
- `Option.__init__` keyword `messages: Mapping[str, str] | None`.
- Each check's raise in the bound code becomes `self._message(key, default_template, **fields)`. `Option._message` formats the program's template and catches `KeyError`/`IndexError`/`ValueError` to fall back.
- For `required`: `Option.process_value`'s missing-value branch.

**Mutants.**
- ignore the override;
- apply an override meant for another check;
- format the override without the fields (raw text);
- never fall back (an unknown field raises).

**Lean.**
- `Observed.err` gains the override's text when one applies, so a test that sees the program's message observes it.
- The fallback is a decidable check: every placeholder is in the op's field list.
- Law: with no `messages` keyword, observation is unchanged.

**Attach points.** `opt-text`, `opt-int`, `opt-multi` (keyword on Option). **Menu.** Rule `messages` (names `messages`, `error_messages`, `error_texts`), combinable with any check rule. A new rule `required-message` (required + messages) answers gap 6.

## 7. E5 — structured parsing: `value_map` grammar

**Behaviour family:** coercion. **Gaps unlocked:**
- `scn:support-foreign-enum-values:d2bf4eed`;
- the mapping half of `scn:restrict-values-to-custom-enums:536dc332`.

**IR.** A new grammar kind for `parse`:

```python
class ValueMap(_Strict):
    kind: Literal["value_map"]
    entries: tuple[tuple[str, int], ...] = Field(min_length=2)   # (accepted text, value)
    case_sensitive: bool = False
```

**Interpreter.**
- The raw text is looked up among the entries (case-folded when `case_sensitive` is false). A hit gives the mapped int. A miss is the parse's error with `raw.repr`.
- A value that already has the result type (an int that is a mapped value) passes through, as every new type does.
- Composes with `strip` and `lower` before it and `range` after it.

**Cases.**
- each entry;
- a case variant;
- an unknown text;
- an empty text;
- a mapped int from the default;
- each through env and config;
- a range after the map: both sides of the bound.

**Reference code.** In the new type's `convert` (the `new_type_unit` path): a module-level `_<N>_VALUES = {...}` table and a lookup. The fail hole is as for `key_value`.

**Mutants.**
- case-sensitive instead of folded (or the reverse);
- drop one entry;
- return the text instead of the mapped value;
- map a miss to the first value.

**Lean.** `Grammar.valueMap (entries : List (Txt × Int)) (caseSensitive : Bool)`; lookup by `lookup?` after case folding (the existing `Txt.lower`). Laws:
- every entry maps to its value;
- a text outside the folded keys fails;
- strip then map equals map of the stripped text.

**Attach points.** `type-opt`, `type-arg`, `type-multi` (a new type). **Menu.** Rule `value-map` (slot `table`: `levels` {low 1, medium 5, high 10}, `sizes` {small 1, large 3}, `speeds` {slow 1, normal 2, fast 4}). It excludes `units` and `key-value` (one grammar per type) and may follow `strip`/`lower` and precede `range-*`.

## 8. E6 — custom predicate: `suffix`

**Behaviour family:** pattern (a file-name predicate). **Gaps unlocked:** `scn:flag-value-file-completion-with-extensions:675750d2` (cobra restricts a flag's file values to given extensions).

**IR.** A new predicate kind:

```python
class Suffix(_Strict):
    kind: Literal["suffix"]
    values: tuple[str, ...] = Field(min_length=1)   # e.g. (".json", ".yaml")
    case_sensitive: bool = False
```

**Interpreter.**
- The value's text must end with one of the suffixes (case-folded unless `case_sensitive`). Otherwise the validate op fails, with fields `raw.repr`, `value.str` and a new `suffixes` field (the suffixes joined by ", ").
- A suffix equal to the whole value is accepted: `.json` is a name ending in `.json`.

**Cases.**
- each suffix;
- a case variant;
- a near miss (`.jsonx`, `json` without the dot);
- the bare suffix;
- an empty value;
- through env and config;
- after `strip`.

**Reference code.**
- Attach point `opt-path`/`arg-path`: `Path.__init__` gains `extensions: Sequence[str] | None`, and `Path.convert` checks before returning (the fail hole as in `new_type_unit`).
- In a new type: the same check in `convert`.

**Mutants.**
- case-sensitive instead of folded;
- drop one suffix;
- check `in` instead of `endswith`;
- accept a value with no dot.

**Lean.** `Pred.suffix (vals : List Txt) (caseSensitive : Bool)`; `Txt.endsWith` defined structurally. Laws:
- every listed suffix is accepted;
- adding a suffix never rejects more.

**Attach points.** `opt-path`, `arg-path` (a keyword on the Path type: a new attach point for set-B-style tasks), and `type-opt`/`type-arg`. **Menu.** Rule `extensions` (names `extensions`, `allowed_suffixes`, `file_types`; slot `suffixes`: `data` (.json, .yaml), `text` (.txt, .md), `archive` (.zip, .tar)).

## 9. Chooser, skip list, portfolio and the duplicate gate

- **Menus.** `menu.RULES` gains the v1.9 rules, each with its domains, slots and name stems. `menu.TARGETS` gains `group-opt` (E2).
- **Chooser targets.** `chooser.TYPED` stays as it is for the existing rules. A new list, `chooser.V19_TARGETS` (`opt-text`, `opt-int`, `opt-multi`, `opt-path`, `arg-path`, `pair`, `group-opt`), is offered only with a v1.9 rule. So the existing rules' menu is unchanged and every new task carries a new operation.
- **Model schema.** The schema adds the new rule ids and slot enums. Every value is still from a code list.
- **Gaps.** `gates.GAP_FIT` gains:
  - `setting default values for processed options`: needs `default-extend` or `default-when`;
  - `support foreign enum values`: needs `value-map`;
  - `enforce mandatory individual flags`: needs `required-message`;
  - `flag value file completion with extensions`: needs `extensions`;
  - `inheriting arguments from parent parsers`: needs `config-key`, `config-section` or `pass-down`;
  - `reporting errors during argument creation or usage`: needs `messages`.
  The two existing entries are unchanged.
- **Skip list** (`previous_tasks`). Besides earlier runs under `docs/research/factory-set/runs/`, it now reads every committed factory task:
  - `examples/factory-set/<id>/` (set B, 13);
  - `examples/factory-run/click/<run>/<id>/` (the v1.8.5 factory runs `dev2` and `eval-intent`).

  From each it takes the rule set, the target, the cell, the type name, the spec (for the S_site/S_struct gate) and the reference's changed functions and lines (for the code-site gate). Rule ids for a factory-run task with no recorded rule set are read back from its spec ops by code (`intent/skip.py`).
- **Words.** `Env.task_words()` also reads those tasks' instructions, so a name already used by set B is not new.
- **Duplicate gate.**
  - Unchanged in strictness: S_site below 0.5 against sets A (the counted tasks) and B (`distinct` step, `ir_distance_to_counted`) and against everything in the skip list.
  - The code-site gate refuses a reference whose changed functions and lines equal a skipped task's.
- **Portfolio (Stage 7).**
  - The heuristic ranking puts an empty (family × attach point) cell first, then a family no task has, then the least-used attach point. That is a round robin over under-covered grid cells, by code.
  - The model sees the same coverage grid, with the empty cells listed.
