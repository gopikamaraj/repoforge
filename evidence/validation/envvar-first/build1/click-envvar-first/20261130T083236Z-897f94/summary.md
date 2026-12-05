# Validation of `click-envvar-first`: **ACCEPTED**

Validation id `20261130T083236Z-897f94`, build `20261130T082536Z-2280b3`, contract `63e495f66260ec2f`, total 907.1 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 63/63 pass, no guards | 2434 / 0 | 2m 42s | 96.0 s | ok |
| nop | nop / none | 0 | behaviour 0/63 pass, no guards | 2434 / 0 | 2m 42s | 108.6 s | ok |
| wrong-m1-flip-precedence-region-src | oracle / m1-flip-precedence-region-src | 0 | behaviour 59/63 pass, no guards | 2434 / 0 | 2m 1s | 68.6 s | ok |
| wrong-m3-drop-declare-check-first-needs-envvar | oracle / m3-drop-declare-check-first-needs-envvar | 0 | behaviour 62/63 pass, no guards | 2434 / 0 | 2m 6s | 72.7 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 63/63 pass, no guards | 2434 / 0 | 2m 11s | 83.8 s | ok |

Feature tests: 63 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-m1-flip-precedence-region-src` (authored): Spec mutant (flip-precedence, node region_src): Prefers cli over env for region
- `wrong-m3-drop-declare-check-first-needs-envvar` (authored): Spec mutant (drop-declare-check, node first_needs_envvar): Does not reject declarations where "'envvar_first' requires 'envvar' to be set." applies
