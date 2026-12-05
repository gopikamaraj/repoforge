# Validation of `click-strip-value`: **ACCEPTED**

Validation id `20261205T114024Z-dceabb`, build `20261205T113858Z-f070ea`, contract `1c81e0ac3bfb4783`, total 392.2 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 51/51 pass, guards 1/1 pass | 2434 / 0 | 1m 6s | 38.9 s | ok |
| nop | nop / none | 0.0 | behaviour 0/51 pass, guards 1/1 pass | 2434 / 0 | 1m 3s | 38.7 s | ok |
| wrong-m2-drop-transform-token-strip | oracle / m2-drop-transform-token-strip | 0.980392 | behaviour 50/51 pass, guards 1/1 pass | 2434 / 0 | 1m 7s | 39.2 s | ok |
| wrong-m3-alter-transform-token-strip | oracle / m3-alter-transform-token-strip | 0.980392 | behaviour 50/51 pass, guards 1/1 pass | 2434 / 0 | 1m 7s | 38.5 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 51/51 pass, guards 1/1 pass | 2434 / 0 | 1m 6s | 38.5 s | ok |

Feature tests: 51 behaviour (must fail without the change), 1 guard (must pass with and without it).
Guards protect: Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.

## Wrong patches
- `wrong-m2-drop-transform-token-strip` (authored): Spec mutant (drop-transform, node token_strip): Does not apply strip to token
- `wrong-m3-alter-transform-token-strip` (authored): Spec mutant (alter-transform, node token_strip): Applies lower instead of strip to token
