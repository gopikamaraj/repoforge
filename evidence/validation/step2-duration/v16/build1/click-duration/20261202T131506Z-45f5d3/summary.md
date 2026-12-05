# Validation of `click-duration`: **ACCEPTED**

Validation id `20261202T131506Z-45f5d3`, build `20261202T131159Z-2a78ef`, contract `b5daafa1019b5224`, total 662.5 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 29/29 pass, no guards | 2434 / 0 | 1m 39s | 64.3 s | ok |
| nop | nop / none | 0.0 | behaviour 0/29 pass, no guards | 2434 / 0 | 1m 30s | 49.5 s | ok |
| wrong-w1-max-bound-exclusive | oracle / w1-max-bound-exclusive | 0.965517 | behaviour 28/29 pass, no guards | 2434 / 0 | 1m 21s | 45.1 s | ok |
| wrong-w2-units-in-any-order | oracle / w2-units-in-any-order | 0.965517 | behaviour 28/29 pass, no guards | 2434 / 0 | 1m 33s | 54.8 s | ok |
| wrong-w3-uppercase-units-accepted | oracle / w3-uppercase-units-accepted | 0.965517 | behaviour 28/29 pass, no guards | 2434 / 0 | 1m 28s | 50.4 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 29/29 pass, no guards | 2434 / 0 | 1m 29s | 50.0 s | ok |

Feature tests: 29 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-w1-max-bound-exclusive` (authored): Treats max as exclusive: a value equal to max is rejected (off by one)
- `wrong-w2-units-in-any-order` (authored): Accepts units in any order (30m1h) instead of largest to smallest; still rejects repeats
- `wrong-w3-uppercase-units-accepted` (authored): Matches units case-insensitively, so 1H is accepted
