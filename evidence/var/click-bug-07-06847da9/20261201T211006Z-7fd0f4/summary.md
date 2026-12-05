# Validation of `click-bug-07-06847da9`: **ACCEPTED**

Validation id `20261201T211006Z-7fd0f4`, build `20261201T210757Z-c471d4`, contract `b7a8ae485dc5bfc2`, total 1108.7 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 25/25 pass, guards 28/28 pass | 2434 / 0 | 2m 37s | 98.7 s | ok |
| nop | nop / none | 0 | behaviour 0/25 pass, guards 28/28 pass | 2323 / 111 | 2m 28s | 100.7 s | ok |
| wrong-w1-lookup-cheat | oracle / w1-lookup-cheat | 0 | behaviour 2/25 pass, guards 27/28 pass | 2323 / 111 | 2m 46s | 107.5 s | ok |
| wrong-w2-delete-check | oracle / w2-delete-check | 0 | behaviour 12/25 pass, guards 15/28 pass | 0 / 2434 | 2m 18s | 79.6 s | ok |
| wrong-w3-partial-r10-flip-precedence-config-default-all | oracle / w3-partial-r10-flip-precedence-config-default-all | 0 | behaviour 20/25 pass, guards 21/28 pass | 2405 / 29 | 2m 35s | 99.8 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 25/25 pass, guards 28/28 pass | 2434 / 0 | 2m 30s | 94.5 s | ok |

Feature tests: 25 behaviour (must fail without the change), 28 guard (must pass with and without it).
Guards protect: Guard tests are tests of the same behaviour that pass on the buggy tree; the fix must keep them passing.

## Wrong patches
- `wrong-w1-lookup-cheat` (authored): Lookup cheat: answers only the reported program from a table; the bug stays everywhere else
- `wrong-w2-delete-check` (authored): Deletes the code around the bug instead of correcting it
- `wrong-w3-partial-r10-flip-precedence-config-default-all` (authored): Partial fix: removes this bug but breaks another rule (Prefers default over config (for every parameter))
