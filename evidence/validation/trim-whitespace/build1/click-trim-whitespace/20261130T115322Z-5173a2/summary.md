# Validation of `click-trim-whitespace`: **ACCEPTED**

Validation id `20261130T115322Z-5173a2`, build `20261130T114743Z-aa7947`, contract `119a8f6eeb603d3a`, total 1077.2 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 55/55 pass, guards 3/3 pass | 2434 / 0 | 2m 54s | 117.9 s | ok |
| nop | nop / none | 0 | behaviour 0/55 pass, guards 3/3 pass | 2434 / 0 | 2m 19s | 91.7 s | ok |
| wrong-m3-drop-transform-mode-strip | oracle / m3-drop-transform-mode-strip | 0 | behaviour 54/55 pass, guards 3/3 pass | 2434 / 0 | 2m 25s | 90.7 s | ok |
| wrong-m4-alter-transform-mode-strip | oracle / m4-alter-transform-mode-strip | 0 | behaviour 54/55 pass, guards 3/3 pass | 2434 / 0 | 3m 24s | 135.1 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 55/55 pass, guards 3/3 pass | 2434 / 0 | 3m 1s | 114.4 s | ok |

Feature tests: 55 behaviour (must fail without the change), 3 guard (must pass with and without it).
Guards protect: Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.

## Wrong patches
- `wrong-m3-drop-transform-mode-strip` (authored): Spec mutant (drop-transform, node mode_strip): Does not apply strip to mode
- `wrong-m4-alter-transform-mode-strip` (authored): Spec mutant (alter-transform, node mode_strip): Applies lower instead of strip to mode
