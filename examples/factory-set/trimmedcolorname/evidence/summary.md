# Validation of `click-trimmedcolorname`: **ACCEPTED**

Validation id `20261205T131303Z-bf1c3f`, build `20261205T131228Z-40bb8f`, contract `c1ac4e4052214370`, total 735.5 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 66/66 pass, no guards | 2434 / 0 | 1m 20s | 48.7 s | ok |
| nop | nop / none | 0.0 | behaviour 0/66 pass, no guards | 2434 / 0 | 1m 16s | 47.4 s | ok |
| wrong-m3-drop-validate-color-one-of | oracle / m3-drop-validate-color-one-of | 0.939394 | behaviour 62/66 pass, no guards | 2434 / 0 | 1m 27s | 53.3 s | ok |
| wrong-m4-drop-transform-color-strip | oracle / m4-drop-transform-color-strip | 0.939394 | behaviour 62/66 pass, no guards | 2434 / 0 | 1m 31s | 55.0 s | ok |
| wrong-m5-alter-transform-color-strip | oracle / m5-alter-transform-color-strip | 0.909091 | behaviour 60/66 pass, no guards | 2434 / 0 | 1m 32s | 56.6 s | ok |
| wrong-m6-alter-error-field-color-one-of-msg-value | oracle / m6-alter-error-field-color-one-of-msg-value | 0.939394 | behaviour 62/66 pass, no guards | 2434 / 0 | 1m 43s | 65.4 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 66/66 pass, no guards | 2434 / 0 | 1m 25s | 46.0 s | ok |

Feature tests: 66 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-m3-drop-validate-color-one-of` (authored): Spec mutant (drop-validate, node color_one_of): Does not check one_of on color at all
- `wrong-m4-drop-transform-color-strip` (authored): Spec mutant (drop-transform, node color_strip): Does not apply strip to color
- `wrong-m5-alter-transform-color-strip` (authored): Spec mutant (alter-transform, node color_strip): Applies lower instead of strip to color
- `wrong-m6-alter-error-field-color-one-of-msg-value` (authored): Spec mutant (alter-error-field, node color_one_of_msg-value): Error message uses raw.str instead of raw.repr for {value}
