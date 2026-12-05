# Validation of `click-lowercasedcolorname`: **ACCEPTED**

Validation id `20261205T135454Z-bda7ee`, build `20261205T135423Z-1e16ee`, contract `e869113205d2a68a`, total 593.4 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 53/53 pass, no guards | 2434 / 0 | 1m 9s | 40.3 s | ok |
| nop | nop / none | 0.0 | behaviour 0/53 pass, no guards | 2434 / 0 | 1m 8s | 42.5 s | ok |
| wrong-m3-drop-validate-color-one-of | oracle / m3-drop-validate-color-one-of | 0.924528 | behaviour 49/53 pass, no guards | 2434 / 0 | 1m 11s | 41.6 s | ok |
| wrong-m4-drop-transform-color-lower | oracle / m4-drop-transform-color-lower | 0.924528 | behaviour 49/53 pass, no guards | 2434 / 0 | 1m 12s | 42.0 s | ok |
| wrong-m5-alter-transform-color-lower | oracle / m5-alter-transform-color-lower | 0.886792 | behaviour 47/53 pass, no guards | 2434 / 0 | 1m 13s | 41.7 s | ok |
| wrong-m6-alter-error-field-color-one-of-msg-value | oracle / m6-alter-error-field-color-one-of-msg-value | 0.924528 | behaviour 49/53 pass, no guards | 2434 / 0 | 1m 12s | 42.5 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 53/53 pass, no guards | 2434 / 0 | 1m 11s | 41.9 s | ok |

Feature tests: 53 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-m3-drop-validate-color-one-of` (authored): Spec mutant (drop-validate, node color_one_of): Does not check one_of on color at all
- `wrong-m4-drop-transform-color-lower` (authored): Spec mutant (drop-transform, node color_lower): Does not apply lower to color
- `wrong-m5-alter-transform-color-lower` (authored): Spec mutant (alter-transform, node color_lower): Applies strip instead of lower to color
- `wrong-m6-alter-error-field-color-one-of-msg-value` (authored): Spec mutant (alter-error-field, node color_one_of_msg-value): Error message uses raw.str instead of raw.repr for {value}
