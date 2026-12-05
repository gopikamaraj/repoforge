# Validation of `click-option-example`: **ACCEPTED**

Validation id `20261130T094723Z-a2ece0`, build `20261130T091507Z-18512b`, contract `ba9d78ac3392271d`, total 1252.1 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 85/85 pass, guards 2/2 pass | 2434 / 0 | 2m 2s | 74.5 s | ok |
| nop | nop / none | 0 | behaviour 0/85 pass, guards 2/2 pass | 2434 / 0 | 2m 36s | 108.6 s | ok |
| wrong-m1-flip-precedence-timeout-src | oracle / m1-flip-precedence-timeout-src | 0 | behaviour 68/85 pass, guards 2/2 pass | 2434 / 0 | 2m 32s | 84.7 s | ok |
| wrong-m11-drop-help-fragment-help-example | oracle / m11-drop-help-fragment-help-example | 0 | behaviour 73/85 pass, guards 2/2 pass | 2434 / 0 | 2m 40s | 94.7 s | ok |
| wrong-m12-alter-help-template-help-example | oracle / m12-alter-help-template-help-example | 0 | behaviour 73/85 pass, guards 2/2 pass | 2434 / 0 | 2m 36s | 102.1 s | ok |
| wrong-m2-flip-precedence-user-src | oracle / m2-flip-precedence-user-src | 0 | behaviour 68/85 pass, guards 2/2 pass | 2434 / 0 | 1m 55s | 65.4 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 85/85 pass, guards 2/2 pass | 2434 / 0 | 2m 43s | 93.8 s | ok |

Feature tests: 85 behaviour (must fail without the change), 2 guard (must pass with and without it).
Guards protect: Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.

## Wrong patches
- `wrong-m1-flip-precedence-timeout-src` (authored): Spec mutant (flip-precedence, node timeout_src): Prefers config over cli for timeout
- `wrong-m11-drop-help-fragment-help-example` (authored): Spec mutant (drop-help-fragment, node help_example): Help record omits the attr example item
- `wrong-m12-alter-help-template-help-example` (authored): Spec mutant (alter-help-template, node help_example): Help item worded 'e.g. ({value})'
- `wrong-m2-flip-precedence-user-src` (authored): Spec mutant (flip-precedence, node user_src): Prefers config over cli for user
