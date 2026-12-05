# Validation of `click-trim-value-min-size-value-regex`: **ACCEPTED**

Validation id `20261205T110206Z-392ae7`, build `20261205T110032Z-ce08c5`, contract `466a66dfa597a7df`, total 559.4 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 57/57 pass, guards 4/4 pass | 2434 / 0 | 1m 8s | 41.5 s | ok |
| nop | nop / none | 0.0 | behaviour 0/57 pass, guards 4/4 pass | 2434 / 0 | 1m 4s | 40.3 s | ok |
| wrong-m2-shift-boundary-token-length-min-min | oracle / m2-shift-boundary-token-length-min-min | 0.964912 | behaviour 55/57 pass, guards 4/4 pass | 2434 / 0 | 1m 8s | 39.2 s | ok |
| wrong-m3-drop-validate-token-length-min | oracle / m3-drop-validate-token-length-min | 0.947368 | behaviour 54/57 pass, guards 4/4 pass | 2434 / 0 | 1m 7s | 38.9 s | ok |
| wrong-m5-drop-transform-token-strip | oracle / m5-drop-transform-token-strip | 0.947368 | behaviour 54/57 pass, guards 4/4 pass | 2434 / 0 | 1m 7s | 38.9 s | ok |
| wrong-m6-alter-transform-token-strip | oracle / m6-alter-transform-token-strip | 0.947368 | behaviour 54/57 pass, guards 4/4 pass | 2434 / 0 | 1m 8s | 39.4 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 57/57 pass, guards 4/4 pass | 2434 / 0 | 1m 8s | 39.9 s | ok |

Feature tests: 57 behaviour (must fail without the change), 4 guard (must pass with and without it).
Guards protect: Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.

## Wrong patches
- `wrong-m2-shift-boundary-token-length-min-min` (authored): Spec mutant (shift-boundary, node token_length_min-min): Off by one at the min bound of token (length min=3 treated as exclusive)
- `wrong-m3-drop-validate-token-length-min` (authored): Spec mutant (drop-validate, node token_length_min): Does not check length on token at all
- `wrong-m5-drop-transform-token-strip` (authored): Spec mutant (drop-transform, node token_strip): Does not apply strip to token
- `wrong-m6-alter-transform-token-strip` (authored): Spec mutant (alter-transform, node token_strip): Applies lower instead of strip to token
