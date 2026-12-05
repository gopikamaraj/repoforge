# Validation of `click-bug-02-1b0e19f5`: **ACCEPTED**

Validation id `20261201T190644Z-a5c755`, build `20261201T190448Z-0a5dfc`, contract `0449e6078f4dcbcd`, total 801.6 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 48/48 pass, guards 18/18 pass | 2434 / 0 | 2m 2s | 71.2 s | ok |
| nop | nop / none | 0 | behaviour 0/48 pass, guards 18/18 pass | 2407 / 27 | 2m 5s | 79.8 s | ok |
| wrong-w1-lookup-cheat | oracle / w1-lookup-cheat | 0 | behaviour 2/48 pass, guards 18/18 pass | 2407 / 27 | 2m 12s | 76.3 s | ok |
| wrong-w2-delete-check | oracle / w2-delete-check | 0 | behaviour 0/48 pass, guards 18/18 pass | 2407 / 27 | 2m 19s | 84.2 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 48/48 pass, guards 18/18 pass | 2434 / 0 | 2m 30s | 96.0 s | ok |

Feature tests: 48 behaviour (must fail without the change), 18 guard (must pass with and without it).
Guards protect: Guard tests are tests of the same behaviour that pass on the buggy tree; the fix must keep them passing.

## Wrong patches
- `wrong-w1-lookup-cheat` (authored): Lookup cheat: answers only the reported program from a table; the bug stays everywhere else
- `wrong-w2-delete-check` (authored): Deletes the code around the bug instead of correcting it
