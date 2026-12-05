# Validation of `zod-key-value`: **ACCEPTED**

Validation id `20261201T181956Z-c9c340`, build `20261201T181101Z-b567a5`, contract `19da354986c1d44c`, total 2385.8 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 80/80 pass, no guards | 5486 / 0 | 5m 5s | 228.1 s | ok |
| nop | nop / none | 0 | behaviour 0/80 pass, no guards | 5486 / 0 | 5m 20s | 280.2 s | ok |
| wrong-m2-alter-error-field-pair-msg-value | oracle / m2-alter-error-field-pair-msg-value | 0 | behaviour 60/80 pass, no guards | 5486 / 0 | 4m 48s | 214.0 s | ok |
| wrong-m4-alter-grammar-def-split-drop-empty | oracle / m4-alter-grammar-def-split-drop-empty | 0 | behaviour 74/80 pass, no guards | 5486 / 0 | 5m 17s | 257.8 s | ok |
| wrong-m5-alter-grammar-def-pair-strip | oracle / m5-alter-grammar-def-pair-strip | 0 | behaviour 78/80 pass, no guards | 5486 / 0 | 6m 2s | 295.6 s | ok |
| wrong-m6-alter-grammar-def-pair-key-pattern | oracle / m6-alter-grammar-def-pair-key-pattern | 0 | behaviour 78/80 pass, no guards | 5486 / 0 | 4m 57s | 240.3 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 80/80 pass, no guards | 5486 / 0 | 4m 58s | 239.5 s | ok |

Feature tests: 80 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-m2-alter-error-field-pair-msg-value` (authored): Spec mutant (alter-error-field, node pair_msg-value): Error message uses raw.str instead of raw.repr for {value}
- `wrong-m4-alter-grammar-def-split-drop-empty` (authored): Spec mutant (alter-grammar, node def_split-drop_empty): Grammar of define with drop_empty=False
- `wrong-m5-alter-grammar-def-pair-strip` (authored): Spec mutant (alter-grammar, node def_pair-strip): Grammar of define with strip=False
- `wrong-m6-alter-grammar-def-pair-key-pattern` (authored): Spec mutant (alter-grammar, node def_pair-key-pattern): Accepts keys starting with a digit for define
