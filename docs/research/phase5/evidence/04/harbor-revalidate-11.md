# Factory report (repoforge-0.1.0, 2026-11-28 19:47 UTC)

11 contract(s), 11 accepted, total wall time 10693.4 s (178.2 min).

Feature tests are split into **behaviour** tests (must fail without the change) and **guard** tests (already pass at the pin; must pass with and without the change). The validator enforces both groups in the oracle and nop runs, not only the reward.

| Contract | Type | Prior attempt | Verdict | Oracle | Nop | Wrong patches (derived from public PRs) | Wrong-patch rewards | Oracle repeat | Repro pin -> ref | Build s | Validate s | Total s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `all-or-none` | feature | none | **ACCEPTED** | 1 (behaviour 66/66 pass, guards 3/3 pass) | 0 (behaviour 0/66 pass, guards 3/3 pass) | 4 (0) | 0,0,0,0 | 1 (behaviour 66/66 pass, guards 3/3 pass) | - | 121.8 | 1340.2 | 1461.9 |
| `argument-envvar-help` | feature | none | **ACCEPTED** | 1 (behaviour 43/43 pass, guards 1/1 pass) | 0 (behaviour 0/43 pass, guards 1/1 pass) | 2 (0) | 0,0 | 1 (behaviour 43/43 pass, guards 1/1 pass) | - | 95.1 | 915.4 | 1010.5 |
| `argument-hint` | feature | none | **ACCEPTED** | 1 (behaviour 19/19 pass, guards 1/1 pass) | 0 (behaviour 0/19 pass, guards 1/1 pass) | 2 (0) | 0,0 | 1 (behaviour 19/19 pass, guards 1/1 pass) | - | 98.0 | 900.2 | 998.2 |
| `count-range` | feature | none | **ACCEPTED** | 1 (behaviour 70/70 pass, guards 1/1 pass) | 0 (behaviour 0/70 pass, guards 1/1 pass) | 2 (0) | 0,0 | 1 (behaviour 70/70 pass, guards 1/1 pass) | - | 127.2 | 867.7 | 995.0 |
| `default-context` | change | none | **ACCEPTED** | 1 (behaviour 40/40 pass, guards 27/27 pass) | 0 (behaviour 0/40 pass, guards 27/27 pass) | 2 (0) | 0,0 | 1 (behaviour 40/40 pass, guards 27/27 pass) | - | 88.8 | 655.7 | 744.5 |
| `env-presence` | feature | none | **ACCEPTED** | 1 (behaviour 66/66 pass, no guards) | 0 (behaviour 0/66 pass, no guards) | 2 (0) | 0,0 | 1 (behaviour 66/66 pass, no guards) | - | 71.4 | 763.0 | 834.4 |
| `envvar-first` | feature | none | **ACCEPTED** | 1 (behaviour 63/63 pass, no guards) | 0 (behaviour 0/63 pass, no guards) | 2 (0) | 0,0 | 1 (behaviour 63/63 pass, no guards) | - | 86.7 | 813.7 | 900.3 |
| `key-value` | feature | none | **ACCEPTED** | 1 (behaviour 64/64 pass, no guards) | 0 (behaviour 0/64 pass, no guards) | 4 (0) | 0,0,0,0 | 1 (behaviour 64/64 pass, no guards) | - | 62.8 | 844.8 | 907.6 |
| `max-uses` | feature | none | **ACCEPTED** | 1 (behaviour 55/55 pass, guards 3/3 pass) | 0 (behaviour 0/55 pass, guards 3/3 pass) | 4 (0) | 0,0,0,0 | 1 (behaviour 55/55 pass, guards 3/3 pass) | - | 61.2 | 842.2 | 903.3 |
| `option-example` | feature | none | **ACCEPTED** | 1 (behaviour 79/79 pass, guards 2/2 pass) | 0 (behaviour 0/79 pass, guards 2/2 pass) | 4 (0) | 0,0,0,0 | 1 (behaviour 79/79 pass, guards 2/2 pass) | - | 61.9 | 902.7 | 964.5 |
| `option-hint` | feature | none | **ACCEPTED** | 1 (behaviour 48/48 pass, guards 2/2 pass) | 0 (behaviour 0/48 pass, guards 2/2 pass) | 4 (0) | 0,0,0,0 | 1 (behaviour 48/48 pass, guards 2/2 pass) | - | 67.7 | 905.4 | 973.1 |

## What the guard tests protect

- `all-or-none` (3 guards): Guard tests run the same command without the new keyword and check that click behaves exactly as before.
- `argument-envvar-help` (1 guards): Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.
- `argument-hint` (1 guards): Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.
- `count-range` (1 guards): Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.
- `default-context` (27 guards): Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.
- `env-presence` (0 guards): no guards; every feature test needs the change.
- `envvar-first` (0 guards): no guards; every feature test needs the change.
- `key-value` (0 guards): no guards; every feature test needs the change.
- `max-uses` (3 guards): Guard tests run the same command without the new keyword and check that click behaves exactly as before.
- `option-example` (2 guards): Guard tests run the same command without the new keyword and check that click behaves exactly as before.
- `option-hint` (2 guards): Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.

## Wrong patches

- `all-or-none` / `m1-narrow-sources-tls-group-cli` (authored): Spec mutant (narrow-sources, node tls_group-cli): Does not count values from cli as explicit
- `all-or-none` / `m3-widen-sources-tls-group-config` (authored): Spec mutant (widen-sources, node tls_group-config): Also counts default-map values as explicit
- `all-or-none` / `m4-alter-error-field-group-msg-missing` (authored): Spec mutant (alter-error-field, node group_msg-missing): Error message uses given.opts instead of missing.opts for {missing}
- `all-or-none` / `m2-narrow-sources-tls-group-env` (authored): Spec mutant (narrow-sources, node tls_group-env): Does not count values from env as explicit
- `argument-envvar-help` / `m1-drop-help-fragment-help-env` (authored): Spec mutant (drop-help-fragment, node help_env): Help record omits the envvar  item
- `argument-envvar-help` / `m2-alter-help-template-help-env` (authored): Spec mutant (alter-help-template, node help_env): Help item worded 'env var ({value})'
- `argument-hint` / `m1-drop-help-fragment-help-hint` (authored): Spec mutant (drop-help-fragment, node help_hint): Help record omits the attr hint item
- `argument-hint` / `m2-alter-help-template-help-hint` (authored): Spec mutant (alter-help-template, node help_hint): Help item worded 'hint ({value})'
- `count-range` / `m3-flip-range-help-verbose-count` (authored): Spec mutant (flip-range-help, node verbose_count): Count options' range item is shown regardless of the rule
- `count-range` / `m4-drop-keyword-effect-verbose-count` (authored): Spec mutant (drop-keyword-effect, node verbose_count): `show_count_range` is accepted but does not show the range
- `default-context` / `m4-alter-pass-ctx-user-call` (authored): Spec mutant (alter-pass-ctx, node user_call): The context is passed under the rule 'one-param-functions'
- `default-context` / `m5-alter-pass-ctx-user-call` (authored): Spec mutant (alter-pass-ctx, node user_call): The context is passed under the rule 'any-param'
- `env-presence` / `m6-drop-declare-check-presence-needs-envvar` (authored): Spec mutant (drop-declare-check, node presence_needs_envvar): Does not reject declarations where "'env_presence' requires 'envvar' to be set." applies
- `env-presence` / `m7-flip-activate-env-all` (authored): Spec mutant (flip-activate-env, node all): Every flag's envvar read as a boolean word: presence never activates
- `envvar-first` / `m1-flip-precedence-region-src` (authored): Spec mutant (flip-precedence, node region_src): Prefers cli over env for region
- `envvar-first` / `m3-drop-declare-check-first-needs-envvar` (authored): Spec mutant (drop-declare-check, node first_needs_envvar): Does not reject declarations where "'envvar_first' requires 'envvar' to be set." applies
- `key-value` / `m2-alter-error-field-pair-msg-value` (authored): Spec mutant (alter-error-field, node pair_msg-value): Error message uses raw.str instead of raw.repr for {value}
- `key-value` / `m4-alter-grammar-def-split-drop-empty` (authored): Spec mutant (alter-grammar, node def_split-drop_empty): Grammar of define with drop_empty=False
- `key-value` / `m5-alter-grammar-def-pair-strip` (authored): Spec mutant (alter-grammar, node def_pair-strip): Grammar of define with strip=False
- `key-value` / `m6-alter-grammar-def-pair-key-pattern` (authored): Spec mutant (alter-grammar, node def_pair-key-pattern): Accepts keys starting with a digit for define
- `max-uses` / `m2-shift-boundary-tag-uses` (authored): Spec mutant (shift-boundary, node tag_uses): Off by one at max_count=3 for tag
- `max-uses` / `m4-drop-validate-tag-min` (authored): Spec mutant (drop-validate, node tag_min): Does not check length on tag at all
- `max-uses` / `m5-alter-error-field-too-many-msg-option` (authored): Spec mutant (alter-error-field, node too_many_msg-option): Error message uses count instead of param.opts for {option}
- `max-uses` / `m3-shift-boundary-tag-min-min` (authored): Spec mutant (shift-boundary, node tag_min-min): Off by one at the min bound of tag (length min=2 treated as exclusive)
- `option-example` / `m2-flip-precedence-user-src` (authored): Spec mutant (flip-precedence, node user_src): Prefers config over cli for user
- `option-example` / `m11-drop-help-fragment-help-example` (authored): Spec mutant (drop-help-fragment, node help_example): Help record omits the attr example item
- `option-example` / `m12-alter-help-template-help-example` (authored): Spec mutant (alter-help-template, node help_example): Help item worded 'e.g. ({value})'
- `option-example` / `m3-flip-precedence-mode-src` (authored): Spec mutant (flip-precedence, node mode_src): Prefers env over cli for mode
- `option-hint` / `m1-drop-help-fragment-help-default` (authored): Spec mutant (drop-help-fragment, node help_default): Help record omits the default  item
- `option-hint` / `m2-alter-help-template-help-default` (authored): Spec mutant (alter-help-template, node help_default): Help item worded 'default ({value})'
- `option-hint` / `m5-drop-declare-check-hint-not-empty` (authored): Spec mutant (drop-declare-check, node hint_not_empty): Does not reject declarations where 'hint must not be empty.' applies
- `option-hint` / `m3-drop-help-fragment-help-hint` (authored): Spec mutant (drop-help-fragment, node help_hint): Help record omits the attr hint item

## Evidence

- `all-or-none`: `workspace/p5-harbor/revalidate-11/validations/click-all-or-none/20261128T165143Z-6845ec`
- `argument-envvar-help`: `workspace/p5-harbor/revalidate-11/validations/click-argument-envvar-help/20261128T171538Z-ceab63`
- `argument-hint`: `workspace/p5-harbor/revalidate-11/validations/click-argument-hint/20261128T173231Z-106269`
- `count-range`: `workspace/p5-harbor/revalidate-11/validations/click-count-range/20261128T174939Z-d9ef31`
- `default-context`: `workspace/p5-harbor/revalidate-11/validations/click-default-context/20261128T180535Z-e8cf74`
- `env-presence`: `workspace/p5-harbor/revalidate-11/validations/click-env-presence/20261128T181742Z-3729ec`
- `envvar-first`: `workspace/p5-harbor/revalidate-11/validations/click-envvar-first/20261128T183152Z-4dde7b`
- `key-value`: `workspace/p5-harbor/revalidate-11/validations/click-key-value/20261128T184628Z-173048`
- `max-uses`: `workspace/p5-harbor/revalidate-11/validations/click-max-uses/20261128T190134Z-89198a`
- `option-example`: `workspace/p5-harbor/revalidate-11/validations/click-option-example/20261128T191638Z-126ee1`
- `option-hint`: `workspace/p5-harbor/revalidate-11/validations/click-option-hint/20261128T193249Z-db9574`
