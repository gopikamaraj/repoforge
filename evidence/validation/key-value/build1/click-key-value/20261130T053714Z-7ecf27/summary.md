# Validation of `click-key-value`: **ACCEPTED**

Validation id `20261130T053714Z-7ecf27`, build `20261130T053113Z-f2bc96`, contract `f360802aabeb512f`, total 1117.7 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 64/64 pass, no guards | 2434 / 0 | 2m 34s | 100.1 s | ok |
| nop | nop / none | 0 | behaviour 0/64 pass, no guards | 2434 / 0 | 2m 15s | 87.5 s | ok |
| wrong-m1-flip-precedence-def-src | oracle / m1-flip-precedence-def-src | 0 | behaviour 53/64 pass, no guards | 2434 / 0 | 1m 46s | 56.3 s | ok |
| wrong-m2-alter-error-field-pair-msg-value | oracle / m2-alter-error-field-pair-msg-value | 0 | behaviour 60/64 pass, no guards | 2434 / 0 | 1m 52s | 73.4 s | ok |
| wrong-m4-alter-grammar-def-split-drop-empty | oracle / m4-alter-grammar-def-split-drop-empty | 0 | behaviour 62/64 pass, no guards | 2434 / 0 | 1m 54s | 68.4 s | ok |
| wrong-m5-alter-grammar-def-pair-strip | oracle / m5-alter-grammar-def-pair-strip | 0 | behaviour 63/64 pass, no guards | 2434 / 0 | 1m 52s | 67.1 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 64/64 pass, no guards | 2434 / 0 | 2m 26s | 84.7 s | ok |

Feature tests: 64 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-m1-flip-precedence-def-src` (authored): Spec mutant (flip-precedence, node def_src): Prefers env over cli for define
- `wrong-m2-alter-error-field-pair-msg-value` (authored): Spec mutant (alter-error-field, node pair_msg-value): Error message uses raw.str instead of raw.repr for {value}
- `wrong-m4-alter-grammar-def-split-drop-empty` (authored): Spec mutant (alter-grammar, node def_split-drop_empty): Grammar of define with drop_empty=False
- `wrong-m5-alter-grammar-def-pair-strip` (authored): Spec mutant (alter-grammar, node def_pair-strip): Grammar of define with strip=False
