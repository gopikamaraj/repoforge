# Validation of `click-count-cap`: **ACCEPTED**

Validation id `20261130T123318Z-8a8daf`, build `20261130T122900Z-99434a`, contract `ae9ed6e2abfaa907`, total 756.0 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 58/58 pass, guards 2/2 pass | 2434 / 0 | 2m 21s | 86.3 s | ok |
| nop | nop / none | 0 | behaviour 0/58 pass, guards 2/2 pass | 2434 / 0 | 1m 53s | 72.6 s | ok |
| wrong-m2-shift-boundary-v-max-max | oracle / m2-shift-boundary-v-max-max | 0 | behaviour 43/58 pass, guards 2/2 pass | 2434 / 0 | 1m 53s | 71.5 s | ok |
| wrong-m3-drop-validate-v-max | oracle / m3-drop-validate-v-max | 0 | behaviour 56/58 pass, guards 2/2 pass | 2434 / 0 | 1m 47s | 66.8 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 58/58 pass, guards 2/2 pass | 2434 / 0 | 1m 53s | 69.5 s | ok |

Feature tests: 58 behaviour (must fail without the change), 2 guard (must pass with and without it).
Guards protect: Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.

## Wrong patches
- `wrong-m2-shift-boundary-v-max-max` (authored): Spec mutant (shift-boundary, node v_max-max): Off by one at the max bound of verbose (range max=3 treated as exclusive)
- `wrong-m3-drop-validate-v-max` (authored): Spec mutant (drop-validate, node v_max): Does not check range on verbose at all
