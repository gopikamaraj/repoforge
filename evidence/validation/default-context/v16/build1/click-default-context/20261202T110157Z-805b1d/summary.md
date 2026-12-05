# Validation of `click-default-context`: **ACCEPTED**

Validation id `20261202T110157Z-805b1d`, build `20261202T105932Z-6d13bc`, contract `d824484acc3ae075`, total 552.8 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 40/40 pass, guards 27/27 pass | 2434 / 0 | 1m 38s | 51.6 s | ok |
| nop | nop / none | 0.0 | behaviour 0/40 pass, guards 27/27 pass | 2434 / 0 | 1m 21s | 55.6 s | ok |
| wrong-m4-alter-pass-ctx-user-call | oracle / m4-alter-pass-ctx-user-call | 0.3 | behaviour 12/40 pass, guards 27/27 pass | 2434 / 0 | 1m 21s | 46.8 s | ok |
| wrong-m5-alter-pass-ctx-user-call | oracle / m5-alter-pass-ctx-user-call | 0.0 | behaviour 16/40 pass, guards 11/27 pass | 2434 / 0 | 1m 31s | 52.2 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 40/40 pass, guards 27/27 pass | 2434 / 0 | 1m 35s | 49.8 s | ok |

Feature tests: 40 behaviour (must fail without the change), 27 guard (must pass with and without it).
Guards protect: Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.

## Wrong patches
- `wrong-m4-alter-pass-ctx-user-call` (authored): Spec mutant (alter-pass-ctx, node user_call): The context is passed under the rule 'one-param-functions'
- `wrong-m5-alter-pass-ctx-user-call` (authored): Spec mutant (alter-pass-ctx, node user_call): The context is passed under the rule 'any-param'
