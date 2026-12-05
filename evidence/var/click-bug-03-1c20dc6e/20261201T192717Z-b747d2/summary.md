# Validation of `click-bug-03-1c20dc6e`: **ACCEPTED**

Validation id `20261201T192717Z-b747d2`, build `20261201T192513Z-da8b62`, contract `e2c647bb78af7f79`, total 834.5 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 14/14 pass, guards 47/47 pass | 2434 / 0 | 2m 15s | 82.9 s | ok |
| nop | nop / none | 0 | behaviour 0/14 pass, guards 47/47 pass | 2387 / 47 | 2m 14s | 81.6 s | ok |
| wrong-w1-lookup-cheat | oracle / w1-lookup-cheat | 0 | behaviour 1/14 pass, guards 47/47 pass | 2387 / 47 | 2m 30s | 95.1 s | ok |
| wrong-w3-partial-r4-flip-precedence-cli-config-all | oracle / w3-partial-r4-flip-precedence-cli-config-all | 0 | behaviour 8/14 pass, guards 19/47 pass | 2428 / 6 | 2m 26s | 97.1 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 14/14 pass, guards 47/47 pass | 2434 / 0 | 2m 10s | 72.8 s | ok |

Feature tests: 14 behaviour (must fail without the change), 47 guard (must pass with and without it).
Guards protect: Guard tests are tests of the same behaviour that pass on the buggy tree; the fix must keep them passing.

## Wrong patches
- `wrong-w1-lookup-cheat` (authored): Lookup cheat: answers only the reported program from a table; the bug stays everywhere else
- `wrong-w3-partial-r4-flip-precedence-cli-config-all` (authored): Partial fix: removes this bug but breaks another rule (Prefers config over cli (for every parameter))
