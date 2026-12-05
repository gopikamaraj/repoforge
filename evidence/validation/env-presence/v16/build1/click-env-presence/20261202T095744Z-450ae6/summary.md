# Validation of `click-env-presence`: **ACCEPTED**

Validation id `20261202T095744Z-450ae6`, build `20261202T095504Z-a87e27`, contract `2d200681b02b5944`, total 543.2 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 66/66 pass, no guards | 2434 / 0 | 1m 26s | 50.6 s | ok |
| nop | nop / none | 0.0 | behaviour 0/66 pass, no guards | 2434 / 0 | 1m 18s | 49.9 s | ok |
| wrong-m6-drop-declare-check-presence-needs-envvar | oracle / m6-drop-declare-check-presence-needs-envvar | 0.984848 | behaviour 65/66 pass, no guards | 2434 / 0 | 1m 45s | 50.3 s | ok |
| wrong-m7-flip-activate-env-all | oracle / m7-flip-activate-env-all | 0.848485 | behaviour 56/66 pass, no guards | 2434 / 0 | 1m 19s | 46.5 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 66/66 pass, no guards | 2434 / 0 | 1m 24s | 50.4 s | ok |

Feature tests: 66 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-m6-drop-declare-check-presence-needs-envvar` (authored): Spec mutant (drop-declare-check, node presence_needs_envvar): Does not reject declarations where "'env_presence' requires 'envvar' to be set." applies
- `wrong-m7-flip-activate-env-all` (authored): Spec mutant (flip-activate-env, node all): Every flag's envvar read as a boolean word: presence never activates
