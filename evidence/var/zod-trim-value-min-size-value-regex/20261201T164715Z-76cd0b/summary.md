# Validation of `zod-trim-value-min-size-value-regex`: **ACCEPTED**

Validation id `20261201T164715Z-76cd0b`, build `20261201T163611Z-57eaec`, contract `c336eb4d958eea95`, total 2081.2 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 105/105 pass, guards 3/3 pass | 5486 / 0 | 4m 29s | 214.7 s | ok |
| nop | nop / none | 0 | behaviour 0/105 pass, guards 3/3 pass | 5486 / 0 | 4m 8s | 205.6 s | ok |
| wrong-m2-shift-boundary-token-length-min-min | oracle / m2-shift-boundary-token-length-min-min | 0 | behaviour 87/105 pass, guards 3/3 pass | 5486 / 0 | 4m 22s | 212.9 s | ok |
| wrong-m3-drop-validate-token-length-min | oracle / m3-drop-validate-token-length-min | 0 | behaviour 74/105 pass, guards 3/3 pass | 5486 / 0 | 4m 32s | 232.7 s | ok |
| wrong-m5-drop-transform-token-strip | oracle / m5-drop-transform-token-strip | 0 | behaviour 82/105 pass, guards 3/3 pass | 5486 / 0 | 4m 44s | 229.1 s | ok |
| wrong-m6-alter-transform-token-strip | oracle / m6-alter-transform-token-strip | 0 | behaviour 77/105 pass, guards 3/3 pass | 5486 / 0 | 4m 29s | 216.1 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 105/105 pass, guards 3/3 pass | 5486 / 0 | 4m 20s | 213.8 s | ok |

Feature tests: 105 behaviour (must fail without the change), 3 guard (must pass with and without it).
Guards protect: Guard tests parse the same inputs with a schema that does not use the new API and check that zod behaves exactly as before.

## Wrong patches
- `wrong-m2-shift-boundary-token-length-min-min` (authored): Spec mutant (shift-boundary, node token_length_min-min): Off by one at the min bound of token (length min=3 treated as exclusive)
- `wrong-m3-drop-validate-token-length-min` (authored): Spec mutant (drop-validate, node token_length_min): Does not check length on token at all
- `wrong-m5-drop-transform-token-strip` (authored): Spec mutant (drop-transform, node token_strip): Does not apply strip to token
- `wrong-m6-alter-transform-token-strip` (authored): Spec mutant (alter-transform, node token_strip): Applies lower instead of strip to token
