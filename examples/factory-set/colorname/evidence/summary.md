# Validation of `click-colorname`: **ACCEPTED**

Validation id `20261205T140907Z-6113b7`, build `20261205T140835Z-5ca331`, contract `ac468edd396aaa90`, total 410.3 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 62/62 pass, no guards | 2434 / 0 | 1m 10s | 40.7 s | ok |
| nop | nop / none | 0.0 | behaviour 0/62 pass, no guards | 2434 / 0 | 1m 7s | 41.6 s | ok |
| wrong-m3-drop-validate-color-one-of | oracle / m3-drop-validate-color-one-of | 0.935484 | behaviour 58/62 pass, no guards | 2434 / 0 | 1m 11s | 40.0 s | ok |
| wrong-m4-alter-error-field-color-one-of-msg-value | oracle / m4-alter-error-field-color-one-of-msg-value | 0.935484 | behaviour 58/62 pass, no guards | 2434 / 0 | 1m 8s | 40.2 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 62/62 pass, no guards | 2434 / 0 | 1m 8s | 39.0 s | ok |

Feature tests: 62 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-m3-drop-validate-color-one-of` (authored): Spec mutant (drop-validate, node color_one_of): Does not check one_of on color at all
- `wrong-m4-alter-error-field-color-one-of-msg-value` (authored): Spec mutant (alter-error-field, node color_one_of_msg-value): Error message uses raw.str instead of raw.repr for {value}
