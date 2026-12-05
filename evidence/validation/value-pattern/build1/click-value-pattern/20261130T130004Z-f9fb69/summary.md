# Validation of `click-value-pattern`: **ACCEPTED**

Validation id `20261130T130004Z-f9fb69`, build `20261130T125708Z-4c26ed`, contract `7bb1c7e6a94fe5d4`, total 681.7 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 51/51 pass, guards 1/1 pass | 2434 / 0 | 1m 28s | 54.8 s | ok |
| nop | nop / none | 0 | behaviour 0/51 pass, guards 1/1 pass | 2434 / 0 | 1m 29s | 59.6 s | ok |
| wrong-m2-drop-validate-c-pat | oracle / m2-drop-validate-c-pat | 0 | behaviour 50/51 pass, guards 1/1 pass | 2434 / 0 | 1m 29s | 53.4 s | ok |
| wrong-m3-alter-error-field-no-match-msg-value | oracle / m3-alter-error-field-no-match-msg-value | 0 | behaviour 50/51 pass, guards 1/1 pass | 2434 / 0 | 1m 31s | 53.8 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 51/51 pass, guards 1/1 pass | 2434 / 0 | 2m 22s | 86.4 s | ok |

Feature tests: 51 behaviour (must fail without the change), 1 guard (must pass with and without it).
Guards protect: Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.

## Wrong patches
- `wrong-m2-drop-validate-c-pat` (authored): Spec mutant (drop-validate, node c_pat): Does not check regex on code at all
- `wrong-m3-alter-error-field-no-match-msg-value` (authored): Spec mutant (alter-error-field, node no_match_msg-value): Error message uses raw.str instead of raw.repr for {value}
