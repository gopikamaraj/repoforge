# Validation of `click-default-context`: **ACCEPTED**

Validation id `20261130T111222Z-1cf921`, build `20261130T104423Z-b7d3d3`, contract `d824484acc3ae075`, total 1077.0 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 40/40 pass, guards 27/27 pass | 2434 / 0 | 3m 34s | 162.1 s | ok |
| nop | nop / none | 0 | behaviour 0/40 pass, guards 27/27 pass | 2434 / 0 | 3m 59s | 167.7 s | ok |
| wrong-m4-alter-pass-ctx-user-call | oracle / m4-alter-pass-ctx-user-call | 0 | behaviour 12/40 pass, guards 27/27 pass | 2434 / 0 | 2m 37s | 75.8 s | ok |
| wrong-m5-alter-pass-ctx-user-call | oracle / m5-alter-pass-ctx-user-call | 0 | behaviour 16/40 pass, guards 11/27 pass | 2434 / 0 | 2m 13s | 77.9 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 40/40 pass, guards 27/27 pass | 2434 / 0 | 2m 9s | 82.0 s | ok |

Feature tests: 40 behaviour (must fail without the change), 27 guard (must pass with and without it).
Guards protect: Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.

## Wrong patches
- `wrong-m4-alter-pass-ctx-user-call` (authored): Spec mutant (alter-pass-ctx, node user_call): The context is passed under the rule 'one-param-functions'
- `wrong-m5-alter-pass-ctx-user-call` (authored): Spec mutant (alter-pass-ctx, node user_call): The context is passed under the rule 'any-param'
