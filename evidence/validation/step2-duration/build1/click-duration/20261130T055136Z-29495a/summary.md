# Validation of `click-duration`: **ACCEPTED**

Validation id `20261130T055136Z-29495a`, build `20261130T054737Z-3e867f`, contract `b5daafa1019b5224`, total 1152.9 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 29/29 pass, no guards | 2434 / 0 | 2m 58s | 102.9 s | ok |
| nop | nop / none | 0 | behaviour 0/29 pass, no guards | 2434 / 0 | 2m 39s | 97.8 s | ok |
| wrong-w1-max-bound-exclusive | oracle / w1-max-bound-exclusive | 0 | behaviour 28/29 pass, no guards | 2434 / 0 | 2m 14s | 80.8 s | ok |
| wrong-w2-units-in-any-order | oracle / w2-units-in-any-order | 0 | behaviour 28/29 pass, no guards | 2434 / 0 | 2m 19s | 93.3 s | ok |
| wrong-w3-uppercase-units-accepted | oracle / w3-uppercase-units-accepted | 0 | behaviour 28/29 pass, no guards | 2434 / 0 | 2m 48s | 103.5 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 29/29 pass, no guards | 2434 / 0 | 2m 50s | 98.8 s | ok |

Feature tests: 29 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-w1-max-bound-exclusive` (authored): Treats max as exclusive: a value equal to max is rejected (off by one)
- `wrong-w2-units-in-any-order` (authored): Accepts units in any order (30m1h) instead of largest to smallest; still rejects repeats
- `wrong-w3-uppercase-units-accepted` (authored): Matches units case-insensitively, so 1H is accepted
