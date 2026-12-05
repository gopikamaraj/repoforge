# Validation of `zod-duration`: **ACCEPTED**

Validation id `20261201T214213Z-19c929`, build `20261201T213340Z-09705d`, contract `8753e97401a57e54`, total 2363.2 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 168/168 pass, no guards | 5486 / 0 | 5m 34s | 263.1 s | ok |
| nop | nop / none | 0 | behaviour 0/168 pass, no guards | 5486 / 0 | 4m 45s | 236.3 s | ok |
| wrong-m2-shift-boundary-t-min-min | oracle / m2-shift-boundary-t-min-min | 0 | behaviour 161/168 pass, no guards | 5486 / 0 | 5m 2s | 240.2 s | ok |
| wrong-m4-drop-validate-t-min | oracle / m4-drop-validate-t-min | 0 | behaviour 158/168 pass, no guards | 5486 / 0 | 5m 1s | 239.1 s | ok |
| wrong-m6-alter-error-field-invalid-msg-value | oracle / m6-alter-error-field-invalid-msg-value | 0 | behaviour 82/168 pass, no guards | 5486 / 0 | 5m 17s | 256.6 s | ok |
| wrong-m11-alter-grammar-t-parse-descending | oracle / m11-alter-grammar-t-parse-descending | 0 | behaviour 165/168 pass, no guards | 5486 / 0 | 5m 15s | 252.7 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 168/168 pass, no guards | 5486 / 0 | 5m 4s | 245.5 s | ok |

Feature tests: 168 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-m2-shift-boundary-t-min-min` (authored): Spec mutant (shift-boundary, node t_min-min): Off by one at the min bound of timeout (range min=30 treated as exclusive)
- `wrong-m4-drop-validate-t-min` (authored): Spec mutant (drop-validate, node t_min): Does not check range on timeout at all
- `wrong-m6-alter-error-field-invalid-msg-value` (authored): Spec mutant (alter-error-field, node invalid_msg-value): Error message uses raw.str instead of raw.repr for {value}
- `wrong-m11-alter-grammar-t-parse-descending` (authored): Spec mutant (alter-grammar, node t_parse-descending): Grammar of timeout with descending=False
