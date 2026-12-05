# Validation of `click-key-value`: **ACCEPTED**

Validation id `20261130T055558Z-2fd353`, build `20261130T053357Z-a9f544`, contract `f360802aabeb512f`, total 1320.8 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 64/64 pass, no guards | 2434 / 0 | 2m 31s | 71.6 s | ok |
| nop | nop / none | 0 | behaviour 0/64 pass, no guards | 2434 / 0 | 2m 5s | 80.3 s | ok |
| wrong-m1-flip-precedence-def-src | oracle / m1-flip-precedence-def-src | 0 | behaviour 53/64 pass, no guards | 2434 / 0 | 2m 10s | 77.7 s | ok |
| wrong-m2-alter-error-field-pair-msg-value | oracle / m2-alter-error-field-pair-msg-value | 0 | behaviour 60/64 pass, no guards | 2434 / 0 | 2m 37s | 99.4 s | ok |
| wrong-m4-alter-grammar-def-split-drop-empty | oracle / m4-alter-grammar-def-split-drop-empty | 0 | behaviour 62/64 pass, no guards | 2434 / 0 | 2m 49s | 100.1 s | ok |
| wrong-m5-alter-grammar-def-pair-strip | oracle / m5-alter-grammar-def-pair-strip | 0 | behaviour 63/64 pass, no guards | 2434 / 0 | 3m 7s | 128.3 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 64/64 pass, no guards | 2434 / 0 | 2m 54s | 105.6 s | ok |

Feature tests: 64 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-m1-flip-precedence-def-src` (authored): Spec mutant (flip-precedence, node def_src): Prefers env over cli for define
- `wrong-m2-alter-error-field-pair-msg-value` (authored): Spec mutant (alter-error-field, node pair_msg-value): Error message uses raw.str instead of raw.repr for {value}
- `wrong-m4-alter-grammar-def-split-drop-empty` (authored): Spec mutant (alter-grammar, node def_split-drop_empty): Grammar of define with drop_empty=False
- `wrong-m5-alter-grammar-def-pair-strip` (authored): Spec mutant (alter-grammar, node def_pair-strip): Grammar of define with strip=False
