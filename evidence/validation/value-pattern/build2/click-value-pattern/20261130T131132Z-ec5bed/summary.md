# Validation of `click-value-pattern`: **ACCEPTED**

Validation id `20261130T131132Z-ec5bed`, build `20261130T125835Z-8402a1`, contract `7bb1c7e6a94fe5d4`, total 699.6 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 51/51 pass, guards 1/1 pass | 2434 / 0 | 1m 40s | 60.3 s | ok |
| nop | nop / none | 0 | behaviour 0/51 pass, guards 1/1 pass | 2434 / 0 | 1m 42s | 63.0 s | ok |
| wrong-m2-drop-validate-c-pat | oracle / m2-drop-validate-c-pat | 0 | behaviour 50/51 pass, guards 1/1 pass | 2434 / 0 | 1m 51s | 61.4 s | ok |
| wrong-m3-alter-error-field-no-match-msg-value | oracle / m3-alter-error-field-no-match-msg-value | 0 | behaviour 50/51 pass, guards 1/1 pass | 2434 / 0 | 1m 42s | 53.7 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 51/51 pass, guards 1/1 pass | 2434 / 0 | 1m 36s | 55.3 s | ok |

Feature tests: 51 behaviour (must fail without the change), 1 guard (must pass with and without it).
Guards protect: Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.

## Wrong patches
- `wrong-m2-drop-validate-c-pat` (authored): Spec mutant (drop-validate, node c_pat): Does not check regex on code at all
- `wrong-m3-alter-error-field-no-match-msg-value` (authored): Spec mutant (alter-error-field, node no_match_msg-value): Error message uses raw.str instead of raw.repr for {value}
