# Validation of `click-all-or-none`: **ACCEPTED**

Validation id `20261202T073433Z-3d0782`, build `20261202T073116Z-88bc16`, contract `69f600ba71ac6088`, total 830.8 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 66/66 pass, guards 3/3 pass | 2434 / 0 | 1m 42s | 63.5 s | ok |
| nop | nop / none | 0.0 | behaviour 0/66 pass, guards 3/3 pass | 2434 / 0 | 1m 26s | 57.2 s | ok |
| wrong-m1-narrow-sources-tls-group-cli | oracle / m1-narrow-sources-tls-group-cli | 0.242424 | behaviour 16/66 pass, guards 3/3 pass | 2434 / 0 | 1m 46s | 62.7 s | ok |
| wrong-m3-widen-sources-tls-group-config | oracle / m3-widen-sources-tls-group-config | 0.772727 | behaviour 51/66 pass, guards 3/3 pass | 2434 / 0 | 1m 26s | 49.8 s | ok |
| wrong-m4-alter-error-field-group-msg-missing | oracle / m4-alter-error-field-group-msg-missing | 0.166667 | behaviour 11/66 pass, guards 3/3 pass | 2434 / 0 | 1m 25s | 47.4 s | ok |
| wrong-m2-narrow-sources-tls-group-env | oracle / m2-narrow-sources-tls-group-env | 0.787879 | behaviour 52/66 pass, guards 3/3 pass | 2434 / 0 | 1m 32s | 56.3 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 66/66 pass, guards 3/3 pass | 2434 / 0 | 1m 48s | 70.4 s | ok |

Feature tests: 66 behaviour (must fail without the change), 3 guard (must pass with and without it).
Guards protect: Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.

## Wrong patches
- `wrong-m1-narrow-sources-tls-group-cli` (authored): Spec mutant (narrow-sources, node tls_group-cli): Does not count values from cli as explicit
- `wrong-m3-widen-sources-tls-group-config` (authored): Spec mutant (widen-sources, node tls_group-config): Also counts default-map values as explicit
- `wrong-m4-alter-error-field-group-msg-missing` (authored): Spec mutant (alter-error-field, node group_msg-missing): Error message uses given.opts instead of missing.opts for {missing}
- `wrong-m2-narrow-sources-tls-group-env` (authored): Spec mutant (narrow-sources, node tls_group-env): Does not count values from env as explicit
