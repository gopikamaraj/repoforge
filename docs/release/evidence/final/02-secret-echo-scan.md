# Secret-echo scan of the 23 shipped tasks (final merge, Stage 2)

Script: `scripts/release/secret_echo_scan.py` (policy: `src/repoforge/ir/policy.py`). For each package it checks:
- the spec lint (IR tasks);
- secret-named option and parameter names in the instruction, the tests and the reference patch;
- instruction example outputs that show a secret-named option's value;
- test expectations that contain it;
- reference-patch message strings that format a secret-named variable.

A test's fixture-callback line (`name='value'`) is reported as an observation, not an echo (FM-D3).

- **Before the fix** (`02-secret-echo-scan-before.json`): 1 task with an echo: `trim-value-min-size-value-regex`.
- **After the fix** (`02-secret-echo-scan-after.json`): 0 tasks with an echo.

## Every hit, before and after

### `trim-value-min-size-value-regex`

| Where | Before | After |
|---|---|---|
| spec lint | op token_pattern_msg: its message renders the value of secret-named parameter token (fields raw.repr); use a message without the value | no problem |
| instruction example | `cli --token !!!` → `Error: Invalid value for '--token': '!!!' does not match the required pattern.` | no echo: the example now reads `Error: Invalid value for '--token': the value does not match the required pattern.` |
| test `test_token_pattern_mismatch_c017` | expects `Error: Invalid value for '--token': '!!!' does not match the required pattern.` | no echo (expects the redacted message) |

## All tasks, after the fix

| Task | Tier | Secret-named names | Spec lint | Example output | Test output | Patch messages | Callback observations (not echoes, FM-D3) | Echo |
|---|---|---|---|---|---|---|---|---|
| `step2-conflicts-with` | reference | `key` | 0 | 0 | 0 | 0 | 0 | no |
| `step2-duration` | reference | `keys` | 0 | 0 | 0 | 0 | 0 | no |
| `step2-envvar-error-hint` | reference | - | 0 | 0 | 0 | 0 | 0 | no |
| `step2-invoke-parameter-source` | reference | `--secret`, `secret` | 0 | 0 | 0 | 0 | 0 | no |
| `step2-metavar-ellipsis` | reference | - | 0 | 0 | 0 | 0 | 0 | no |
| `format-test-result` | model-led | - | 0 | 0 | 0 | 0 | 0 | no |
| `missing-prerequisite-error` | model-led | `--key`, `key` | 0 | 0 | 0 | 0 | 0 | no |
| `pass-meta-key-factory` | model-led | `Key`, `KeyError`, `key`, `keys`, `missing_key`, `my_key`, `pass_meta_key`, `test_pass_meta_key_keyword_only_factory`, `test_pass_meta_key_signature_is_correct` | 0 | 0 | 0 | 0 | 0 | no |
| `format-help-list` | model-led | - | 0 | 0 | 0 | 0 | 0 | no |
| `all-or-none` | deterministic | `--key`, `_key`, `key`, `test_tls_group_key_from_config_c010`, `test_tls_group_key_from_default_c011`, `test_tls_group_key_from_env_c009` | 0 | 0 | 0 | 0 | 5 | no |
| `max-uses` | deterministic | - | 0 | 0 | 0 | 0 | 0 | no |
| `key-value` | deterministic | `KeyValue`, `key`, `key_value`, `test_def_pair_bad_key_c021`, `test_def_pair_empty_key_c020` | 0 | 0 | 0 | 0 | 0 | no |
| `env-presence` | deterministic | - | 0 | 0 | 0 | 0 | 0 | no |
| `envvar-first` | deterministic | - | 0 | 0 | 0 | 0 | 0 | no |
| `option-example` | deterministic | - | 0 | 0 | 0 | 0 | 0 | no |
| `count-range` | deterministic | - | 0 | 0 | 0 | 0 | 0 | no |
| `default-context` | deterministic | - | 0 | 0 | 0 | 0 | 0 | no |
| `variadic-min` | hybrid | - | 0 | 0 | 0 | 0 | 0 | no |
| `count-cap` | hybrid | - | 0 | 0 | 0 | 0 | 0 | no |
| `value-pattern` | hybrid | - | 0 | 0 | 0 | 0 | 0 | no |
| `trim-value-min-size-value-regex` | hybrid | `--token`, `test_token_length_min_min_2_chars_c012`, `test_token_length_min_min_3_chars_c013`, `test_token_length_min_min_4_chars_c014`, `test_token_pattern_mismatch_c017`, `test_token_src_cli_and_config_c006`, `test_token_src_cli_and_default_c007`, `test_token_src_cli_and_env_c005`, `test_token_src_cli_only_c001`, `test_token_src_config_and_default_c010`, `test_token_src_config_only_c003`, `test_token_src_default_only_c004`, `test_token_src_env_and_config_c008`, `test_token_src_env_and_default_c009`, `test_token_src_env_only_c002`, `test_token_strip_padded_c011`, `token`, `token_length_min`, `token_length_min_msg`, `token_pattern`, `token_pattern_msg`, `token_src`, `token_strip` | 0 | 0 | 0 | 0 | 10 | no |
| `trim-whitespace` | hybrid | `token_normalize_func` | 0 | 0 | 0 | 0 | 0 | no |
| `strip-value` | hybrid | `--token`, `key`, `test_token_src_cli_and_config_c006`, `test_token_src_cli_and_default_c007`, `test_token_src_cli_and_env_c005`, `test_token_src_cli_only_c001`, `test_token_src_config_and_default_c010`, `test_token_src_config_only_c003`, `test_token_src_default_only_c004`, `test_token_src_env_and_config_c008`, `test_token_src_env_and_default_c009`, `test_token_src_env_only_c002`, `test_token_strip_padded_c011`, `token`, `token_normalize_func`, `token_src`, `token_strip` | 0 | 0 | 0 | 0 | 6 | no |

Names alone are not echoes. `key` in `meta_key`, `KeyValue` and `--key` (a TLS key file path option) are secret-named by the word list. None of their values reaches an error message, help text or example output.
