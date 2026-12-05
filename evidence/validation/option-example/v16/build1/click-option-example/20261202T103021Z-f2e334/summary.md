# Validation of `click-option-example`: **ACCEPTED**

Validation id `20261202T103021Z-f2e334`, build `20261202T102704Z-0eda4c`, contract `ba9d78ac3392271d`, total 743.2 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 85/85 pass, guards 2/2 pass | 2434 / 0 | 1m 40s | 57.6 s | ok |
| nop | nop / none | 0.0 | behaviour 0/85 pass, guards 2/2 pass | 2434 / 0 | 1m 25s | 50.0 s | ok |
| wrong-m1-flip-precedence-timeout-src | oracle / m1-flip-precedence-timeout-src | 0.8 | behaviour 68/85 pass, guards 2/2 pass | 2434 / 0 | 1m 21s | 48.5 s | ok |
| wrong-m11-drop-help-fragment-help-example | oracle / m11-drop-help-fragment-help-example | 0.858824 | behaviour 73/85 pass, guards 2/2 pass | 2434 / 0 | 1m 21s | 44.6 s | ok |
| wrong-m12-alter-help-template-help-example | oracle / m12-alter-help-template-help-example | 0.858824 | behaviour 73/85 pass, guards 2/2 pass | 2434 / 0 | 1m 26s | 51.1 s | ok |
| wrong-m2-flip-precedence-user-src | oracle / m2-flip-precedence-user-src | 0.8 | behaviour 68/85 pass, guards 2/2 pass | 2434 / 0 | 1m 27s | 49.7 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 85/85 pass, guards 2/2 pass | 2434 / 0 | 1m 18s | 44.4 s | ok |

Feature tests: 85 behaviour (must fail without the change), 2 guard (must pass with and without it).
Guards protect: Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.

## Wrong patches
- `wrong-m1-flip-precedence-timeout-src` (authored): Spec mutant (flip-precedence, node timeout_src): Prefers config over cli for timeout
- `wrong-m11-drop-help-fragment-help-example` (authored): Spec mutant (drop-help-fragment, node help_example): Help record omits the attr example item
- `wrong-m12-alter-help-template-help-example` (authored): Spec mutant (alter-help-template, node help_example): Help item worded 'e.g. ({value})'
- `wrong-m2-flip-precedence-user-src` (authored): Spec mutant (flip-precedence, node user_src): Prefers config over cli for user
