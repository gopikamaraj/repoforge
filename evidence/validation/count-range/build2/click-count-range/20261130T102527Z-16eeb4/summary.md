# Validation of `click-count-range`: **ACCEPTED**

Validation id `20261130T102527Z-16eeb4`, build `20261130T101024Z-6e3b0a`, contract `a71d4d407df111f0`, total 955.9 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 70/70 pass, guards 1/1 pass | 2434 / 0 | 1m 57s | 71.3 s | ok |
| nop | nop / none | 0 | behaviour 0/70 pass, guards 1/1 pass | 2434 / 0 | 1m 56s | 78.0 s | ok |
| wrong-m3-flip-range-help-verbose-count | oracle / m3-flip-range-help-verbose-count | 0 | behaviour 67/70 pass, guards 0/1 pass | 2433 / 1 | 3m 1s | 114.1 s | ok |
| wrong-m4-drop-keyword-effect-verbose-count | oracle / m4-drop-keyword-effect-verbose-count | 0 | behaviour 62/70 pass, guards 1/1 pass | 2434 / 0 | 2m 54s | 112.9 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 70/70 pass, guards 1/1 pass | 2434 / 0 | 2m 52s | 109.2 s | ok |

Feature tests: 70 behaviour (must fail without the change), 1 guard (must pass with and without it).
Guards protect: Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.

## Wrong patches
- `wrong-m3-flip-range-help-verbose-count` (authored): Spec mutant (flip-range-help, node verbose_count): Count options' range item is shown regardless of the rule
- `wrong-m4-drop-keyword-effect-verbose-count` (authored): Spec mutant (drop-keyword-effect, node verbose_count): `show_count_range` is accepted but does not show the range
