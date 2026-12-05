# Validation of `click-lowercasedletterstext`: **ACCEPTED**

Validation id `20261205T155100Z-fd4424`, build `20261205T155031Z-65eb64`, contract `26fc66059c03544f`, total 589.8 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 64/64 pass, no guards | 2434 / 0 | 1m 17s | 48.6 s | ok |
| nop | nop / none | 0.0 | behaviour 0/64 pass, no guards | 2434 / 0 | 1m 9s | 43.3 s | ok |
| wrong-m3-drop-validate-text-pattern | oracle / m3-drop-validate-text-pattern | 0.9375 | behaviour 60/64 pass, no guards | 2434 / 0 | 1m 10s | 40.5 s | ok |
| wrong-m4-drop-transform-text-lower | oracle / m4-drop-transform-text-lower | 0.9375 | behaviour 60/64 pass, no guards | 2434 / 0 | 1m 12s | 41.5 s | ok |
| wrong-m5-alter-transform-text-lower | oracle / m5-alter-transform-text-lower | 0.890625 | behaviour 57/64 pass, no guards | 2434 / 0 | 1m 9s | 40.1 s | ok |
| wrong-m6-alter-error-field-text-pattern-msg-value | oracle / m6-alter-error-field-text-pattern-msg-value | 0.9375 | behaviour 60/64 pass, no guards | 2434 / 0 | 1m 10s | 41.0 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 64/64 pass, no guards | 2434 / 0 | 1m 8s | 39.8 s | ok |

Feature tests: 64 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-m3-drop-validate-text-pattern` (authored): Spec mutant (drop-validate, node text_pattern): Does not check regex on text at all
- `wrong-m4-drop-transform-text-lower` (authored): Spec mutant (drop-transform, node text_lower): Does not apply lower to text
- `wrong-m5-alter-transform-text-lower` (authored): Spec mutant (alter-transform, node text_lower): Applies strip instead of lower to text
- `wrong-m6-alter-error-field-text-pattern-msg-value` (authored): Spec mutant (alter-error-field, node text_pattern_msg-value): Error message uses raw.str instead of raw.repr for {value}
