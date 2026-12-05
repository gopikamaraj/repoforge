# Validation of `click-label`: **ACCEPTED**

Validation id `20261204T144700Z-1f57a9`, build `20261204T144626Z-d3c948`, contract `e66f5eff648fdad4`, total 508.6 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 59/59 pass, no guards | 2434 / 0 | 1m 19s | 49.3 s | ok |
| nop | nop / none | 0.0 | behaviour 0/59 pass, no guards | 2434 / 0 | 1m 6s | 41.2 s | ok |
| wrong-m1-flip-precedence-spec-src | oracle / m1-flip-precedence-spec-src | 0.966102 | behaviour 57/59 pass, no guards | 2434 / 0 | 1m 10s | 40.9 s | ok |
| wrong-m3-drop-validate-spec-one-of | oracle / m3-drop-validate-spec-one-of | 0.983051 | behaviour 58/59 pass, no guards | 2434 / 0 | 1m 9s | 41.0 s | ok |
| wrong-m4-alter-error-field-spec-one-of-msg-value | oracle / m4-alter-error-field-spec-one-of-msg-value | 0.983051 | behaviour 58/59 pass, no guards | 2434 / 0 | 1m 10s | 40.9 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 59/59 pass, no guards | 2434 / 0 | 1m 10s | 41.1 s | ok |

Feature tests: 59 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-m1-flip-precedence-spec-src` (authored): Spec mutant (flip-precedence, node spec_src): Prefers env over cli for spec
- `wrong-m3-drop-validate-spec-one-of` (authored): Spec mutant (drop-validate, node spec_one_of): Does not check one_of on spec at all
- `wrong-m4-alter-error-field-spec-one-of-msg-value` (authored): Spec mutant (alter-error-field, node spec_one_of_msg-value): Error message uses raw.str instead of raw.repr for {value}
