# Validation of `click-trim-value-min-size-value-regex`: **ACCEPTED**

Validation id `20261202T120231Z-478594`, build `20261202T115950Z-6aa7ef`, contract `b20b6780f800a98f`, total 707.0 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 57/57 pass, guards 4/4 pass | 2434 / 0 | 1m 20s | 45.5 s | ok |
| nop | nop / none | 0.0 | behaviour 0/57 pass, guards 4/4 pass | 2434 / 0 | 1m 21s | 51.5 s | ok |
| wrong-m2-shift-boundary-token-length-min-min | oracle / m2-shift-boundary-token-length-min-min | 0.964912 | behaviour 55/57 pass, guards 4/4 pass | 2434 / 0 | 1m 22s | 44.7 s | ok |
| wrong-m3-drop-validate-token-length-min | oracle / m3-drop-validate-token-length-min | 0.947368 | behaviour 54/57 pass, guards 4/4 pass | 2434 / 0 | 1m 17s | 44.0 s | ok |
| wrong-m5-drop-transform-token-strip | oracle / m5-drop-transform-token-strip | 0.947368 | behaviour 54/57 pass, guards 4/4 pass | 2434 / 0 | 1m 23s | 45.0 s | ok |
| wrong-m6-alter-transform-token-strip | oracle / m6-alter-transform-token-strip | 0.947368 | behaviour 54/57 pass, guards 4/4 pass | 2434 / 0 | 1m 29s | 47.2 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 57/57 pass, guards 4/4 pass | 2434 / 0 | 1m 20s | 46.1 s | ok |

Feature tests: 57 behaviour (must fail without the change), 4 guard (must pass with and without it).
Guards protect: Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.

## Wrong patches
- `wrong-m2-shift-boundary-token-length-min-min` (authored): Spec mutant (shift-boundary, node token_length_min-min): Off by one at the min bound of token (length min=3 treated as exclusive)
- `wrong-m3-drop-validate-token-length-min` (authored): Spec mutant (drop-validate, node token_length_min): Does not check length on token at all
- `wrong-m5-drop-transform-token-strip` (authored): Spec mutant (drop-transform, node token_strip): Does not apply strip to token
- `wrong-m6-alter-transform-token-strip` (authored): Spec mutant (alter-transform, node token_strip): Applies lower instead of strip to token
