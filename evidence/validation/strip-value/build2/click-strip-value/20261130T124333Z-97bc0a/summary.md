# Validation of `click-strip-value`: **ACCEPTED**

Validation id `20261130T124333Z-97bc0a`, build `20261130T122836Z-e5af25`, contract `f21fb03d81b0a3e2`, total 692.0 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 51/51 pass, guards 1/1 pass | 2434 / 0 | 1m 55s | 67.7 s | ok |
| nop | nop / none | 0 | behaviour 0/51 pass, guards 1/1 pass | 2434 / 0 | 1m 49s | 68.7 s | ok |
| wrong-m2-drop-transform-token-strip | oracle / m2-drop-transform-token-strip | 0 | behaviour 50/51 pass, guards 1/1 pass | 2434 / 0 | 1m 52s | 59.9 s | ok |
| wrong-m3-alter-transform-token-strip | oracle / m3-alter-transform-token-strip | 0 | behaviour 50/51 pass, guards 1/1 pass | 2434 / 0 | 1m 39s | 55.0 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 51/51 pass, guards 1/1 pass | 2434 / 0 | 1m 57s | 74.0 s | ok |

Feature tests: 51 behaviour (must fail without the change), 1 guard (must pass with and without it).
Guards protect: Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.

## Wrong patches
- `wrong-m2-drop-transform-token-strip` (authored): Spec mutant (drop-transform, node token_strip): Does not apply strip to token
- `wrong-m3-alter-transform-token-strip` (authored): Spec mutant (alter-transform, node token_strip): Applies lower instead of strip to token
