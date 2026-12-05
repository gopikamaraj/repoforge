# Validation of `click-bug-01-era-prom`: **ACCEPTED**

Validation id `20261202T051347Z-b68606`, build `20261202T051229Z-16f1b1`, contract `ec2a19b62b389076`, total 700.1 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 15/15 pass, guards 41/41 pass | 2434 / 0 | 1m 22s | 50.4 s | ok |
| nop | nop / none | 0 | behaviour 0/15 pass, guards 41/41 pass | 2433 / 1 | 1m 16s | 44.1 s | ok |
| wrong-w1-lookup-cheat | oracle / w1-lookup-cheat | 0 | behaviour 1/15 pass, guards 41/41 pass | 2045 / 389 | 1m 29s | 54.3 s | ok |
| wrong-w2-delete-check | oracle / w2-delete-check | 0 | behaviour 0/15 pass, guards 40/41 pass | 2377 / 57 | 1m 17s | 46.7 s | ok |
| wrong-w3-partial-b7-alter-prompt-default-size-prompt-always | oracle / w3-partial-b7-alter-prompt-default-size-prompt-always | 0 | behaviour 1/15 pass, guards 40/41 pass | 2427 / 7 | 1m 22s | 49.6 s | ok |
| wrong-w3-partial-r1-alter-prompt-default-user-name-prompt-all | oracle / w3-partial-r1-alter-prompt-default-user-name-prompt-all | 0 | behaviour 0/15 pass, guards 40/41 pass | 2425 / 9 | 1m 15s | 44.5 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 15/15 pass, guards 41/41 pass | 2434 / 0 | 1m 24s | 49.4 s | ok |

Feature tests: 15 behaviour (must fail without the change), 41 guard (must pass with and without it).
Guards protect: Guard tests are tests of the same behaviour that pass on the buggy tree; the fix must keep them passing.

## Wrong patches
- `wrong-w1-lookup-cheat` (authored): Lookup cheat: answers only the reported program from a table; the bug stays everywhere else
- `wrong-w2-delete-check` (authored): Deletes the code around the bug instead of correcting it
- `wrong-w3-partial-b7-alter-prompt-default-size-prompt-always` (authored): Partial fix: removes this bug but breaks another rule (Prompt of size: show_default rule 'always' instead of 'string')
- `wrong-w3-partial-r1-alter-prompt-default-user-name-prompt-all` (authored): Partial fix: removes this bug but breaks another rule (Prompt of user_name: show_default rule 'always' instead of 'string' (the same rule, for every parameter that states it))

evidence: <scratch folder>/click-bug-01-era-prom/20261202T051347Z-b68606 (path redacted)
