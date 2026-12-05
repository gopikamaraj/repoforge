# Validation of `click-trimmedalnumtext`: **ACCEPTED**

Validation id `20261205T125725Z-ed25c9`, build `20261205T125450Z-dafc92`, contract `1ba99e04c3167465`, total 713.8 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 51/51 pass, no guards | 2434 / 0 | 1m 17s | 48.0 s | ok |
| nop | nop / none | 0.0 | behaviour 0/51 pass, no guards | 2434 / 0 | 1m 16s | 46.3 s | ok |
| wrong-m3-drop-validate-text-pattern | oracle / m3-drop-validate-text-pattern | 0.921569 | behaviour 47/51 pass, no guards | 2434 / 0 | 1m 21s | 47.5 s | ok |
| wrong-m4-drop-transform-text-strip | oracle / m4-drop-transform-text-strip | 0.921569 | behaviour 47/51 pass, no guards | 2434 / 0 | 1m 24s | 50.0 s | ok |
| wrong-m5-alter-transform-text-strip | oracle / m5-alter-transform-text-strip | 0.882353 | behaviour 45/51 pass, no guards | 2434 / 0 | 1m 28s | 49.8 s | ok |
| wrong-m6-alter-error-field-text-pattern-msg-value | oracle / m6-alter-error-field-text-pattern-msg-value | 0.921569 | behaviour 47/51 pass, no guards | 2434 / 0 | 1m 28s | 50.9 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 51/51 pass, no guards | 2434 / 0 | 1m 24s | 48.8 s | ok |

Feature tests: 51 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-m3-drop-validate-text-pattern` (authored): Spec mutant (drop-validate, node text_pattern): Does not check regex on text at all
- `wrong-m4-drop-transform-text-strip` (authored): Spec mutant (drop-transform, node text_strip): Does not apply strip to text
- `wrong-m5-alter-transform-text-strip` (authored): Spec mutant (alter-transform, node text_strip): Applies lower instead of strip to text
- `wrong-m6-alter-error-field-text-pattern-msg-value` (authored): Spec mutant (alter-error-field, node text_pattern_msg-value): Error message uses raw.str instead of raw.repr for {value}
