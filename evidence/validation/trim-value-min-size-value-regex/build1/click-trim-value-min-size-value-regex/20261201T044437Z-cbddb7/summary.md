# Validation of `click-trim-value-min-size-value-regex`: **ACCEPTED**

Validation id `20261201T044437Z-cbddb7`, build `20261201T044216Z-a5864e`, contract `b20b6780f800a98f`, total 737.4 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 57/57 pass, guards 4/4 pass | 2434 / 0 | 1m 36s | 63.6 s | ok |
| nop | nop / none | 0 | behaviour 0/57 pass, guards 4/4 pass | 2434 / 0 | 1m 19s | 53.5 s | ok |
| wrong-m2-shift-boundary-token-length-min-min | oracle / m2-shift-boundary-token-length-min-min | 0 | behaviour 55/57 pass, guards 4/4 pass | 2434 / 0 | 1m 23s | 47.9 s | ok |
| wrong-m3-drop-validate-token-length-min | oracle / m3-drop-validate-token-length-min | 0 | behaviour 54/57 pass, guards 4/4 pass | 2434 / 0 | 1m 18s | 47.6 s | ok |
| wrong-m5-drop-transform-token-strip | oracle / m5-drop-transform-token-strip | 0 | behaviour 54/57 pass, guards 4/4 pass | 2434 / 0 | 1m 13s | 41.4 s | ok |
| wrong-m6-alter-transform-token-strip | oracle / m6-alter-transform-token-strip | 0 | behaviour 54/57 pass, guards 4/4 pass | 2434 / 0 | 1m 13s | 44.0 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 57/57 pass, guards 4/4 pass | 2434 / 0 | 1m 14s | 40.7 s | ok |

Feature tests: 57 behaviour (must fail without the change), 4 guard (must pass with and without it).
Guards protect: Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.

## Wrong patches
- `wrong-m2-shift-boundary-token-length-min-min` (authored): Spec mutant (shift-boundary, node token_length_min-min): Off by one at the min bound of token (length min=3 treated as exclusive)
- `wrong-m3-drop-validate-token-length-min` (authored): Spec mutant (drop-validate, node token_length_min): Does not check length on token at all
- `wrong-m5-drop-transform-token-strip` (authored): Spec mutant (drop-transform, node token_strip): Does not apply strip to token
- `wrong-m6-alter-transform-token-strip` (authored): Spec mutant (alter-transform, node token_strip): Applies lower instead of strip to token
