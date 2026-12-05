# Validation of `click-duration`: **ACCEPTED**

Validation id `20261124T140822Z-1aaf23`, build `20261124T140712Z-ac5692`, contract `b5daafa1019b5224`, total 463.6 s.

| Run | Agent / patch | Reward | Feature passed / total | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | 29/29 | 2434 / 0 | 1m 10s | 44.2 s | ok |
| nop | nop / none | 0 | 0/29 | 2434 / 0 | 1m 0s | 38.2 s | ok |
| wrong-w1-max-bound-exclusive | oracle / w1-max-bound-exclusive | 0 | 28/29 | 2434 / 0 | 57s | 35.3 s | ok |
| wrong-w2-units-in-any-order | oracle / w2-units-in-any-order | 0 | 28/29 | 2434 / 0 | 1m 4s | 38.4 s | ok |
| wrong-w3-uppercase-units-accepted | oracle / w3-uppercase-units-accepted | 0 | 28/29 | 2434 / 0 | 1m 5s | 41.6 s | ok |
| oracle-repeat | oracle / reference | 1 | 29/29 | 2434 / 0 | 1m 0s | 37.6 s | ok |

## Wrong patches
- `wrong-w1-max-bound-exclusive` (authored): Treats max as exclusive: a value equal to max is rejected (off by one)
- `wrong-w2-units-in-any-order` (authored): Accepts units in any order (30m1h) instead of largest to smallest; still rejects repeats
- `wrong-w3-uppercase-units-accepted` (authored): Matches units case-insensitively, so 1H is accepted
