# Validation of `click-hostname`: **ACCEPTED**

Validation id `20261204T165546Z-e7ff14`, build `20261204T165459Z-5b8769`, contract `135242bb0d126602`, total 653.8 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 60/60 pass, no guards | 2434 / 0 | 1m 26s | 50.4 s | ok |
| nop | nop / none | 0.0 | behaviour 0/60 pass, no guards | 2434 / 0 | 1m 26s | 53.5 s | ok |
| wrong-m1-flip-precedence-spec-src | oracle / m1-flip-precedence-spec-src | 0.9 | behaviour 54/60 pass, no guards | 2434 / 0 | 1m 41s | 60.6 s | ok |
| wrong-m4-alter-grammar-spec-split-env-strip-items | oracle / m4-alter-grammar-spec-split-env-strip-items | 0.983333 | behaviour 59/60 pass, no guards | 2434 / 0 | 1m 34s | 51.4 s | ok |
| wrong-m5-alter-grammar-spec-split-env-drop-empty | oracle / m5-alter-grammar-spec-split-env-drop-empty | 0.966667 | behaviour 58/60 pass, no guards | 2434 / 0 | 1m 27s | 50.1 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 60/60 pass, no guards | 2434 / 0 | 1m 23s | 45.2 s | ok |

Feature tests: 60 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-m1-flip-precedence-spec-src` (authored): Spec mutant (flip-precedence, node spec_src): Prefers env over cli for spec
- `wrong-m4-alter-grammar-spec-split-env-strip-items` (authored): Spec mutant (alter-grammar, node spec_split_env-strip_items): Grammar of spec with strip_items=False
- `wrong-m5-alter-grammar-spec-split-env-drop-empty` (authored): Spec mutant (alter-grammar, node spec_split_env-drop_empty): Grammar of spec with drop_empty=False
