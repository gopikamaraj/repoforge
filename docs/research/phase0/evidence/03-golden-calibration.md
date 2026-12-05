# Stage 3: golden calibration. Is the interpreter a correct oracle?

**Question:** encode two Step 2 tasks as IR specs, generate tests from them with the interpreter as the oracle, and run those tests in Docker against Step 2's **hand-written reference patches**. Those patches were written before the IR existed, independently of it. Does the oracle agree with them?

## Setup
- **Specs** (provenance `human-authored`, written in this session from each contract's `instruction.md`):
  - `specs/click/golden/conflicts-with.ir.yaml`
  - `specs/click/golden/duration.ir.yaml`
- **Generator:** `repoforge.synth.cases` (boundary derivation) plus `repoforge.adapters.click_bindings.tests_render` (click/CliRunner rendering). The differential table has 40 rows per feature, drawn with seed 20261125.
- **Runner:** `repoforge.synth.dockerrun`.
  - Image `research-click-env:8.5.1`, built from the click adapter's agent Dockerfile: click at `cf19179` with its locked test dependencies.
  - pytest runs with click's own `pyproject.toml`, so `filterwarnings=error` applies.
  - Network off.
- **Script:** `scripts/research/stage3_calibrate.py`. Raw outputs are in `evidence/03/<id>/{test_generated.py, pin/, reference/, results.json}`.

## Result

| Spec | Run | Generated tests | At pin | With Step 2 reference |
|---|---|---|---|---|
| conflicts-with | run 1 (= final; spec unchanged) | 91 (51 derived cases + 40 differential rows) | 3 pass (the 3 guard tests), 88 fail | **91 / 91 pass** |
| duration | run 1 | 77 (37 cases + 40 rows) | 0 pass, 77 fail | 75 / 77 pass, **2 mismatches** |
| duration | run 2 (after the spec fix M1) | 81 (41 cases + 40 rows) | 0 pass, 81 fail | **81 / 81 pass** |

Run 1 outputs are kept verbatim in `evidence/03/duration-run1-spec-missing-config/` and `evidence/03/conflicts-with-run1/`.

### Mismatches and who was wrong

| # | Test (run 1) | Invocation | Interpreter said | click + hand reference did | Who was wrong | Fix |
|---|---|---|---|---|---|---|
| M1a | `test_differential_against_interpreter[2]` | `cli` with `default_map={'timeout': ''}` | success, `timeout=None` | exit 2, `'' is not a valid duration.` | **The IR** (spec omission) | Added `read_source(config)` and put `config` in the precedence order |
| M1b | `test_differential_against_interpreter[11]` | `cli` with `default_map={'timeout': '1h1s'}` | success, `timeout=None` | exit 2, `1h1s is longer than the maximum 1h.` | **The IR** (same omission) | (same) |

**Diagnosis:**
- The golden duration spec listed only the sources `cli, env, default` for `--timeout`. The interpreter correctly ignored a source the spec does not read.
- click reads `default_map` for every option, and the hand-written reference converts and bounds-checks that value like any other. Neither the interpreter nor the reference was wrong; the spec under-described the platform.
- The differential generator draws from all four sources regardless of the spec, and that is what exposed the omission. The derived boundary cases alone would not have, because they only use sources the spec names.

**Lesson (recorded for Phase 1):** platform invariants such as "click always reads cli > env > default_map > default for an option" belong in the **bindings** as a lint. The spec author should not have to remember them. This was not added in Phase 0: the change happens only in the spec, and is logged above.

**After the fix:**
- No interpreter mismatches remain. The interpreter agrees with both independent hand-written implementations on 172 / 172 generated tests (91 + 81).
- At the pin, every behaviour test fails and the 3 guard tests pass. The guards run the fixture *without* `conflicts_with=` and check that the would-be-conflicting invocations still succeed.

### Extra: do the IR-generated tests catch Step 2's hand-written wrong patches?

`scripts/research/stage3_hand_wrong.py` ran the final generated tests against every wrong patch in the two Step 2 contracts (`evidence/03/hand-wrong-patches.json`):

| Hand-written wrong patch | Generated tests failing | Killed |
|---|---|---|
| conflicts-with / w1-non-default-source-counts | 9 / 91 | yes |
| conflicts-with / w2-declaring-option-listed-first | 12 / 91 | yes |
| duration / w1-max-bound-exclusive | 7 / 81 | yes |
| duration / w2-units-in-any-order | 2 / 81 | yes |
| duration / w3-uppercase-units-accepted | 4 / 81 | yes |

All 5 of 5 are killed, each by both derived boundary cases and differential rows:
- **w1** (a `DEFAULT_MAP` value wrongly counted as explicit) fails the 4 derived "non-explicit" cases that supply one side through `default_map` (`c034`, `c036`, `c045`, `c047`), plus 5 differential rows.
- **w2** (the declaring option listed first) fails the 7 derived `yaml_vs_output` pair cases, plus 5 rows. That conflict is declared on the *later* option, `--output`.

The exact names are in the JSON.

## What the golden specs could not express (RQ1 evidence, from `unexpressed:` in each spec)

**conflicts-with** (9 numbered rules in its instruction). Every invocation-level rule was expressed:
- explicit-only sources;
- symmetry;
- non-transitivity;
- the exact message;
- declaration-order reporting;
- the callback not running.

Not expressible with the 10 operations:
- **Rule 8:** `TypeError` for invalid declarations (declaration-time check, no operation).
- **Rule 6:** eager `--help`/`--version` (no operation for eager or early-exit params).
- **Rule 7:** resilient parsing (a parse mode outside the invocation model).
- **Rule 5, part:** group/subcommand scoping (single-command fixture, no nesting).
- **Public API:** single-string normalisation (API shape, not an operation).
- **Rule 9:** `to_info_dict` (API metadata).
- `PROMPT` as a non-explicit source (`read_source` has no `prompt` source).

**duration.** Expressed:
- the grammar (units, descending order, each once, bare number, case, whitespace, ASCII digits, overflow);
- the bounds and their inclusivity;
- all three error templates with compact-form fields.

Not expressible:
- `timedelta` (non-text) inputs and defaults;
- constructor `ValueError`s;
- metavar and `to_info_dict` (API metadata);
- `multiple=True` (expressible, but needs a second fixture param; not a catalogue gap).

## Validity verdict

The interpreter is a correct oracle **for the rules it can express**. On two features, the oracle agreed with independent hand-written implementations on every generated test once the one spec omission was fixed, and the omission was the spec author's error, not the oracle's.

Two limits on this claim:
- It covers 2 features and the invocation-level rules only. The declaration-time, help, introspection and parse-mode rules above are out of the oracle's reach, and the generated tests do not check them.
- The spec author (this session) had read the hand-written tests (Stage 0) before writing the specs. The specs were written from `instruction.md`, but independence is weaker than if a separate person had written them.

## Per-test outcomes (final runs)

#### `conflicts-with`: 91 generated tests

| Generated test | At pin | Step 2 hand-written reference |
|---|---|---|
| `test_guard_json_vs_yaml_without_keyword_json_cli_yaml_env_c051` | passed | passed |
| `test_guard_json_vs_yaml_without_keyword_json_then_yaml_c049` | passed | passed |
| `test_guard_json_vs_yaml_without_keyword_yaml_then_json_c050` | passed | passed |
| `test_json_src_cli_and_config_c006` | failed | passed |
| `test_json_src_cli_and_env_c005` | failed | passed |
| `test_json_src_cli_only_c001` | failed | passed |
| `test_json_src_config_only_c003` | failed | passed |
| `test_json_src_default_only_c004` | failed | passed |
| `test_json_src_env_and_config_c007` | failed | passed |
| `test_json_src_env_only_c002` | failed | passed |
| `test_json_vs_yaml_json_cli_yaml_config_c036` | failed | passed |
| `test_json_vs_yaml_json_cli_yaml_default_c037` | failed | passed |
| `test_json_vs_yaml_json_cli_yaml_env_c026` | failed | passed |
| `test_json_vs_yaml_json_cli_yaml_env_false_c027` | failed | passed |
| `test_json_vs_yaml_json_config_yaml_cli_c034` | failed | passed |
| `test_json_vs_yaml_json_default_yaml_cli_c035` | failed | passed |
| `test_json_vs_yaml_json_env_false_yaml_cli_c031` | failed | passed |
| `test_json_vs_yaml_json_env_false_yaml_env_c032` | failed | passed |
| `test_json_vs_yaml_json_env_false_yaml_env_false_c033` | failed | passed |
| `test_json_vs_yaml_json_env_yaml_cli_c028` | failed | passed |
| `test_json_vs_yaml_json_env_yaml_env_c029` | failed | passed |
| `test_json_vs_yaml_json_env_yaml_env_false_c030` | failed | passed |
| `test_json_vs_yaml_json_then_yaml_c024` | failed | passed |
| `test_json_vs_yaml_yaml_then_json_c025` | failed | passed |
| `test_out_src_cli_and_config_c019` | failed | passed |
| `test_out_src_cli_and_default_c020` | failed | passed |
| `test_out_src_cli_and_env_c018` | failed | passed |
| `test_out_src_cli_only_c014` | failed | passed |
| `test_out_src_config_and_default_c023` | failed | passed |
| `test_out_src_config_only_c016` | failed | passed |
| `test_out_src_default_only_c017` | failed | passed |
| `test_out_src_env_and_config_c021` | failed | passed |
| `test_out_src_env_and_default_c022` | failed | passed |
| `test_out_src_env_only_c015` | failed | passed |
| `test_yaml_src_cli_and_config_c012` | failed | passed |
| `test_yaml_src_cli_and_env_c011` | failed | passed |
| `test_yaml_src_cli_only_c008` | failed | passed |
| `test_yaml_src_config_only_c010` | failed | passed |
| `test_yaml_src_env_and_config_c013` | failed | passed |
| `test_yaml_src_env_only_c009` | failed | passed |
| `test_yaml_vs_output_output_cli_yaml_config_c047` | failed | passed |
| `test_yaml_vs_output_output_cli_yaml_default_c048` | failed | passed |
| `test_yaml_vs_output_output_cli_yaml_env_c040` | failed | passed |
| `test_yaml_vs_output_output_cli_yaml_env_false_c041` | failed | passed |
| `test_yaml_vs_output_output_config_yaml_cli_c045` | failed | passed |
| `test_yaml_vs_output_output_default_yaml_cli_c046` | failed | passed |
| `test_yaml_vs_output_output_env_yaml_cli_c042` | failed | passed |
| `test_yaml_vs_output_output_env_yaml_env_c043` | failed | passed |
| `test_yaml_vs_output_output_env_yaml_env_false_c044` | failed | passed |
| `test_yaml_vs_output_output_then_yaml_c038` | failed | passed |
| `test_yaml_vs_output_yaml_then_output_c039` | failed | passed |
| `test_differential_against_interpreter[0]` | failed | passed |
| `test_differential_against_interpreter[10]` | failed | passed |
| `test_differential_against_interpreter[11]` | failed | passed |
| `test_differential_against_interpreter[12]` | failed | passed |
| `test_differential_against_interpreter[13]` | failed | passed |
| `test_differential_against_interpreter[14]` | failed | passed |
| `test_differential_against_interpreter[15]` | failed | passed |
| `test_differential_against_interpreter[16]` | failed | passed |
| `test_differential_against_interpreter[17]` | failed | passed |
| `test_differential_against_interpreter[18]` | failed | passed |
| `test_differential_against_interpreter[19]` | failed | passed |
| `test_differential_against_interpreter[1]` | failed | passed |
| `test_differential_against_interpreter[20]` | failed | passed |
| `test_differential_against_interpreter[21]` | failed | passed |
| `test_differential_against_interpreter[22]` | failed | passed |
| `test_differential_against_interpreter[23]` | failed | passed |
| `test_differential_against_interpreter[24]` | failed | passed |
| `test_differential_against_interpreter[25]` | failed | passed |
| `test_differential_against_interpreter[26]` | failed | passed |
| `test_differential_against_interpreter[27]` | failed | passed |
| `test_differential_against_interpreter[28]` | failed | passed |
| `test_differential_against_interpreter[29]` | failed | passed |
| `test_differential_against_interpreter[2]` | failed | passed |
| `test_differential_against_interpreter[30]` | failed | passed |
| `test_differential_against_interpreter[31]` | failed | passed |
| `test_differential_against_interpreter[32]` | failed | passed |
| `test_differential_against_interpreter[33]` | failed | passed |
| `test_differential_against_interpreter[34]` | failed | passed |
| `test_differential_against_interpreter[35]` | failed | passed |
| `test_differential_against_interpreter[36]` | failed | passed |
| `test_differential_against_interpreter[37]` | failed | passed |
| `test_differential_against_interpreter[38]` | failed | passed |
| `test_differential_against_interpreter[39]` | failed | passed |
| `test_differential_against_interpreter[3]` | failed | passed |
| `test_differential_against_interpreter[4]` | failed | passed |
| `test_differential_against_interpreter[5]` | failed | passed |
| `test_differential_against_interpreter[6]` | failed | passed |
| `test_differential_against_interpreter[7]` | failed | passed |
| `test_differential_against_interpreter[8]` | failed | passed |
| `test_differential_against_interpreter[9]` | failed | passed |

#### `duration`: 81 generated tests

| Generated test | At pin | Step 2 hand-written reference |
|---|---|---|
| `test_t_max_max_3599_c040` | failed | passed |
| `test_t_max_max_3601_c041` | failed | passed |
| `test_t_min_min_29_c038` | failed | passed |
| `test_t_min_min_31_c039` | failed | passed |
| `test_t_parse_all_units_c015` | failed | passed |
| `test_t_parse_bare_number_c017` | failed | passed |
| `test_t_parse_bare_zero_c018` | failed | passed |
| `test_t_parse_blank_c035` | failed | passed |
| `test_t_parse_count_exceeds_next_unit_c021` | failed | passed |
| `test_t_parse_decimal_c030` | failed | passed |
| `test_t_parse_empty_c034` | failed | passed |
| `test_t_parse_internal_whitespace_c027` | failed | passed |
| `test_t_parse_leading_zero_c019` | failed | passed |
| `test_t_parse_negative_c028` | failed | passed |
| `test_t_parse_non_ascii_digits_c036` | failed | passed |
| `test_t_parse_plus_sign_c029` | failed | passed |
| `test_t_parse_repeated_unit_c025` | failed | passed |
| `test_t_parse_skip_middle_units_c016` | failed | passed |
| `test_t_parse_smallest_first_c024` | failed | passed |
| `test_t_parse_surrounding_whitespace_c022` | failed | passed |
| `test_t_parse_too_large_c037` | failed | passed |
| `test_t_parse_unit_d_c011` | failed | passed |
| `test_t_parse_unit_h_c012` | failed | passed |
| `test_t_parse_unit_less_tail_c032` | failed | passed |
| `test_t_parse_unit_m_c013` | failed | passed |
| `test_t_parse_unit_s_c014` | failed | passed |
| `test_t_parse_unit_without_number_c033` | failed | passed |
| `test_t_parse_units_out_of_order_c023` | failed | passed |
| `test_t_parse_unknown_unit_c031` | failed | passed |
| `test_t_parse_uppercase_unit_c026` | failed | passed |
| `test_t_parse_zero_c020` | failed | passed |
| `test_t_src_cli_and_config_c006` | failed | passed |
| `test_t_src_cli_and_default_c007` | failed | passed |
| `test_t_src_cli_and_env_c005` | failed | passed |
| `test_t_src_cli_only_c001` | failed | passed |
| `test_t_src_config_and_default_c010` | failed | passed |
| `test_t_src_config_only_c003` | failed | passed |
| `test_t_src_default_only_c004` | failed | passed |
| `test_t_src_env_and_config_c008` | failed | passed |
| `test_t_src_env_and_default_c009` | failed | passed |
| `test_t_src_env_only_c002` | failed | passed |
| `test_differential_against_interpreter[0]` | failed | passed |
| `test_differential_against_interpreter[10]` | failed | passed |
| `test_differential_against_interpreter[11]` | failed | passed |
| `test_differential_against_interpreter[12]` | failed | passed |
| `test_differential_against_interpreter[13]` | failed | passed |
| `test_differential_against_interpreter[14]` | failed | passed |
| `test_differential_against_interpreter[15]` | failed | passed |
| `test_differential_against_interpreter[16]` | failed | passed |
| `test_differential_against_interpreter[17]` | failed | passed |
| `test_differential_against_interpreter[18]` | failed | passed |
| `test_differential_against_interpreter[19]` | failed | passed |
| `test_differential_against_interpreter[1]` | failed | passed |
| `test_differential_against_interpreter[20]` | failed | passed |
| `test_differential_against_interpreter[21]` | failed | passed |
| `test_differential_against_interpreter[22]` | failed | passed |
| `test_differential_against_interpreter[23]` | failed | passed |
| `test_differential_against_interpreter[24]` | failed | passed |
| `test_differential_against_interpreter[25]` | failed | passed |
| `test_differential_against_interpreter[26]` | failed | passed |
| `test_differential_against_interpreter[27]` | failed | passed |
| `test_differential_against_interpreter[28]` | failed | passed |
| `test_differential_against_interpreter[29]` | failed | passed |
| `test_differential_against_interpreter[2]` | failed | passed |
| `test_differential_against_interpreter[30]` | failed | passed |
| `test_differential_against_interpreter[31]` | failed | passed |
| `test_differential_against_interpreter[32]` | failed | passed |
| `test_differential_against_interpreter[33]` | failed | passed |
| `test_differential_against_interpreter[34]` | failed | passed |
| `test_differential_against_interpreter[35]` | failed | passed |
| `test_differential_against_interpreter[36]` | failed | passed |
| `test_differential_against_interpreter[37]` | failed | passed |
| `test_differential_against_interpreter[38]` | failed | passed |
| `test_differential_against_interpreter[39]` | failed | passed |
| `test_differential_against_interpreter[3]` | failed | passed |
| `test_differential_against_interpreter[4]` | failed | passed |
| `test_differential_against_interpreter[5]` | failed | passed |
| `test_differential_against_interpreter[6]` | failed | passed |
| `test_differential_against_interpreter[7]` | failed | passed |
| `test_differential_against_interpreter[8]` | failed | passed |
| `test_differential_against_interpreter[9]` | failed | passed |

