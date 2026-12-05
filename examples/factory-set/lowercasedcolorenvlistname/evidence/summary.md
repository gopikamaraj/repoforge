# Validation of `click-lowercasedcolorenvlistname`: **ACCEPTED**

Validation id `20261205T153747Z-ac2e9a`, build `20261205T153716Z-b936d7`, contract `f9d42bf9a2180993`, total 569.4 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 75/75 pass, no guards | 2434 / 0 | 1m 8s | 39.5 s | ok |
| nop | nop / none | 0.0 | behaviour 0/75 pass, no guards | 2434 / 0 | 1m 6s | 42.1 s | ok |
| wrong-m3-drop-validate-color-one-of | oracle / m3-drop-validate-color-one-of | 0.946667 | behaviour 71/75 pass, no guards | 2434 / 0 | 1m 8s | 39.8 s | ok |
| wrong-m4-drop-transform-color-lower | oracle / m4-drop-transform-color-lower | 0.92 | behaviour 69/75 pass, no guards | 2434 / 0 | 1m 8s | 40.0 s | ok |
| wrong-m5-alter-transform-color-lower | oracle / m5-alter-transform-color-lower | 0.893333 | behaviour 67/75 pass, no guards | 2434 / 0 | 1m 9s | 39.7 s | ok |
| wrong-m7-alter-error-field-color-one-of-msg-value | oracle / m7-alter-error-field-color-one-of-msg-value | 0.946667 | behaviour 71/75 pass, no guards | 2434 / 0 | 1m 9s | 39.3 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 75/75 pass, no guards | 2434 / 0 | 1m 9s | 40.8 s | ok |

Feature tests: 75 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-m3-drop-validate-color-one-of` (authored): Spec mutant (drop-validate, node color_one_of): Does not check one_of on color at all
- `wrong-m4-drop-transform-color-lower` (authored): Spec mutant (drop-transform, node color_lower): Does not apply lower to color
- `wrong-m5-alter-transform-color-lower` (authored): Spec mutant (alter-transform, node color_lower): Applies strip instead of lower to color
- `wrong-m7-alter-error-field-color-one-of-msg-value` (authored): Spec mutant (alter-error-field, node color_one_of_msg-value): Error message uses raw.str instead of raw.repr for {value}
