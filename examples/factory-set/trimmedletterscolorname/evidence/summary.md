# Validation of `click-trimmedletterscolorname`: **ACCEPTED**

Validation id `20261205T152542Z-17302f`, build `20261205T152512Z-552b2d`, contract `b2eea92cb1e34a2c`, total 570.2 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 69/69 pass, no guards | 2434 / 0 | 1m 9s | 41.3 s | ok |
| nop | nop / none | 0.0 | behaviour 0/69 pass, no guards | 2434 / 0 | 1m 4s | 39.8 s | ok |
| wrong-m3-drop-validate-color-pattern | oracle / m3-drop-validate-color-pattern | 0.942029 | behaviour 65/69 pass, no guards | 2434 / 0 | 1m 9s | 40.9 s | ok |
| wrong-m5-drop-transform-color-strip | oracle / m5-drop-transform-color-strip | 0.942029 | behaviour 65/69 pass, no guards | 2434 / 0 | 1m 8s | 39.7 s | ok |
| wrong-m6-alter-transform-color-strip | oracle / m6-alter-transform-color-strip | 0.913043 | behaviour 63/69 pass, no guards | 2434 / 0 | 1m 10s | 40.5 s | ok |
| wrong-m7-alter-error-field-color-pattern-msg-value | oracle / m7-alter-error-field-color-pattern-msg-value | 0.942029 | behaviour 65/69 pass, no guards | 2434 / 0 | 1m 9s | 39.3 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 69/69 pass, no guards | 2434 / 0 | 1m 9s | 41.1 s | ok |

Feature tests: 69 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-m3-drop-validate-color-pattern` (authored): Spec mutant (drop-validate, node color_pattern): Does not check regex on color at all
- `wrong-m5-drop-transform-color-strip` (authored): Spec mutant (drop-transform, node color_strip): Does not apply strip to color
- `wrong-m6-alter-transform-color-strip` (authored): Spec mutant (alter-transform, node color_strip): Applies lower instead of strip to color
- `wrong-m7-alter-error-field-color-pattern-msg-value` (authored): Spec mutant (alter-error-field, node color_pattern_msg-value): Error message uses raw.str instead of raw.repr for {value}
