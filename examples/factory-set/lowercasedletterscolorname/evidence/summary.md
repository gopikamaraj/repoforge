# Validation of `click-lowercasedletterscolorname`: **ACCEPTED**

Validation id `20261205T151202Z-331ad8`, build `20261205T151132Z-f8e7ca`, contract `e6b302b505eace56`, total 586.1 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 69/69 pass, no guards | 2434 / 0 | 1m 7s | 38.9 s | ok |
| nop | nop / none | 0.0 | behaviour 0/69 pass, no guards | 2434 / 0 | 1m 5s | 40.5 s | ok |
| wrong-m3-drop-validate-color-pattern | oracle / m3-drop-validate-color-pattern | 0.942029 | behaviour 65/69 pass, no guards | 2434 / 0 | 1m 11s | 42.4 s | ok |
| wrong-m5-drop-transform-color-lower | oracle / m5-drop-transform-color-lower | 0.942029 | behaviour 65/69 pass, no guards | 2434 / 0 | 1m 12s | 41.3 s | ok |
| wrong-m6-alter-transform-color-lower | oracle / m6-alter-transform-color-lower | 0.913043 | behaviour 63/69 pass, no guards | 2434 / 0 | 1m 18s | 44.9 s | ok |
| wrong-m7-alter-error-field-color-pattern-msg-value | oracle / m7-alter-error-field-color-pattern-msg-value | 0.942029 | behaviour 65/69 pass, no guards | 2434 / 0 | 1m 11s | 42.0 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 69/69 pass, no guards | 2434 / 0 | 1m 9s | 40.4 s | ok |

Feature tests: 69 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-m3-drop-validate-color-pattern` (authored): Spec mutant (drop-validate, node color_pattern): Does not check regex on color at all
- `wrong-m5-drop-transform-color-lower` (authored): Spec mutant (drop-transform, node color_lower): Does not apply lower to color
- `wrong-m6-alter-transform-color-lower` (authored): Spec mutant (alter-transform, node color_lower): Applies strip instead of lower to color
- `wrong-m7-alter-error-field-color-pattern-msg-value` (authored): Spec mutant (alter-error-field, node color_pattern_msg-value): Error message uses raw.str instead of raw.repr for {value}
