# Validation of `click-ratio`: **ACCEPTED**

Validation id `20261204T183218Z-3d2273`, build `20261204T183144Z-6cb129`, contract `e989d3ab6ae5123a`, total 583.1 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 63/63 pass, no guards | 2434 / 0 | 1m 10s | 41.3 s | ok |
| nop | nop / none | 0.0 | behaviour 0/63 pass, no guards | 2434 / 0 | 1m 5s | 41.5 s | ok |
| wrong-m1-flip-precedence-spec-src | oracle / m1-flip-precedence-spec-src | 0.936508 | behaviour 59/63 pass, no guards | 2434 / 0 | 1m 9s | 40.5 s | ok |
| wrong-m3-alter-error-field-spec-key-value-msg-value | oracle / m3-alter-error-field-spec-key-value-msg-value | 0.936508 | behaviour 59/63 pass, no guards | 2434 / 0 | 1m 9s | 40.4 s | ok |
| wrong-m4-alter-grammar-spec-key-value-strip | oracle / m4-alter-grammar-spec-key-value-strip | 0.984127 | behaviour 62/63 pass, no guards | 2434 / 0 | 1m 14s | 45.2 s | ok |
| wrong-m5-alter-grammar-spec-key-value-key-pattern | oracle / m5-alter-grammar-spec-key-value-key-pattern | 0.984127 | behaviour 62/63 pass, no guards | 2434 / 0 | 1m 11s | 41.6 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 63/63 pass, no guards | 2434 / 0 | 1m 10s | 41.2 s | ok |

Feature tests: 63 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-m1-flip-precedence-spec-src` (authored): Spec mutant (flip-precedence, node spec_src): Prefers env over cli for spec
- `wrong-m3-alter-error-field-spec-key-value-msg-value` (authored): Spec mutant (alter-error-field, node spec_key_value_msg-value): Error message uses raw.str instead of raw.repr for {value}
- `wrong-m4-alter-grammar-spec-key-value-strip` (authored): Spec mutant (alter-grammar, node spec_key_value-strip): Grammar of spec with strip=False
- `wrong-m5-alter-grammar-spec-key-value-key-pattern` (authored): Spec mutant (alter-grammar, node spec_key_value-key-pattern): Accepts keys starting with a digit for spec
