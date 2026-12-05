# Stage 6: three new deterministic tasks through the full pipeline

**Result: 3 of 3 ACCEPTED by `repoforge task validate` (Harbor 0.25), with a determinism ratio of 100%.** The three are `all-or-none`, `max-uses` and `key-value`. A fourth spec, `together-with`, was also ACCEPTED, but it fails the anchor-overlap rule (D7/D11), so it does not count.

| Task | Shape (ops) | Verdict | Harbor matrix | Wrong patches (spec mutants) | Determinism | Build / validate |
|---|---|---|---|---|---|---|
| all-or-none | require_together ×2 + format_error | **ACCEPTED** | oracle 1, nop 0, 4 wrong 0, repeat 1 | 4 in contract; 5/5 compiled mutants killed | 100% (4 holes: 1 deterministic, 3 search) | 36.1 s / 537.1 s |
| max-uses | read_source ×4 → resolve_precedence → accumulate → validate(length) + format_error ×2 | **ACCEPTED** | oracle 1, nop 0, 4 wrong 0, repeat 1 | 4 in contract; 8/8 compiled mutants killed (flip-precedence: no binding, so not compiled) | 100% (6 holes: 2 deterministic, 4 search) | 37.8 s / 532.0 s |
| key-value | read_source(env…) ×4 → resolve_precedence → parse(list) → parse(key=value) → record_state + format_error | **ACCEPTED** | oracle 1, nop 0, 4 wrong 0, repeat 1 | 4 in contract; 4/5 compiled mutants killed (1 survivor is an equivalent mutant) | 100% (1 hole, search) | 35.9 s / 547.4 s |
| together-with (excluded, D11) | require_together ×2 + format_error | ACCEPTED | oracle 1, nop 0, 4 wrong 0, repeat 1 | 4 in contract; 5/5 killed | 100% | 40.3 s / 556.8 s |

- **No hand edits.** Nothing under `contracts/research-ir/` or `tasks/research-ir/` was edited by hand. Every file was produced by `scripts/research/pipeline.py` (spec → reference, tests, mutants, instruction, contract), followed by the unchanged `repoforge task build`. When something was wrong, the generators or bindings were fixed and the files regenerated:
  - a `_` shadowing bug in the together-with template;
  - scalar `default_map` values for multiple params (case generator and interpreter domain);
  - the plain-feature placeholder that dropped `default_map` for guard tests;
  - the indentation of a keyword added to a signature without `**kwargs`.
- **Every attempt that reached `task validate` was ACCEPTED on its first validation.** No REJECTED retries were needed.
- **Provenance:**
  - specs: `human-authored` (this session);
  - reference: `deterministic+search` (bindings plus enumerative hole search);
  - tests, instruction and contract: `deterministic`;
  - wrong patches: `deterministic+search` (the same bindings compiled from mutated IR).

  This is recorded in each contract's `[extensions.repoforge_ir]`.

## Novelty, contamination and duplicates

`repoforge.generation.novelty.check` was run against `docs/evidence/step3/study.json` and the full clone (`origin/main`, all remote branches, later tags):

| New public name | Exists at pin | Added upstream later |
|---|---|---|
| `click.Command(all_or_none=)` | no | no |
| `click.Option(max_uses=)`, `click.Option(min_uses=)` | no | no |
| `click.KeyValue` | no | no |
| `click.Option(together_with=)` | no | no |
| (control) `click.Option(requires=)` | no | **yes**: 72f2aae 2023-07-06. The check does discriminate. |

### Anchor overlap (D7: duplicate if functions-touched Jaccard ≥ 0.5 with an existing task)

Measured with repoforge.packaging.variation.measure over contracts/click/* and contracts/research-ir/*.

| New task | vs | functions Jaccard | files Jaccard | test-API Jaccard |
|---|---|---|---|---|
| click-key-value | click-conflicts-with | 0.00 | 0.00 | 0.36 |
| click-key-value | click-duration | 0.11 | 1.00 | 0.38 |
| click-key-value | click-envvar-error-hint | 0.00 | 0.00 | 0.40 |
| click-key-value | click-invoke-parameter-source | 0.00 | 0.00 | 0.32 |
| click-key-value | click-metavar-ellipsis | 0.00 | 0.00 | 0.40 |
| click-key-value | click-max-uses | 0.00 | 0.00 | 0.69 |
| click-key-value | click-together-with | 0.00 | 0.00 | 0.69 |
| click-max-uses | click-conflicts-with | 0.33 | 1.00 | 0.44 |
| click-max-uses | click-duration | 0.00 | 0.00 | 0.47 |
| click-max-uses | click-envvar-error-hint | 0.00 | 1.00 | 0.50 |
| click-max-uses | click-invoke-parameter-source | 0.00 | 1.00 | 0.32 |
| click-max-uses | click-metavar-ellipsis | 0.00 | 1.00 | 0.50 |
| click-max-uses | click-key-value | 0.00 | 0.00 | 0.69 |
| click-max-uses | click-together-with | 0.40 | 1.00 | 1.00 |
| click-together-with | click-conflicts-with | 0.50 | 1.00 | 0.44 |
| click-together-with | click-duration | 0.00 | 0.00 | 0.47 |
| click-together-with | click-envvar-error-hint | 0.00 | 1.00 | 0.50 |
| click-together-with | click-invoke-parameter-source | 0.00 | 1.00 | 0.32 |
| click-together-with | click-metavar-ellipsis | 0.00 | 1.00 | 0.50 |
| click-together-with | click-key-value | 0.00 | 0.00 | 0.69 |
| click-together-with | click-max-uses | 0.40 | 1.00 | 1.00 |

all-or-none against every other contract: functions Jaccard ≤ 0.17 (it touches `Command.__init__`, `Command._check_all_or_none` and `Command.parse_args`).

**together-with vs conflicts-with = 0.50, so it is a duplicate under D7 and was replaced by all-or-none (D11).** The overlap comes from the binding's anchors: every Option-keyword cross-parameter feature lands in `Option.__init__`, `Option.to_info_dict` and `Command.parse_args`. Anchor reuse is a structural property of binding-based synthesis that Phase 1 must manage (see PHASE0_RESULTS.md).

## Per task

## `all-or-none`

**Verdict: ACCEPTED**

- **Spec:** `specs/click/new/all-or-none.ir.yaml` (provenance `human-authored`).
- **Reference:**
  - compiled in 15 search tries, 25.6 s;
  - holes: 4 (1 deterministic, 3 search, 0 unresolved);
  - **determinism ratio 100%** (no unresolved holes, and no hand edits to generated files).
- **Tests:**
  - 29 derived cases (2 public, used in the instruction and the search; 3 guards) plus 40 differential rows;
  - Docker sanity run: pin {'failed': 66, 'passed': 3}, reference {'passed': 69}.
- **Instruction:** rendered from templates; leak check: no leaks.
- **`task build`:** started 2026-11-25T19:02:19+00:00 UTC, took 36.1s, exit code 0
  ```
  Built tasks/research-ir/click-all-or-none  (build 20261125T190220Z-389033)
    contract   e4b4b9e6669b04b90557c979b9fcccfadf899aa18b1fcbd79ef81fe6365f6f44
    snapshot   snap_64a8928ff8cba9300de9
    baseline   2434 regression tests passing, 0 failing; 3 feature tests pass without the change
    reference  69 feature tests passing
  ```
- **`task validate` (Harbor):** started 2026-11-25T19:21:08+00:00 UTC, took 537.1s, exit code 0

Validation id `20261125T192110Z-30360a`, build `20261125T190220Z-389033`, contract `e4b4b9e6669b04b9`, total 535.7 s.
| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 66/66 pass, guards 3/3 pass | 2434 / 0 | 1m 5s | 38.1 s | ok |
| nop | nop / none | 0 | behaviour 0/66 pass, guards 3/3 pass | 2434 / 0 | 59s | 38.8 s | ok |
| wrong-m1-narrow-sources-tls-group-cli | oracle / m1-narrow-sources-tls-group-cli | 0 | behaviour 16/66 pass, guards 3/3 pass | 2434 / 0 | 1m 5s | 38.4 s | ok |
| wrong-m3-widen-sources-tls-group-config | oracle / m3-widen-sources-tls-group-config | 0 | behaviour 51/66 pass, guards 3/3 pass | 2434 / 0 | 1m 5s | 38.8 s | ok |
| wrong-m4-alter-error-field-group-msg-missing | oracle / m4-alter-error-field-group-msg-missing | 0 | behaviour 11/66 pass, guards 3/3 pass | 2434 / 0 | 1m 3s | 37.4 s | ok |
| wrong-m2-narrow-sources-tls-group-env | oracle / m2-narrow-sources-tls-group-env | 0 | behaviour 52/66 pass, guards 3/3 pass | 2434 / 0 | 1m 8s | 39.5 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 66/66 pass, guards 3/3 pass | 2434 / 0 | 1m 5s | 37.6 s | ok |
- `wrong-m1-narrow-sources-tls-group-cli` (authored): Spec mutant (narrow-sources, node tls_group-cli): Does not count values from cli as explicit
- `wrong-m3-widen-sources-tls-group-config` (authored): Spec mutant (widen-sources, node tls_group-config): Also counts default-map values as explicit
- `wrong-m4-alter-error-field-group-msg-missing` (authored): Spec mutant (alter-error-field, node group_msg-missing): Error message uses given.opts instead of missing.opts for {missing}
- `wrong-m2-narrow-sources-tls-group-env` (authored): Spec mutant (narrow-sources, node tls_group-env): Does not count values from env as explicit
evidence: repoforge-data/research-validations/click-all-or-none/20261125T192110Z-30360a

**Spec mutants** (each compiled through the same bindings; kept as a wrong patch if it is caught):

| Mutant | Kind | Changed node | Compiled | Generated tests failing | Outcome | In contract |
|---|---|---|---|---|---|---|
| `m1-narrow-sources-tls-group-cli` | narrow-sources | tls_group-cli | yes | `test_proxy_group_all_but_proxy_host_c015`, `test_proxy_group_all_but_proxy_port_c020`, `test_proxy_group_all_but_proxy_user_c024` +47 more | killed | yes |
| `m2-narrow-sources-tls-group-env` | narrow-sources | tls_group-env | yes | `test_proxy_group_proxy_host_from_env_c016`, `test_tls_group_cert_from_env_c006`, `test_tls_group_key_from_env_c009` +11 more | killed | yes |
| `m3-widen-sources-tls-group-config` | widen-sources | tls_group-config | yes | `test_proxy_group_proxy_host_from_config_c017`, `test_proxy_group_proxy_port_from_config_c021`, `test_proxy_group_proxy_user_from_config_c025` +12 more | killed | yes |
| `m4-alter-error-field-group-msg-missing` | alter-error-field | group_msg-missing | yes | `test_proxy_group_all_but_proxy_host_c015`, `test_proxy_group_all_but_proxy_port_c020`, `test_proxy_group_all_but_proxy_user_c024` +52 more | killed | yes |
| `m5-alter-error-field-group-msg-given` | alter-error-field | group_msg-given | yes | `test_proxy_group_all_but_proxy_host_c015`, `test_proxy_group_all_but_proxy_port_c020`, `test_proxy_group_all_but_proxy_user_c024` +52 more | killed |  |

Kill rate over compiled, behaviourally different mutants: 5/5.

**Holes (reference):**

| Unit | Hole | Candidates | Chosen | Rung |
|---|---|---|---|---|
| check:all_or_none | raise | 2 (click helpers that raise this error class) | `raise UsageError(<<msg>>, ctx=ctx)` | search |
| check:all_or_none | ctx | 3 (parameters of Command.parse_args (variables in scope)) | `ctx` | search |
| check:all_or_none | index | 10 (every statement boundary in Command.parse_args (9 statements)) | `4` | search |
| api:all_or_none | (template, no holes) | 0 (binding) | `template` | deterministic |

## `max-uses`

**Verdict: ACCEPTED**

- **Spec:** `specs/click/new/max-uses.ir.yaml` (provenance `human-authored`).
- **Reference:**
  - compiled in 1 search tries, 2.0 s;
  - holes: 6 (2 deterministic, 4 search, 0 unresolved);
  - **determinism ratio 100%** (no unresolved holes, and no hand edits to generated files).
- **Tests:**
  - 18 derived cases (2 public, used in the instruction and the search; 3 guards) plus 40 differential rows;
  - Docker sanity run: pin {'failed': 55, 'passed': 3}, reference {'passed': 58}.
- **Instruction:** rendered from templates; leak check: no leaks.
- **`task build`:** started 2026-11-25T18:48:13+00:00 UTC, took 37.8s, exit code 0
  ```
  Built tasks/research-ir/click-max-uses  (build 20261125T184814Z-8d47ae)
    contract   fafcf4394a35b40bdf77f4d0632ad30f983e2313337812f818f6f5d55dfeda35
    snapshot   snap_64a8928ff8cba9300de9
    baseline   2434 regression tests passing, 0 failing; 3 feature tests pass without the change
    reference  58 feature tests passing
  ```
- **`task validate` (Harbor):** started 2026-11-25T19:03:08+00:00 UTC, took 532.0s, exit code 0

Validation id `20261125T190309Z-da5a8a`, build `20261125T184814Z-8d47ae`, contract `fafcf4394a35b40b`, total 531.3 s.
| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 55/55 pass, guards 3/3 pass | 2434 / 0 | 1m 7s | 38.9 s | ok |
| nop | nop / none | 0 | behaviour 0/55 pass, guards 3/3 pass | 2434 / 0 | 1m 4s | 44.3 s | ok |
| wrong-m2-shift-boundary-tag-uses | oracle / m2-shift-boundary-tag-uses | 0 | behaviour 42/55 pass, guards 3/3 pass | 2434 / 0 | 1m 1s | 36.0 s | ok |
| wrong-m4-drop-validate-tag-min | oracle / m4-drop-validate-tag-min | 0 | behaviour 33/55 pass, guards 3/3 pass | 2434 / 0 | 1m 6s | 40.7 s | ok |
| wrong-m5-alter-error-field-too-many-msg-option | oracle / m5-alter-error-field-too-many-msg-option | 0 | behaviour 53/55 pass, guards 3/3 pass | 2434 / 0 | 1m 3s | 36.4 s | ok |
| wrong-m3-shift-boundary-tag-min-min | oracle / m3-shift-boundary-tag-min-min | 0 | behaviour 43/55 pass, guards 3/3 pass | 2434 / 0 | 1m 2s | 36.2 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 55/55 pass, guards 3/3 pass | 2434 / 0 | 1m 3s | 37.7 s | ok |
- `wrong-m2-shift-boundary-tag-uses` (authored): Spec mutant (shift-boundary, node tag_uses): Off by one at max_count=3 for tag
- `wrong-m4-drop-validate-tag-min` (authored): Spec mutant (drop-validate, node tag_min): Does not check length on tag at all
- `wrong-m5-alter-error-field-too-many-msg-option` (authored): Spec mutant (alter-error-field, node too_many_msg-option): Error message uses count instead of param.opts for {option}
- `wrong-m3-shift-boundary-tag-min-min` (authored): Spec mutant (shift-boundary, node tag_min-min): Off by one at the min bound of tag (length min=2 treated as exclusive)
evidence: repoforge-data/research-validations/click-max-uses/20261125T190309Z-da5a8a

**Spec mutants** (each compiled through the same bindings; kept as a wrong patch if it is caught):

| Mutant | Kind | Changed node | Compiled | Generated tests failing | Outcome | In contract |
|---|---|---|---|---|---|---|
| `m1-flip-precedence-tag-src` | flip-precedence | tag_src | no | - | did not compile (unresolved hole) |  |
| `m2-shift-boundary-tag-uses` | shift-boundary | tag_uses | yes | `test_tag_uses_3_uses_c012`, `test_tag_uses_3_uses_from_env_c013` +11 more | killed | yes |
| `m3-shift-boundary-tag-min-min` | shift-boundary | tag_min-min | yes | `test_tag_uses_2_uses_c010`, `test_tag_uses_2_uses_from_env_c011` +10 more | killed | yes |
| `m4-drop-validate-tag-min` | drop-validate | tag_min | yes | `test_tag_src_cli_and_config_c005`, `test_tag_src_cli_and_default_c006`, `test_tag_src_cli_and_env_c004` +19 more | killed | yes |
| `m5-alter-error-field-too-many-msg-option` | alter-error-field | too_many_msg-option | yes | `test_tag_uses_4_uses_c014`, `test_tag_uses_4_uses_from_env_c015` | killed | yes |
| `m6-alter-error-field-too-many-msg-count` | alter-error-field | too_many_msg-count | yes | `test_tag_uses_4_uses_c014`, `test_tag_uses_4_uses_from_env_c015` | killed |  |
| `m7-alter-error-field-too-many-msg-limit` | alter-error-field | too_many_msg-limit | yes | `test_tag_uses_4_uses_c014`, `test_tag_uses_4_uses_from_env_c015` | killed |  |
| `m8-alter-error-field-too-few-msg-count` | alter-error-field | too_few_msg-count | yes | `test_tag_src_cli_and_config_c005`, `test_tag_src_cli_and_default_c006`, `test_tag_src_cli_and_env_c004` +19 more | killed |  |
| `m9-alter-error-field-too-few-msg-limit` | alter-error-field | too_few_msg-limit | yes | `test_tag_src_cli_and_config_c005`, `test_tag_src_cli_and_default_c006`, `test_tag_src_cli_and_env_c004` +19 more | killed |  |

Kill rate over compiled, behaviourally different mutants: 8/8.

**Holes (reference):**

| Unit | Hole | Candidates | Chosen | Rung |
|---|---|---|---|---|
| option-checks | raise_usage | 2 (click helpers that raise this error class) | `raise UsageError(<<msg>>, ctx=ctx)` | search |
| option-checks | raise_bad_parameter | 2 (click helpers that raise this error class) | `raise BadParameter(<<msg>>, ctx=ctx, param=self)` | search |
| option-checks | sentinel | 2 (module-level names in core.py that mark a missing value) | `UNSET` | search |
| option-checks | index | 3 (every statement boundary in Option.process_value (2 statements)) | `0` | search |
| api:max_uses | (template, no holes) | 0 (binding) | `template` | deterministic |
| api:min_uses | (template, no holes) | 0 (binding) | `template` | deterministic |

## `key-value`

**Verdict: ACCEPTED**

- **Spec:** `specs/click/new/key-value.ir.yaml` (provenance `human-authored`).
- **Reference:**
  - compiled in 1 search tries, 1.9 s;
  - holes: 1 (0 deterministic, 1 search, 0 unresolved);
  - **determinism ratio 100%** (no unresolved holes, and no hand edits to generated files).
- **Tests:**
  - 24 derived cases (4 public, used in the instruction and the search; 0 guards) plus 40 differential rows;
  - Docker sanity run: pin {'failed': 64}, reference {'passed': 64}.
- **Instruction:** rendered from templates; leak check: no leaks.
- **`task build`:** started 2026-11-25T18:48:52+00:00 UTC, took 35.9s, exit code 0
  ```
  Built tasks/research-ir/click-key-value  (build 20261125T184852Z-bd0999)
    contract   b889944ba86f9c53b857e73275d1ba057abcf484ac48d8d40b44f419177b0850
    snapshot   snap_64a8928ff8cba9300de9
    baseline   2434 regression tests passing, 0 failing; 0 feature tests pass without the change
    reference  64 feature tests passing
  ```
- **`task validate` (Harbor):** started 2026-11-25T19:12:00+00:00 UTC, took 547.4s, exit code 0

Validation id `20261125T191211Z-817732`, build `20261125T184852Z-bd0999`, contract `b889944ba86f9c53`, total 536.3 s.
| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 64/64 pass, no guards | 2434 / 0 | 1m 3s | 38.0 s | ok |
| nop | nop / none | 0 | behaviour 0/64 pass, no guards | 2434 / 0 | 1m 2s | 40.4 s | ok |
| wrong-m2-alter-error-field-pair-msg-value | oracle / m2-alter-error-field-pair-msg-value | 0 | behaviour 60/64 pass, no guards | 2434 / 0 | 1m 6s | 38.0 s | ok |
| wrong-m4-alter-grammar-def-split-drop-empty | oracle / m4-alter-grammar-def-split-drop-empty | 0 | behaviour 62/64 pass, no guards | 2434 / 0 | 1m 4s | 36.8 s | ok |
| wrong-m5-alter-grammar-def-pair-strip | oracle / m5-alter-grammar-def-pair-strip | 0 | behaviour 63/64 pass, no guards | 2434 / 0 | 1m 9s | 42.6 s | ok |
| wrong-m6-alter-grammar-def-pair-key-pattern | oracle / m6-alter-grammar-def-pair-key-pattern | 0 | behaviour 63/64 pass, no guards | 2434 / 0 | 1m 3s | 36.5 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 64/64 pass, no guards | 2434 / 0 | 1m 3s | 37.2 s | ok |
- `wrong-m2-alter-error-field-pair-msg-value` (authored): Spec mutant (alter-error-field, node pair_msg-value): Error message uses raw.str instead of raw.repr for {value}
- `wrong-m4-alter-grammar-def-split-drop-empty` (authored): Spec mutant (alter-grammar, node def_split-drop_empty): Grammar of define with drop_empty=False
- `wrong-m5-alter-grammar-def-pair-strip` (authored): Spec mutant (alter-grammar, node def_pair-strip): Grammar of define with strip=False
- `wrong-m6-alter-grammar-def-pair-key-pattern` (authored): Spec mutant (alter-grammar, node def_pair-key-pattern): Accepts keys starting with a digit for define
evidence: repoforge-data/research-validations/click-key-value/20261125T191211Z-817732

**Spec mutants** (each compiled through the same bindings; kept as a wrong patch if it is caught):

| Mutant | Kind | Changed node | Compiled | Generated tests failing | Outcome | In contract |
|---|---|---|---|---|---|---|
| `m1-flip-precedence-def-src` | flip-precedence | def_src | no | - | did not compile (unresolved hole) |  |
| `m2-alter-error-field-pair-msg-value` | alter-error-field | pair_msg-value | yes | `test_def_pair_bad_key_c021`, `test_def_pair_empty_c022`, `test_def_pair_empty_key_c020` +1 more | killed | yes |
| `m3-alter-grammar-def-split-strip-items` | alter-grammar | def_split-strip_items | yes | - | survived |  |
| `m4-alter-grammar-def-split-drop-empty` | alter-grammar | def_split-drop_empty | yes | `test_def_split_empty_item_c012`, `test_def_split_trailing_c014` | killed | yes |
| `m5-alter-grammar-def-pair-strip` | alter-grammar | def_pair-strip | yes | `test_def_pair_padded_c018` | killed | yes |
| `m6-alter-grammar-def-pair-key-pattern` | alter-grammar | def_pair-key-pattern | yes | `test_def_pair_bad_key_c021` | killed | yes |

Kill rate over compiled, behaviourally different mutants: 4/5.

**Holes (reference):**

| Unit | Hole | Candidates | Chosen | Rung |
|---|---|---|---|---|
| type:KeyValue | raise_bad_parameter | 2 (click helpers that raise this error class) | `self.fail(<<msg>>, param, ctx)` | search |

## `together-with`

**Verdict: ACCEPTED**

- **Spec:** `specs/click/new/together-with.ir.yaml` (provenance `human-authored`).
- **Reference:**
  - compiled in 15 search tries, 22.7 s;
  - holes: 4 (1 deterministic, 3 search, 0 unresolved);
  - **determinism ratio 100%** (no unresolved holes, and no hand edits to generated files).
- **Tests:**
  - 23 derived cases (2 public, used in the instruction and the search; 3 guards) plus 40 differential rows;
  - Docker sanity run: pin {'failed': 60, 'passed': 3}, reference {'passed': 63}.
- **Instruction:** rendered from templates; leak check: no leaks.
- **`task build`:** started 2026-11-25T18:47:29+00:00 UTC, took 40.3s, exit code 0
  ```
  Built tasks/research-ir/click-together-with  (build 20261125T184730Z-4bd6c1)
    contract   5748dcde67d1a963f9c75e4efc2c0c24b5d11022c50ad424860dbfe9b02fa145
    snapshot   snap_64a8928ff8cba9300de9
    baseline   2434 regression tests passing, 0 failing; 3 feature tests pass without the change
    reference  63 feature tests passing
  ```
- **`task validate` (Harbor):** started 2026-11-25T18:49:31+00:00 UTC, took 556.8s, exit code 0

Validation id `20261125T184931Z-7432ea`, build `20261125T184730Z-4bd6c1`, contract `5748dcde67d1a963`, total 556.1 s.
| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 60/60 pass, guards 3/3 pass | 2434 / 0 | 1m 7s | 41.1 s | ok |
| nop | nop / none | 0 | behaviour 0/60 pass, guards 3/3 pass | 2434 / 0 | 1m 1s | 41.4 s | ok |
| wrong-m1-narrow-sources-login-pair-cli | oracle / m1-narrow-sources-login-pair-cli | 0 | behaviour 18/60 pass, guards 3/3 pass | 2434 / 0 | 1m 5s | 36.1 s | ok |
| wrong-m3-widen-sources-login-pair-config | oracle / m3-widen-sources-login-pair-config | 0 | behaviour 45/60 pass, guards 3/3 pass | 2434 / 0 | 1m 10s | 41.7 s | ok |
| wrong-m4-alter-error-field-missing-msg-given | oracle / m4-alter-error-field-missing-msg-given | 0 | behaviour 17/60 pass, guards 3/3 pass | 2434 / 0 | 1m 7s | 38.7 s | ok |
| wrong-m2-narrow-sources-login-pair-env | oracle / m2-narrow-sources-login-pair-env | 0 | behaviour 47/60 pass, guards 3/3 pass | 2434 / 0 | 1m 3s | 37.8 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 60/60 pass, guards 3/3 pass | 2434 / 0 | 1m 6s | 37.4 s | ok |
- `wrong-m1-narrow-sources-login-pair-cli` (authored): Spec mutant (narrow-sources, node login_pair-cli): Does not count values from cli as explicit
- `wrong-m3-widen-sources-login-pair-config` (authored): Spec mutant (widen-sources, node login_pair-config): Also counts default-map values as explicit
- `wrong-m4-alter-error-field-missing-msg-given` (authored): Spec mutant (alter-error-field, node missing_msg-given): Error message uses missing.opts instead of given.opts for {given}
- `wrong-m2-narrow-sources-login-pair-env` (authored): Spec mutant (narrow-sources, node login_pair-env): Does not count values from env as explicit
evidence: repoforge-data/research-validations/click-together-with/20261125T184931Z-7432ea

**Spec mutants** (each compiled through the same bindings; kept as a wrong patch if it is caught):

| Mutant | Kind | Changed node | Compiled | Generated tests failing | Outcome | In contract |
|---|---|---|---|---|---|---|
| `m1-narrow-sources-login-pair-cli` | narrow-sources | login_pair-cli | yes | `test_address_pair_all_but_host_c015`, `test_address_pair_host_from_config_c017`, `test_address_pair_host_from_default_c018` +39 more | killed | yes |
| `m2-narrow-sources-login-pair-env` | narrow-sources | login_pair-env | yes | `test_address_pair_host_from_env_c016`, `test_login_pair_password_from_env_c009`, `test_login_pair_user_from_env_c006` +10 more | killed | yes |
| `m3-widen-sources-login-pair-config` | widen-sources | login_pair-config | yes | `test_address_pair_host_from_config_c017`, `test_address_pair_port_from_config_c019`, `test_login_pair_password_from_config_c010` +12 more | killed | yes |
| `m4-alter-error-field-missing-msg-given` | alter-error-field | missing_msg-given | yes | `test_address_pair_all_but_host_c015`, `test_address_pair_host_from_config_c017`, `test_address_pair_host_from_default_c018` +40 more | killed | yes |
| `m5-alter-error-field-missing-msg-missing` | alter-error-field | missing_msg-missing | yes | `test_address_pair_all_but_host_c015`, `test_address_pair_host_from_config_c017`, `test_address_pair_host_from_default_c018` +40 more | killed |  |

Kill rate over compiled, behaviourally different mutants: 5/5.

**Holes (reference):**

| Unit | Hole | Candidates | Chosen | Rung |
|---|---|---|---|---|
| check:together_with | raise | 2 (click helpers that raise this error class) | `raise UsageError(<<msg>>, ctx=ctx)` | search |
| check:together_with | ctx | 3 (parameters of Command.parse_args (variables in scope)) | `ctx` | search |
| check:together_with | index | 10 (every statement boundary in Command.parse_args (9 statements)) | `4` | search |
| api:together_with | (template, no holes) | 0 (binding) | `template` | deterministic |

