# Validation of `click-missing-prerequisite-error`: **ACCEPTED**

Validation id `20261130T042303Z-745da8`, build `20261130T035921Z-df872c`, contract `5c143b34bcfe0808`, total 1097.0 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 17/17 pass, guards 2/2 pass | 2434 / 0 | 3m 9s | 98.8 s | ok |
| nop | nop / none | 0 | behaviour 0/17 pass, guards 2/2 pass | 2434 / 0 | 2m 36s | 102.5 s | ok |
| wrong-w1-empty-string-prerequisite-allowed | oracle / w1-empty-string-prerequisite-allowed | 0 | behaviour 16/17 pass, guards 2/2 pass | 2434 / 0 | 2m 55s | 104.1 s | ok |
| wrong-w2-unquoted-param-name-in-message | oracle / w2-unquoted-param-name-in-message | 0 | behaviour 13/17 pass, guards 2/2 pass | 2434 / 0 | 2m 21s | 89.0 s | ok |
| wrong-w3-empty-custom-message-ignored | oracle / w3-empty-custom-message-ignored | 0 | behaviour 16/17 pass, guards 2/2 pass | 2434 / 0 | 2m 7s | 65.1 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 17/17 pass, guards 2/2 pass | 2434 / 0 | 1m 44s | 59.6 s | ok |

Feature tests: 17 behaviour (must fail without the change), 2 guard (must pass with and without it).
Guards protect: Existing exception classes, usage errors, and command execution without MissingPrerequisite continue to format and exit as before.

## Wrong patches
- `wrong-w1-empty-string-prerequisite-allowed` (authored): R1: Allows an empty string prerequisite without raising ValueError because it skips validation on string inputs.
- `wrong-w2-unquoted-param-name-in-message` (authored): R2: Omits single quotes around the parameter name in the default error message format.
- `wrong-w3-empty-custom-message-ignored` (authored): R2: Checks if message is truthy rather than checking for None, overwriting empty string messages with the default message.
