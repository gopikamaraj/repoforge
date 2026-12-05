# Validation of `click-trimmedlowercasedcolorname`: **ACCEPTED**

Validation id `20261205T101341Z-ec5860`, build `20261205T101309Z-cb4d2b`, contract `3459b63847774b5a`, total 585.8 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 56/56 pass, no guards | 2434 / 0 | 1m 11s | 42.3 s | ok |
| nop | nop / none | 0.0 | behaviour 0/56 pass, no guards | 2434 / 0 | 1m 3s | 39.5 s | ok |
| wrong-m3-drop-validate-color-one-of | oracle / m3-drop-validate-color-one-of | 0.928571 | behaviour 52/56 pass, no guards | 2434 / 0 | 1m 11s | 43.0 s | ok |
| wrong-m4-drop-transform-color-strip | oracle / m4-drop-transform-color-strip | 0.928571 | behaviour 52/56 pass, no guards | 2434 / 0 | 1m 6s | 38.2 s | ok |
| wrong-m5-alter-transform-color-strip | oracle / m5-alter-transform-color-strip | 0.928571 | behaviour 52/56 pass, no guards | 2434 / 0 | 1m 7s | 39.3 s | ok |
| wrong-m8-alter-error-field-color-one-of-msg-value | oracle / m8-alter-error-field-color-one-of-msg-value | 0.928571 | behaviour 52/56 pass, no guards | 2434 / 0 | 1m 7s | 38.7 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 56/56 pass, no guards | 2434 / 0 | 1m 14s | 46.2 s | ok |

Feature tests: 56 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-m3-drop-validate-color-one-of` (authored): Spec mutant (drop-validate, node color_one_of): Does not check one_of on color at all
- `wrong-m4-drop-transform-color-strip` (authored): Spec mutant (drop-transform, node color_strip): Does not apply strip to color
- `wrong-m5-alter-transform-color-strip` (authored): Spec mutant (alter-transform, node color_strip): Applies lower instead of strip to color
- `wrong-m8-alter-error-field-color-one-of-msg-value` (authored): Spec mutant (alter-error-field, node color_one_of_msg-value): Error message uses raw.str instead of raw.repr for {value}
