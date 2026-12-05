# Validation of `click-port`: **ACCEPTED**

Validation id `20261204T164207Z-b86f86`, build `20261204T164126Z-0b5813`, contract `b09c81cadbea4f5e`, total 589.8 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 44/44 pass, no guards | 2434 / 0 | 1m 29s | 49.7 s | ok |
| nop | nop / none | 0.0 | behaviour 0/44 pass, no guards | 2434 / 0 | 1m 22s | 51.1 s | ok |
| wrong-m1-flip-precedence-spec-src | oracle / m1-flip-precedence-spec-src | 0.840909 | behaviour 37/44 pass, no guards | 2434 / 0 | 1m 24s | 49.9 s | ok |
| wrong-m3-drop-transform-spec-lower | oracle / m3-drop-transform-spec-lower | 0.977273 | behaviour 43/44 pass, no guards | 2434 / 0 | 1m 23s | 45.3 s | ok |
| wrong-m4-alter-transform-spec-lower | oracle / m4-alter-transform-spec-lower | 0.977273 | behaviour 43/44 pass, no guards | 2434 / 0 | 1m 18s | 46.8 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 44/44 pass, no guards | 2434 / 0 | 1m 17s | 45.7 s | ok |

Feature tests: 44 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-m1-flip-precedence-spec-src` (authored): Spec mutant (flip-precedence, node spec_src): Prefers config over cli for spec
- `wrong-m3-drop-transform-spec-lower` (authored): Spec mutant (drop-transform, node spec_lower): Does not apply lower to spec
- `wrong-m4-alter-transform-spec-lower` (authored): Spec mutant (alter-transform, node spec_lower): Applies strip instead of lower to spec
