# Validation of `click-lowercasedlettersenvlisttext`: **ACCEPTED**

Validation id `20261205T132855Z-cf6e05`, build `20261205T132824Z-0998d3`, contract `c963b377108506fb`, total 587.9 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 73/73 pass, no guards | 2434 / 0 | 1m 9s | 41.0 s | ok |
| nop | nop / none | 0.0 | behaviour 0/73 pass, no guards | 2434 / 0 | 1m 6s | 41.7 s | ok |
| wrong-m3-drop-validate-text-pattern | oracle / m3-drop-validate-text-pattern | 0.945205 | behaviour 69/73 pass, no guards | 2434 / 0 | 1m 11s | 40.9 s | ok |
| wrong-m4-drop-transform-text-lower | oracle / m4-drop-transform-text-lower | 0.931507 | behaviour 68/73 pass, no guards | 2434 / 0 | 1m 10s | 40.2 s | ok |
| wrong-m5-alter-transform-text-lower | oracle / m5-alter-transform-text-lower | 0.890411 | behaviour 65/73 pass, no guards | 2434 / 0 | 1m 12s | 42.1 s | ok |
| wrong-m7-alter-error-field-text-pattern-msg-value | oracle / m7-alter-error-field-text-pattern-msg-value | 0.945205 | behaviour 69/73 pass, no guards | 2434 / 0 | 1m 12s | 42.7 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 73/73 pass, no guards | 2434 / 0 | 1m 11s | 41.8 s | ok |

Feature tests: 73 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-m3-drop-validate-text-pattern` (authored): Spec mutant (drop-validate, node text_pattern): Does not check regex on text at all
- `wrong-m4-drop-transform-text-lower` (authored): Spec mutant (drop-transform, node text_lower): Does not apply lower to text
- `wrong-m5-alter-transform-text-lower` (authored): Spec mutant (alter-transform, node text_lower): Applies strip instead of lower to text
- `wrong-m7-alter-error-field-text-pattern-msg-value` (authored): Spec mutant (alter-error-field, node text_pattern_msg-value): Error message uses raw.str instead of raw.repr for {value}
