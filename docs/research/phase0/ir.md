# The feature IR (`repoforge-ir/1`) and its operation catalogue

**Status:** Phase 0 research. Code: `src/repoforge/ir/` (`models.py`, `validation.py`, `interpreter.py`). Specs: `specs/click/**.ir.yaml`.

## Idea

A feature is written **once** as a typed spec. Code then derives three things from it:

| Derived artefact | From | Code |
|---|---|---|
| `instruction.md` | IR (API + operations + error templates) | `repoforge.synth.instruction` |
| reference patch | IR + per-repo **bindings** (one template per operation, holes filled by search) | `repoforge.adapters.click_bindings`, `repoforge.synth.compile` |
| feature tests | IR + the **spec interpreter** + boundary derivation | `repoforge.synth.tests` |
| wrong patches | **spec mutants**: one IR node changed, compiled through the same bindings | `repoforge.synth.mutants` |

No model is called in Phase 0.

## Shape of a feature

```yaml
schema_version: repoforge-ir/1
id: <slug>
kind: feature | change | bugfix
title, summary
provenance: deterministic | search | unresolved | human-authored
repo: {adapter: click, commit: <40-hex>, tag}
api:       # the public API the feature adds
  - {kind: new_parameter | new_type | new_function, owner, name, signature, value_type, default,
     ctor: [{name, binds: range.min|range.max|length.min|length.max|parse.separator}], info_dict, metavar, doc}
command:   # the fixture command the tests and the interpreter exercise
  name: cli
  params: [{name, decls, secondary, kind: option|flag|argument, type, envvar, default, multiple, count, api_args}]
ops:       # the operation DAG (below)
unexpressed:  # rules of the real feature the catalogue cannot express (RQ1 evidence)
  - {rule, why}
```

## The catalogue (exactly ten operations)

| Op | Typed parameters | Output | Consumes (`after`) | Can fail |
|---|---|---|---|---|
| `read_source` | `param`, `source` ∈ {cli, env, config, default} | RAW | — | no |
| `resolve_precedence` | `param`, `order`: list of sources, highest first | SOURCED | RAW of the same param; exactly the sources in `order` | no |
| `parse` | `param`, `grammar` ∈ {`number_with_units` (units, descending, each_once, bare_number_unit, case_sensitive, strip, ascii_digits_only, max_total, result), `list_with_separator` (separator, strip_items, drop_empty, sources), `key_value` (separator, key_pattern, strip)} | VALUE | RAW / SOURCED / VALUE | yes |
| `validate` | `param`, `predicate` ∈ {`range` (min, max, inclusivity), `one_of` (values, case_sensitive), `regex` (pattern, full match), `length` (min, max, inclusivity, applies_to value/items, skip_when_default)} | VALUE | SOURCED / VALUE | yes |
| `conflict` | `params` (set, ≥2), `symmetric`, `explicit_sources` | CHECK | SOURCED / VALUE of params in the set | yes |
| `require_together` | `params` (set, ≥2), `explicit_sources` | CHECK | SOURCED / VALUE of params in the set | yes |
| `accumulate` | `param`, `policy` ∈ {append, count}, `max_count`, `inclusive`, `count_sources` | SOURCED | SOURCED | yes |
| `transform` | `param`, `fn` ∈ {`lower`, `strip`, `clamp` (min, max)} | VALUE | SOURCED / VALUE | no |
| `format_error` | `error_class` ∈ {usage, bad_parameter}, `template`, `fields` (alias → field-library key), `exit_code` | ERROR | — (reached by `on_error`) | no |
| `record_state` | `param`, `expose` = parameter_source | STATE | SOURCED / VALUE | no |

**Edges.** `after` lists data edges (inputs). `on_error` is the error edge from an op that can fail to the `format_error` that words its failure.

**Field library for `format_error`** (`models.FIELD_LIBRARY`): `param.opts`, `first.opts`, `second.opts`, `given.opts`, `missing.opts`, `raw.repr`, `raw.str`, `value.compact`, `value.str`, `bound.compact`, `bound`, `count`, `limit`, `choices`. Each op kind makes only some fields available (`FIELDS_BY_OP`); for example a conflict can name `first.opts`/`second.opts` but not `raw.repr`. Option strings render as `'-o' / '--output'` (secondary `--no-…` strings excluded).

## Graph validation (`repoforge.ir.validation.problems`)

- **Ids and references:** op ids are unique. Every `after` / `on_error` target exists, and every `param` / `params` name is a fixture parameter. API `new_parameter`s are used by some fixture param (`api_args`), and every `api_args` key is declared in `api`.
- **No cycles** over data and error edges (iterative DFS; the cycle is printed).
- **Typed edges:** the producer's output kind must be one the consumer accepts (table above). Per-parameter ops only consume ops about the same parameter. Set ops only consume ops about parameters in their set.
- **Failures:** an op that can fail must have `on_error` pointing to a `format_error`. A `format_error` must be reached by at least one op. Its placeholders must equal its `fields`, and every field must be available from every op routed to it.
- **Parameters in range:**
  - precedence orders don't repeat sources and list exactly the sources fed to them;
  - `env` reads need an `envvar`;
  - units are unique, positive and largest-first;
  - range and length have `min ≤ max` and at least one bound;
  - regexes compile;
  - `one_of` values are unique;
  - set members are distinct;
  - `accumulate` needs a multiple or count parameter, with `max_count ≥ 1`;
  - clamp has `min ≤ max`.

## Spec interpreter semantics

`repoforge.ir.interpreter.run(feature, Invocation(argv, env, config, defaults)) -> Outcome`. It is pure Python and imports no CLI library.

1. **Tokens:**
   - `--name value`, `--name=value` and `-n value`;
   - flags and secondary flags;
   - count flags;
   - positional arguments.

   Anything else raises `Unsupported` (the generators never produce it).
2. **Sources:**
   - **cli:** the last occurrence wins. Multiple options collect a tuple; count options count occurrences.
   - **env:** the param's envvar. An empty string counts as absent. A multiple param splits on whitespace unless a `list_with_separator` parse covers `env`. A flag reads a boolean word (1/true/yes/on, 0/false/no/off).
   - **config:** the mapping, keyed by param name.
   - **default:** the invocation's override, else the fixture default (flag → False, count → 0, multiple → ()).
3. **Precedence:** a param's `resolve_precedence` order applies; without one, cli > env > config > default. `default` always supplies a value.
4. **Processing order:** params are processed by first command-line appearance, then in declaration order. Each param's ops run in topological order, and the first failure ends the run. Builtin `int`/`bool` conversion applies when a param has no value-producing parse.
5. **Cross-parameter checks** run after all params:
   - **conflict:** every pair of members whose sources are in `explicit_sources`. With `symmetric: false`, the pair `(params[0], params[1])` only counts when `params[1]` was processed first. That is the realistic one-sided implementation: the check lives in `params[0]`'s processing and sees only the params already processed.
   - **require_together:** fails if some but not all members are explicit.
   - **Which violation is reported:** all violations are collected, and the one reported is the smallest by the declaration indices of its parameters (ties: op position).
6. **Errors** carry `error_class`, the exact message (`template.format(fields)`), `exit_code`, the failing op id, and the param for `bad_parameter`. How click frames them (`Error: …`, `Invalid value for '--x': …`) is binding knowledge, kept in `click_bindings`.

## Worked example: `conflicts_with` (`specs/click/golden/conflicts-with.ir.yaml`)

```
json_cli ─┐
json_env ─┼─► json_src (resolve_precedence: cli>env>config>default) ─┐
json_cfg ─┤                                                          ├─► json_vs_yaml (conflict {json_, yaml}, explicit cli/env) ──on_error──► conflict_msg
json_def ─┘                                                          │                                                                   (format_error usage:
yaml_* ──────► yaml_src ─────────────────────────────────────────────┤                                                                    "Option {first} cannot be used
out_*  ──────► out_src  ─────────────────────────────────────────────┴─► yaml_vs_output (conflict {output, yaml}) ───on_error──────────────► together with option {second}.")
```

- **Fixture:** `--json` (flag, envvar `APP_JSON`, `conflicts_with=["yaml"]`), `--yaml` (flag, envvar `APP_YAML`) and `-o/--output` (envvar `APP_OUTPUT`, `conflicts_with=["yaml"]`).
- **Interpreter on `--yaml --json`:**
  - both sources are cli, so `json_vs_yaml` is violated with key (0, 1);
  - message: `Option '--json' cannot be used together with option '--yaml'.`;
  - usage error, exit 2.
- **Interpreter on `--json` with `APP_YAML=0`:**
  - the yaml source is env, which is explicit, so the same error;
  - the value (False) does not matter.
- **Interpreter on `--json -o x`:** no pair is violated (conflicts are pairwise, not transitive). Values: `json_=True, yaml=False, output='x'`.
- **Rules the catalogue cannot express** are listed under `unexpressed` in the spec:
  - the TypeError for bad declarations;
  - eager `--help`;
  - resilient parsing;
  - group/subcommand scoping;
  - single-string normalisation;
  - `to_info_dict`;
  - the `PROMPT` source.

  These are the RQ1 gaps for this task (`evidence/03-golden-calibration.md`).
