# Validation of `click-all-or-none`: **ACCEPTED**

Validation id `20261130T040930Z-be29c5`, build `20261130T040200Z-855152`, contract `69f600ba71ac6088`, total 1467.3 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 66/66 pass, guards 3/3 pass | 2434 / 0 | 2m 26s | 87.4 s | ok |
| nop | nop / none | 0 | behaviour 0/66 pass, guards 3/3 pass | 2434 / 0 | 2m 29s | 99.8 s | ok |
| wrong-m1-narrow-sources-tls-group-cli | oracle / m1-narrow-sources-tls-group-cli | 0 | behaviour 16/66 pass, guards 3/3 pass | 2434 / 0 | 2m 48s | 108.9 s | ok |
| wrong-m3-widen-sources-tls-group-config | oracle / m3-widen-sources-tls-group-config | 0 | behaviour 51/66 pass, guards 3/3 pass | 2434 / 0 | 3m 40s | 149.1 s | ok |
| wrong-m4-alter-error-field-group-msg-missing | oracle / m4-alter-error-field-group-msg-missing | 0 | behaviour 11/66 pass, guards 3/3 pass | 2434 / 0 | 3m 4s | 84.9 s | ok |
| wrong-m2-narrow-sources-tls-group-env | oracle / m2-narrow-sources-tls-group-env | 0 | behaviour 52/66 pass, guards 3/3 pass | 2434 / 0 | 2m 46s | 99.3 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 66/66 pass, guards 3/3 pass | 2434 / 0 | 2m 54s | 104.7 s | ok |

Feature tests: 66 behaviour (must fail without the change), 3 guard (must pass with and without it).
Guards protect: Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.

## Wrong patches
- `wrong-m1-narrow-sources-tls-group-cli` (authored): Spec mutant (narrow-sources, node tls_group-cli): Does not count values from cli as explicit
- `wrong-m3-widen-sources-tls-group-config` (authored): Spec mutant (widen-sources, node tls_group-config): Also counts default-map values as explicit
- `wrong-m4-alter-error-field-group-msg-missing` (authored): Spec mutant (alter-error-field, node group_msg-missing): Error message uses given.opts instead of missing.opts for {missing}
- `wrong-m2-narrow-sources-tls-group-env` (authored): Spec mutant (narrow-sources, node tls_group-env): Does not count values from env as explicit
