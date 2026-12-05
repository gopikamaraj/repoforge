# Validation of `click-option-example`: **ACCEPTED**

Validation id `20261130T091903Z-d23e82`, build `20261130T091039Z-57adaf`, contract `ba9d78ac3392271d`, total 1683.9 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 85/85 pass, guards 2/2 pass | 2434 / 0 | 4m 17s | 158.2 s | ok |
| nop | nop / none | 0 | behaviour 0/85 pass, guards 2/2 pass | 2434 / 0 | 4m 37s | 203.8 s | ok |
| wrong-m1-flip-precedence-timeout-src | oracle / m1-flip-precedence-timeout-src | 0 | behaviour 68/85 pass, guards 2/2 pass | 2434 / 0 | 3m 43s | 128.4 s | ok |
| wrong-m11-drop-help-fragment-help-example | oracle / m11-drop-help-fragment-help-example | 0 | behaviour 73/85 pass, guards 2/2 pass | 2434 / 0 | 2m 45s | 99.1 s | ok |
| wrong-m12-alter-help-template-help-example | oracle / m12-alter-help-template-help-example | 0 | behaviour 73/85 pass, guards 2/2 pass | 2434 / 0 | 2m 18s | 78.1 s | ok |
| wrong-m2-flip-precedence-user-src | oracle / m2-flip-precedence-user-src | 0 | behaviour 68/85 pass, guards 2/2 pass | 2434 / 0 | 2m 1s | 72.3 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 85/85 pass, guards 2/2 pass | 2434 / 0 | 2m 12s | 78.5 s | ok |

Feature tests: 85 behaviour (must fail without the change), 2 guard (must pass with and without it).
Guards protect: Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.

## Wrong patches
- `wrong-m1-flip-precedence-timeout-src` (authored): Spec mutant (flip-precedence, node timeout_src): Prefers config over cli for timeout
- `wrong-m11-drop-help-fragment-help-example` (authored): Spec mutant (drop-help-fragment, node help_example): Help record omits the attr example item
- `wrong-m12-alter-help-template-help-example` (authored): Spec mutant (alter-help-template, node help_example): Help item worded 'e.g. ({value})'
- `wrong-m2-flip-precedence-user-src` (authored): Spec mutant (flip-precedence, node user_src): Prefers config over cli for user
