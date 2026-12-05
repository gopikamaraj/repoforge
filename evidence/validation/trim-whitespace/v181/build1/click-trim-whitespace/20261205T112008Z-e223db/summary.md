# Validation of `click-trim-whitespace`: **ACCEPTED**

Validation id `20261205T112008Z-e223db`, build `20261205T111840Z-fa3ec2`, contract `ee067f60e67027cc`, total 396.9 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 55/55 pass, guards 3/3 pass | 2434 / 0 | 1m 6s | 39.1 s | ok |
| nop | nop / none | 0.0 | behaviour 0/55 pass, guards 3/3 pass | 2434 / 0 | 1m 4s | 39.5 s | ok |
| wrong-m3-drop-transform-mode-strip | oracle / m3-drop-transform-mode-strip | 0.981818 | behaviour 54/55 pass, guards 3/3 pass | 2434 / 0 | 1m 8s | 38.9 s | ok |
| wrong-m4-alter-transform-mode-strip | oracle / m4-alter-transform-mode-strip | 0.981818 | behaviour 54/55 pass, guards 3/3 pass | 2434 / 0 | 1m 8s | 39.2 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 55/55 pass, guards 3/3 pass | 2434 / 0 | 1m 9s | 40.2 s | ok |

Feature tests: 55 behaviour (must fail without the change), 3 guard (must pass with and without it).
Guards protect: Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.

## Wrong patches
- `wrong-m3-drop-transform-mode-strip` (authored): Spec mutant (drop-transform, node mode_strip): Does not apply strip to mode
- `wrong-m4-alter-transform-mode-strip` (authored): Spec mutant (alter-transform, node mode_strip): Applies lower instead of strip to mode
