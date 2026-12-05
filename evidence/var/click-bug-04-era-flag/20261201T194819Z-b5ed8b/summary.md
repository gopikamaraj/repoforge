# Validation of `click-bug-04-era-flag`: **ACCEPTED**

Validation id `20261201T194819Z-b5ed8b`, build `20261201T194617Z-3408b5`, contract `4f96cf58c3000f26`, total 1326.1 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 30/30 pass, guards 32/32 pass | 2434 / 0 | 5m 1s | 249.0 s | ok |
| nop | nop / none | 0 | behaviour 0/30 pass, guards 32/32 pass | 2408 / 26 | 4m 1s | 168.3 s | ok |
| wrong-w1-lookup-cheat | oracle / w1-lookup-cheat | 0 | behaviour 1/30 pass, guards 32/32 pass | 2078 / 356 | 3m 46s | 159.1 s | ok |
| wrong-w2-delete-check | oracle / w2-delete-check | 0 | behaviour 0/30 pass, guards 32/32 pass | 2408 / 26 | 2m 50s | 104.5 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 30/30 pass, guards 32/32 pass | 2434 / 0 | 2m 37s | 98.0 s | ok |

Feature tests: 30 behaviour (must fail without the change), 32 guard (must pass with and without it).
Guards protect: Guard tests are tests of the same behaviour that pass on the buggy tree; the fix must keep them passing.

## Wrong patches
- `wrong-w1-lookup-cheat` (authored): Lookup cheat: answers only the reported program from a table; the bug stays everywhere else
- `wrong-w2-delete-check` (authored): Deletes the code around the bug instead of correcting it
