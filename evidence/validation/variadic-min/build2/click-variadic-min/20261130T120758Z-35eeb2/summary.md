# Validation of `click-variadic-min`: **ACCEPTED**

Validation id `20261130T120758Z-35eeb2`, build `20261130T113420Z-8ac78e`, contract `8b124bfb938c3e66`, total 1257.2 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 53/53 pass, guards 3/3 pass | 2434 / 0 | 3m 0s | 104.1 s | ok |
| nop | nop / none | 0 | behaviour 0/53 pass, guards 3/3 pass | 2434 / 0 | 2m 44s | 114.8 s | ok |
| wrong-m2-shift-boundary-files-min-min | oracle / m2-shift-boundary-files-min-min | 0 | behaviour 36/53 pass, guards 3/3 pass | 2434 / 0 | 2m 18s | 75.8 s | ok |
| wrong-m3-drop-validate-files-min | oracle / m3-drop-validate-files-min | 0 | behaviour 34/53 pass, guards 3/3 pass | 2434 / 0 | 2m 18s | 84.6 s | ok |
| wrong-m4-alter-error-field-too-few-msg-limit | oracle / m4-alter-error-field-too-few-msg-limit | 0 | behaviour 34/53 pass, guards 3/3 pass | 2434 / 0 | 1m 58s | 71.1 s | ok |
| wrong-m5-alter-error-field-too-few-msg-count | oracle / m5-alter-error-field-too-few-msg-count | 0 | behaviour 34/53 pass, guards 3/3 pass | 2434 / 0 | 2m 6s | 73.5 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 53/53 pass, guards 3/3 pass | 2434 / 0 | 2m 10s | 81.3 s | ok |

Feature tests: 53 behaviour (must fail without the change), 3 guard (must pass with and without it).
Guards protect: Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.

## Wrong patches
- `wrong-m2-shift-boundary-files-min-min` (authored): Spec mutant (shift-boundary, node files_min-min): Off by one at the min bound of files (length min=2 treated as exclusive)
- `wrong-m3-drop-validate-files-min` (authored): Spec mutant (drop-validate, node files_min): Does not check length on files at all
- `wrong-m4-alter-error-field-too-few-msg-limit` (authored): Spec mutant (alter-error-field, node too_few_msg-limit): Error message uses count instead of limit for {limit}
- `wrong-m5-alter-error-field-too-few-msg-count` (authored): Spec mutant (alter-error-field, node too_few_msg-count): Error message uses limit instead of count for {count}
