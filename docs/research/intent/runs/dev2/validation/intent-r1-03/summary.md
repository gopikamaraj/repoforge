# Validation of `click-identifier`: **ACCEPTED**

Validation id `20261204T150351Z-e3baa8`, build `20261204T150319Z-0b4ea6`, contract `7048c5f1ab28b7ad`, total 706.6 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 58/58 pass, no guards | 2434 / 0 | 1m 8s | 40.3 s | ok |
| nop | nop / none | 0.0 | behaviour 0/58 pass, no guards | 2434 / 0 | 1m 7s | 41.9 s | ok |
| wrong-m1-flip-precedence-spec-src | oracle / m1-flip-precedence-spec-src | 0.931034 | behaviour 54/58 pass, no guards | 2434 / 0 | 1m 14s | 44.9 s | ok |
| wrong-m3-drop-validate-spec-one-of | oracle / m3-drop-validate-spec-one-of | 0.982759 | behaviour 57/58 pass, no guards | 2434 / 0 | 1m 11s | 42.1 s | ok |
| wrong-m4-alter-error-field-spec-one-of-msg-value | oracle / m4-alter-error-field-spec-one-of-msg-value | 0.982759 | behaviour 57/58 pass, no guards | 2434 / 0 | 2m 34s | 86.4 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 58/58 pass, no guards | 2434 / 0 | 2m 35s | 84.7 s | ok |

Feature tests: 58 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-m1-flip-precedence-spec-src` (authored): Spec mutant (flip-precedence, node spec_src): Prefers env over cli for spec
- `wrong-m3-drop-validate-spec-one-of` (authored): Spec mutant (drop-validate, node spec_one_of): Does not check one_of on spec at all
- `wrong-m4-alter-error-field-spec-one-of-msg-value` (authored): Spec mutant (alter-error-field, node spec_one_of_msg-value): Error message uses raw.str instead of raw.repr for {value}
