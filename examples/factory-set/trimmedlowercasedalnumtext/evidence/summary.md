# Validation of `click-trimmedlowercasedalnumtext`: **ACCEPTED**

Validation id `20261205T145950Z-4a219d`, build `20261205T145918Z-03fc1d`, contract `fc10a93a1483e2c1`, total 581.5 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 54/54 pass, no guards | 2434 / 0 | 1m 14s | 43.9 s | ok |
| nop | nop / none | 0.0 | behaviour 0/54 pass, no guards | 2434 / 0 | 1m 9s | 42.5 s | ok |
| wrong-m3-drop-validate-text-pattern | oracle / m3-drop-validate-text-pattern | 0.925926 | behaviour 50/54 pass, no guards | 2434 / 0 | 1m 8s | 39.5 s | ok |
| wrong-m4-drop-transform-text-strip | oracle / m4-drop-transform-text-strip | 0.925926 | behaviour 50/54 pass, no guards | 2434 / 0 | 1m 9s | 40.1 s | ok |
| wrong-m5-alter-transform-text-strip | oracle / m5-alter-transform-text-strip | 0.925926 | behaviour 50/54 pass, no guards | 2434 / 0 | 1m 9s | 39.5 s | ok |
| wrong-m8-alter-error-field-text-pattern-msg-value | oracle / m8-alter-error-field-text-pattern-msg-value | 0.925926 | behaviour 50/54 pass, no guards | 2434 / 0 | 1m 10s | 40.8 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 54/54 pass, no guards | 2434 / 0 | 1m 9s | 40.5 s | ok |

Feature tests: 54 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-m3-drop-validate-text-pattern` (authored): Spec mutant (drop-validate, node text_pattern): Does not check regex on text at all
- `wrong-m4-drop-transform-text-strip` (authored): Spec mutant (drop-transform, node text_strip): Does not apply strip to text
- `wrong-m5-alter-transform-text-strip` (authored): Spec mutant (alter-transform, node text_strip): Applies lower instead of strip to text
- `wrong-m8-alter-error-field-text-pattern-msg-value` (authored): Spec mutant (alter-error-field, node text_pattern_msg-value): Error message uses raw.str instead of raw.repr for {value}
