# Validation of `click-bug-05-607316f9`: **ACCEPTED**

Validation id `20261201T201735Z-e9686f`, build `20261201T201532Z-109e8c`, contract `a8b4ffed2f0b23a0`, total 1304.0 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 7/7 pass, guards 28/28 pass | 2434 / 0 | 2m 25s | 87.0 s | ok |
| nop | nop / none | 0 | behaviour 0/7 pass, guards 28/28 pass | 2425 / 9 | 2m 23s | 91.5 s | ok |
| wrong-w1-lookup-cheat | oracle / w1-lookup-cheat | 0 | behaviour 1/7 pass, guards 28/28 pass | 2037 / 397 | 3m 7s | 121.7 s | ok |
| wrong-w2-delete-check | oracle / w2-delete-check | 0 | behaviour 0/7 pass, guards 28/28 pass | 2425 / 9 | 2m 31s | 90.6 s | ok |
| wrong-w3-partial-b1-alter-prompt-default-arg1-prompt-always | oracle / w3-partial-b1-alter-prompt-default-arg1-prompt-always | 0 | behaviour 1/7 pass, guards 28/28 pass | 2427 / 7 | 2m 29s | 90.3 s | ok |
| wrong-w3-partial-b2-alter-prompt-default-arg1-prompt-bool | oracle / w3-partial-b2-alter-prompt-default-arg1-prompt-bool | 0 | behaviour 1/7 pass, guards 28/28 pass | 2427 / 7 | 2m 34s | 96.3 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 7/7 pass, guards 28/28 pass | 2434 / 0 | 2m 47s | 104.3 s | ok |

Feature tests: 7 behaviour (must fail without the change), 28 guard (must pass with and without it).
Guards protect: Guard tests are tests of the same behaviour that pass on the buggy tree; the fix must keep them passing.

## Wrong patches
- `wrong-w1-lookup-cheat` (authored): Lookup cheat: answers only the reported program from a table; the bug stays everywhere else
- `wrong-w2-delete-check` (authored): Deletes the code around the bug instead of correcting it
- `wrong-w3-partial-b1-alter-prompt-default-arg1-prompt-always` (authored): Partial fix: removes this bug but breaks another rule (Prompt of arg1: show_default rule 'always' instead of 'string')
- `wrong-w3-partial-b2-alter-prompt-default-arg1-prompt-bool` (authored): Partial fix: removes this bug but breaks another rule (Prompt of arg1: show_default rule 'bool' instead of 'string')
