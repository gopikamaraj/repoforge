| Task | Tier | Secret-named names | Spec lint | Example output | Test output | Patch messages | Callback observations (not echoes, FM-D3) | Echo |
|---|---|---|---|---|---|---|---|---|
| `step2-conflicts-with` | reference example | `key` | 0 | 0 | 0 | 0 | 0 | no |
| `step2-duration` | reference example | `keys` | 0 | 0 | 0 | 0 | 0 | no |
| `step2-envvar-error-hint` | reference example | - | 0 | 0 | 0 | 0 | 0 | no |
| `step2-invoke-parameter-source` | reference example | `--secret`, `secret` | 0 | 0 | 0 | 0 | 0 | no |
| `step2-metavar-ellipsis` | reference example | - | 0 | 0 | 0 | 0 | 0 | no |
| `format-test-result` | generated (LLM-first flow) | - | 0 | 0 | 0 | 0 | 0 | no |
| `missing-prerequisite-error` | generated (LLM-first flow) | `--key`, `key` | 0 | 0 | 0 | 0 | 0 | no |
| `pass-meta-key-factory` | generated (LLM-first flow) | `Key`, `KeyError`, `key`, `keys`, `missing_key`, `my_key`, `pass_meta_key`, `test_pass_meta_key_keyword_only_factory`, `test_pass_meta_key_signature_is_correct` | 0 | 0 | 0 | 0 | 0 | no |
| `format-help-list` | generated (LLM-first flow) | - | 0 | 0 | 0 | 0 | 0 | no |
| `all-or-none` | spec-compiled (hand-specced) | `--key`, `_key`, `key`, `test_tls_group_key_from_config_c010`, `test_tls_group_key_from_default_c011`, `test_tls_group_key_from_env_c009` | 0 | 0 | 0 | 0 | 5 | no |
| `max-uses` | spec-compiled (hand-specced) | - | 0 | 0 | 0 | 0 | 0 | no |
| `key-value` | spec-compiled (hand-specced) | `KeyValue`, `key`, `key_value`, `test_def_pair_bad_key_c021`, `test_def_pair_empty_key_c020` | 0 | 0 | 0 | 0 | 0 | no |
| `env-presence` | spec-compiled (hand-specced) | - | 0 | 0 | 0 | 0 | 0 | no |
| `envvar-first` | spec-compiled (hand-specced) | - | 0 | 0 | 0 | 0 | 0 | no |
| `option-example` | spec-compiled (hand-specced) | - | 0 | 0 | 0 | 0 | 0 | no |
| `count-range` | spec-compiled (hand-specced) | - | 0 | 0 | 0 | 0 | 0 | no |
| `default-context` | spec-compiled (hand-specced) | - | 0 | 0 | 0 | 0 | 0 | no |
| `variadic-min` | Phase 5 (advisor) | - | 0 | 0 | 0 | 0 | 0 | no |
| `count-cap` | Phase 5 (advisor) | - | 0 | 0 | 0 | 0 | 0 | no |
| `value-pattern` | Phase 5 (advisor) | - | 0 | 0 | 0 | 0 | 0 | no |
| `trim-value-min-size-value-regex` | generated (specgen round 2) | `--token`, `test_token_length_min_min_2_chars_c012`, `test_token_length_min_min_3_chars_c013`, `test_token_length_min_min_4_chars_c014`, `test_token_pattern_mismatch_c017`, `test_token_src_cli_and_config_c006`, `test_token_src_cli_and_default_c007`, `test_token_src_cli_and_env_c005`, `test_token_src_cli_only_c001`, `test_token_src_config_and_default_c010`, `test_token_src_config_only_c003`, `test_token_src_default_only_c004`, `test_token_src_env_and_config_c008`, `test_token_src_env_and_default_c009`, `test_token_src_env_only_c002`, `test_token_strip_padded_c011`, `token`, `token_length_min`, `token_length_min_msg`, `token_pattern`, `token_pattern_msg`, `token_src`, `token_strip` | 1 | 1 | 1 | 0 | 10 | **yes** |
| `trim-whitespace` | generated (specgen round 2) | `token_normalize_func` | 0 | 0 | 0 | 0 | 0 | no |
| `strip-value` | generated (specgen round 2) | `--token`, `key`, `test_token_src_cli_and_config_c006`, `test_token_src_cli_and_default_c007`, `test_token_src_cli_and_env_c005`, `test_token_src_cli_only_c001`, `test_token_src_config_and_default_c010`, `test_token_src_config_only_c003`, `test_token_src_default_only_c004`, `test_token_src_env_and_config_c008`, `test_token_src_env_and_default_c009`, `test_token_src_env_only_c002`, `test_token_strip_padded_c011`, `token`, `token_normalize_func`, `token_src`, `token_strip` | 0 | 0 | 0 | 0 | 6 | no |
