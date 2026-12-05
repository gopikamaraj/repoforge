# Validation of `click-strip-value`: **ACCEPTED**

Validation id `20261130T123026Z-5fb215`, build `20261130T122617Z-a1668d`, contract `f21fb03d81b0a3e2`, total 781.0 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 51/51 pass, guards 1/1 pass | 2434 / 0 | 2m 24s | 85.0 s | ok |
| nop | nop / none | 0 | behaviour 0/51 pass, guards 1/1 pass | 2434 / 0 | 2m 11s | 82.4 s | ok |
| wrong-m2-drop-transform-token-strip | oracle / m2-drop-transform-token-strip | 0 | behaviour 50/51 pass, guards 1/1 pass | 2434 / 0 | 1m 54s | 60.2 s | ok |
| wrong-m3-alter-transform-token-strip | oracle / m3-alter-transform-token-strip | 0 | behaviour 50/51 pass, guards 1/1 pass | 2434 / 0 | 1m 50s | 63.1 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 51/51 pass, guards 1/1 pass | 2434 / 0 | 1m 46s | 67.0 s | ok |

Feature tests: 51 behaviour (must fail without the change), 1 guard (must pass with and without it).
Guards protect: Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.

## Wrong patches
- `wrong-m2-drop-transform-token-strip` (authored): Spec mutant (drop-transform, node token_strip): Does not apply strip to token
- `wrong-m3-alter-transform-token-strip` (authored): Spec mutant (alter-transform, node token_strip): Applies lower instead of strip to token
