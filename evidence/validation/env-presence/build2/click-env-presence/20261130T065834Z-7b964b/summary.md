# Validation of `click-env-presence`: **ACCEPTED**

Validation id `20261130T065834Z-7b964b`, build `20261130T062313Z-6673ca`, contract `2d200681b02b5944`, total 1231.4 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 66/66 pass, no guards | 2434 / 0 | 4m 32s | 182.5 s | ok |
| nop | nop / none | 0 | behaviour 0/66 pass, no guards | 2434 / 0 | 2m 35s | 96.4 s | ok |
| wrong-m6-drop-declare-check-presence-needs-envvar | oracle / m6-drop-declare-check-presence-needs-envvar | 0 | behaviour 65/66 pass, no guards | 2434 / 0 | 2m 45s | 83.3 s | ok |
| wrong-m7-flip-activate-env-all | oracle / m7-flip-activate-env-all | 0 | behaviour 56/66 pass, no guards | 2434 / 0 | 3m 17s | 107.5 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 66/66 pass, no guards | 2434 / 0 | 4m 0s | 173.4 s | ok |

Feature tests: 66 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-m6-drop-declare-check-presence-needs-envvar` (authored): Spec mutant (drop-declare-check, node presence_needs_envvar): Does not reject declarations where "'env_presence' requires 'envvar' to be set." applies
- `wrong-m7-flip-activate-env-all` (authored): Spec mutant (flip-activate-env, node all): Every flag's envvar read as a boolean word: presence never activates
