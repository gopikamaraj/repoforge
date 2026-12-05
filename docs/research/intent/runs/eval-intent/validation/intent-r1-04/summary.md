# Validation of `click-commalist`: **ACCEPTED**

Validation id `20261204T181854Z-15d57d`, build `20261204T181816Z-3d4cab`, contract `37345598f8469609`, total 510.8 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 57/57 pass, no guards | 2434 / 0 | 1m 13s | 43.8 s | ok |
| nop | nop / none | 0.0 | behaviour 0/57 pass, no guards | 2434 / 0 | 1m 5s | 41.2 s | ok |
| wrong-m1-flip-precedence-spec-src | oracle / m1-flip-precedence-spec-src | 0.964912 | behaviour 55/57 pass, no guards | 2434 / 0 | 1m 10s | 41.3 s | ok |
| wrong-m3-drop-transform-spec-strip | oracle / m3-drop-transform-spec-strip | 0.982456 | behaviour 56/57 pass, no guards | 2434 / 0 | 1m 17s | 46.6 s | ok |
| wrong-m4-alter-transform-spec-strip | oracle / m4-alter-transform-spec-strip | 0.982456 | behaviour 56/57 pass, no guards | 2434 / 0 | 1m 10s | 41.8 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 57/57 pass, no guards | 2434 / 0 | 1m 11s | 42.1 s | ok |

Feature tests: 57 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-m1-flip-precedence-spec-src` (authored): Spec mutant (flip-precedence, node spec_src): Prefers env over cli for spec
- `wrong-m3-drop-transform-spec-strip` (authored): Spec mutant (drop-transform, node spec_strip): Does not apply strip to spec
- `wrong-m4-alter-transform-spec-strip` (authored): Spec mutant (alter-transform, node spec_strip): Applies lower instead of strip to spec
