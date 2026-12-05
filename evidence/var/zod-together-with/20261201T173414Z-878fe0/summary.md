# Validation of `zod-together-with`: **ACCEPTED**

Validation id `20261201T173414Z-878fe0`, build `20261201T172714Z-f179d9`, contract `7d93d48a3d066dd9`, total 1901.9 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 43/43 pass, guards 3/3 pass | 5486 / 0 | 5m 31s | 263.5 s | ok |
| nop | nop / none | 0 | behaviour 0/43 pass, guards 3/3 pass | 5486 / 0 | 4m 8s | 197.6 s | ok |
| wrong-m3-widen-sources-login-pair-config | oracle / m3-widen-sources-login-pair-config | 0 | behaviour 18/43 pass, guards 3/3 pass | 5486 / 0 | 4m 13s | 207.8 s | ok |
| wrong-m4-alter-error-field-missing-msg-given | oracle / m4-alter-error-field-missing-msg-given | 0 | behaviour 12/43 pass, guards 3/3 pass | 5486 / 0 | 3m 44s | 183.6 s | ok |
| wrong-m5-alter-error-field-missing-msg-missing | oracle / m5-alter-error-field-missing-msg-missing | 0 | behaviour 12/43 pass, guards 3/3 pass | 5486 / 0 | 5m 48s | 275.8 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 43/43 pass, guards 3/3 pass | 5486 / 0 | 5m 15s | 257.8 s | ok |

Feature tests: 43 behaviour (must fail without the change), 3 guard (must pass with and without it).
Guards protect: Guard tests parse the same inputs with a schema that does not use the new API and check that zod behaves exactly as before.

## Wrong patches
- `wrong-m3-widen-sources-login-pair-config` (authored): Spec mutant (widen-sources, node login_pair-config): Also counts default-map values as explicit
- `wrong-m4-alter-error-field-missing-msg-given` (authored): Spec mutant (alter-error-field, node missing_msg-given): Error message uses missing.opts instead of given.opts for {given}
- `wrong-m5-alter-error-field-missing-msg-missing` (authored): Spec mutant (alter-error-field, node missing_msg-missing): Error message uses given.opts instead of missing.opts for {missing}
