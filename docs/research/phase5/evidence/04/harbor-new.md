# Factory report (repoforge-0.1.0, 2026-11-28 16:15 UTC)

6 contract(s), 6 accepted, total wall time 5202.8 s (86.7 min).

Feature tests are split into **behaviour** tests (must fail without the change) and **guard** tests (already pass at the pin; must pass with and without the change). The validator enforces both groups in the oracle and nop runs, not only the reward.

| Contract | Type | Prior attempt | Verdict | Oracle | Nop | Wrong patches (derived from public PRs) | Wrong-patch rewards | Oracle repeat | Repro pin -> ref | Build s | Validate s | Total s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `argument-lowercase` | feature | none | **ACCEPTED** | 1 (behaviour 51/51 pass, no guards) | 0 (behaviour 0/51 pass, no guards) | 2 (0) | 0,0 | 1 (behaviour 51/51 pass, no guards) | - | 55.6 | 578.7 | 634.3 |
| `count-cap` | feature | none | **ACCEPTED** | 1 (behaviour 58/58 pass, guards 2/2 pass) | 0 (behaviour 0/58 pass, guards 2/2 pass) | 2 (0) | 0,0 | 1 (behaviour 58/58 pass, guards 2/2 pass) | - | 61.2 | 638.4 | 699.5 |
| `max-value` | feature | none | **ACCEPTED** | 1 (behaviour 56/56 pass, guards 2/2 pass) | 0 (behaviour 0/56 pass, guards 2/2 pass) | 4 (0) | 0,0,0,0 | 1 (behaviour 56/56 pass, guards 2/2 pass) | - | 62.0 | 976.5 | 1038.6 |
| `strip-length` | feature | none | **ACCEPTED** | 1 (behaviour 56/56 pass, guards 3/3 pass) | 0 (behaviour 0/56 pass, guards 3/3 pass) | 4 (0) | 0,0,0,0 | 1 (behaviour 56/56 pass, guards 3/3 pass) | - | 70.8 | 972.9 | 1043.7 |
| `value-pattern` | feature | none | **ACCEPTED** | 1 (behaviour 51/51 pass, guards 1/1 pass) | 0 (behaviour 0/51 pass, guards 1/1 pass) | 2 (0) | 0,0 | 1 (behaviour 51/51 pass, guards 1/1 pass) | - | 72.6 | 668.2 | 740.8 |
| `variadic-min` | feature | none | **ACCEPTED** | 1 (behaviour 53/53 pass, guards 3/3 pass) | 0 (behaviour 0/53 pass, guards 3/3 pass) | 4 (0) | 0,0,0,0 | 1 (behaviour 53/53 pass, guards 3/3 pass) | - | 87.8 | 958.1 | 1045.9 |

## What the guard tests protect

- `argument-lowercase` (0 guards): no guards; every feature test needs the change.
- `count-cap` (2 guards): Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.
- `max-value` (2 guards): Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.
- `strip-length` (3 guards): Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.
- `value-pattern` (1 guards): Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.
- `variadic-min` (3 guards): Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.

## Wrong patches

- `argument-lowercase` / `m2-drop-transform-c-low` (authored): Spec mutant (drop-transform, node c_low): Does not apply lower to color
- `argument-lowercase` / `m3-alter-transform-c-low` (authored): Spec mutant (alter-transform, node c_low): Applies strip instead of lower to color
- `count-cap` / `m2-shift-boundary-v-max-max` (authored): Spec mutant (shift-boundary, node v_max-max): Off by one at the max bound of verbose (range max=3 treated as exclusive)
- `count-cap` / `m3-drop-validate-v-max` (authored): Spec mutant (drop-validate, node v_max): Does not check range on verbose at all
- `max-value` / `m2-shift-boundary-w-max-max` (authored): Spec mutant (shift-boundary, node w_max-max): Off by one at the max bound of workers (range max=8 treated as exclusive)
- `max-value` / `m3-drop-validate-w-max` (authored): Spec mutant (drop-validate, node w_max): Does not check range on workers at all
- `max-value` / `m4-drop-help-fragment-help-max` (authored): Spec mutant (drop-help-fragment, node help_max): Help record omits the attr max_value item
- `max-value` / `m5-alter-help-template-help-max` (authored): Spec mutant (alter-help-template, node help_max): Help item worded 'max ({value})'
- `strip-length` / `m2-shift-boundary-u-len-min` (authored): Spec mutant (shift-boundary, node u_len-min): Off by one at the min bound of user (length min=3 treated as exclusive)
- `strip-length` / `m3-drop-validate-u-len` (authored): Spec mutant (drop-validate, node u_len): Does not check length on user at all
- `strip-length` / `m4-drop-transform-u-strip` (authored): Spec mutant (drop-transform, node u_strip): Does not apply strip to user
- `strip-length` / `m5-alter-transform-u-strip` (authored): Spec mutant (alter-transform, node u_strip): Applies lower instead of strip to user
- `value-pattern` / `m2-drop-validate-c-pat` (authored): Spec mutant (drop-validate, node c_pat): Does not check regex on code at all
- `value-pattern` / `m3-alter-error-field-no-match-msg-value` (authored): Spec mutant (alter-error-field, node no_match_msg-value): Error message uses raw.str instead of raw.repr for {value}
- `variadic-min` / `m2-shift-boundary-files-min-min` (authored): Spec mutant (shift-boundary, node files_min-min): Off by one at the min bound of files (length min=2 treated as exclusive)
- `variadic-min` / `m3-drop-validate-files-min` (authored): Spec mutant (drop-validate, node files_min): Does not check length on files at all
- `variadic-min` / `m4-alter-error-field-too-few-msg-limit` (authored): Spec mutant (alter-error-field, node too_few_msg-limit): Error message uses count instead of limit for {limit}
- `variadic-min` / `m5-alter-error-field-too-few-msg-count` (authored): Spec mutant (alter-error-field, node too_few_msg-count): Error message uses limit instead of count for {count}

## Evidence

- `argument-lowercase`: `workspace/p5-harbor/new/validations/click-argument-lowercase/20261128T144918Z-914c73`
- `count-cap`: `workspace/p5-harbor/new/validations/click-count-cap/20261128T145958Z-af694b`
- `max-value`: `workspace/p5-harbor/new/validations/click-max-value/20261128T151138Z-a95e19`
- `strip-length`: `workspace/p5-harbor/new/validations/click-strip-length/20261128T152905Z-fb265a`
- `value-pattern`: `workspace/p5-harbor/new/validations/click-value-pattern/20261128T154631Z-8d9aca`
- `variadic-min`: `workspace/p5-harbor/new/validations/click-variadic-min/20261128T155907Z-c26bb3`
