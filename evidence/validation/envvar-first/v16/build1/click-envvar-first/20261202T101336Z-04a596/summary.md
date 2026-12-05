# Validation of `click-envvar-first`: **ACCEPTED**

Validation id `20261202T101336Z-04a596`, build `20261202T101035Z-bf75ea`, contract `63e495f66260ec2f`, total 583.1 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 63/63 pass, no guards | 2434 / 0 | 1m 23s | 50.1 s | ok |
| nop | nop / none | 0.0 | behaviour 0/63 pass, no guards | 2434 / 0 | 1m 25s | 51.0 s | ok |
| wrong-m1-flip-precedence-region-src | oracle / m1-flip-precedence-region-src | 0.936508 | behaviour 59/63 pass, no guards | 2434 / 0 | 1m 32s | 50.7 s | ok |
| wrong-m3-drop-declare-check-first-needs-envvar | oracle / m3-drop-declare-check-first-needs-envvar | 0.984127 | behaviour 62/63 pass, no guards | 2434 / 0 | 1m 25s | 49.8 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 63/63 pass, no guards | 2434 / 0 | 1m 36s | 53.0 s | ok |

Feature tests: 63 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-m1-flip-precedence-region-src` (authored): Spec mutant (flip-precedence, node region_src): Prefers cli over env for region
- `wrong-m3-drop-declare-check-first-needs-envvar` (authored): Spec mutant (drop-declare-check, node first_needs_envvar): Does not reject declarations where "'envvar_first' requires 'envvar' to be set." applies
