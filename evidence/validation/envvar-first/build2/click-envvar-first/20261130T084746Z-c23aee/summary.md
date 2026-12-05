# Validation of `click-envvar-first`: **ACCEPTED**

Validation id `20261130T084746Z-c23aee`, build `20261130T082756Z-fd2bf9`, contract `63e495f66260ec2f`, total 1364.0 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 63/63 pass, no guards | 2434 / 0 | 3m 13s | 134.5 s | ok |
| nop | nop / none | 0 | behaviour 0/63 pass, no guards | 2434 / 0 | 2m 28s | 107.8 s | ok |
| wrong-m1-flip-precedence-region-src | oracle / m1-flip-precedence-region-src | 0 | behaviour 59/63 pass, no guards | 2434 / 0 | 2m 35s | 92.2 s | ok |
| wrong-m3-drop-declare-check-first-needs-envvar | oracle / m3-drop-declare-check-first-needs-envvar | 0 | behaviour 62/63 pass, no guards | 2434 / 0 | 3m 11s | 145.1 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 63/63 pass, no guards | 2434 / 0 | 5m 26s | 155.3 s | ok |

Feature tests: 63 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-m1-flip-precedence-region-src` (authored): Spec mutant (flip-precedence, node region_src): Prefers cli over env for region
- `wrong-m3-drop-declare-check-first-needs-envvar` (authored): Spec mutant (drop-declare-check, node first_needs_envvar): Does not reject declarations where "'envvar_first' requires 'envvar' to be set." applies
