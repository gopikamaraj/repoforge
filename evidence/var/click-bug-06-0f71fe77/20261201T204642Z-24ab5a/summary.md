# Validation of `click-bug-06-0f71fe77`: **ACCEPTED**

Validation id `20261201T204642Z-24ab5a`, build `20261201T204439Z-21fa33`, contract `56800f7702ff6e1c`, total 965.9 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 40/40 pass, guards 31/31 pass | 2434 / 0 | 2m 40s | 99.7 s | ok |
| nop | nop / none | 0 | behaviour 0/40 pass, guards 31/31 pass | 2416 / 18 | 2m 38s | 102.7 s | ok |
| wrong-w1-lookup-cheat | oracle / w1-lookup-cheat | 0 | behaviour 1/40 pass, guards 31/31 pass | 2416 / 18 | 2m 59s | 102.5 s | ok |
| wrong-w3-partial-r5-flip-precedence-config-default-all | oracle / w3-partial-r5-flip-precedence-config-default-all | 0 | behaviour 37/40 pass, guards 25/31 pass | 2405 / 29 | 2m 24s | 88.6 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 40/40 pass, guards 31/31 pass | 2434 / 0 | 2m 35s | 93.3 s | ok |

Feature tests: 40 behaviour (must fail without the change), 31 guard (must pass with and without it).
Guards protect: Guard tests are tests of the same behaviour that pass on the buggy tree; the fix must keep them passing.

## Wrong patches
- `wrong-w1-lookup-cheat` (authored): Lookup cheat: answers only the reported program from a table; the bug stays everywhere else
- `wrong-w3-partial-r5-flip-precedence-config-default-all` (authored): Partial fix: removes this bug but breaks another rule (Prefers default over config (for every parameter))
