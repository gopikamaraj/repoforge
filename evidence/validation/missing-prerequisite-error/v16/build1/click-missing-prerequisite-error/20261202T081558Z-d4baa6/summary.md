# Validation of `click-missing-prerequisite-error`: **ACCEPTED**

Validation id `20261202T081558Z-d4baa6`, build `20261202T081252Z-3ee108`, contract `5c143b34bcfe0808`, total 706.5 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 17/17 pass, guards 2/2 pass | 2434 / 0 | 1m 46s | 55.4 s | ok |
| nop | nop / none | 0.0 | behaviour 0/17 pass, guards 2/2 pass | 2434 / 0 | 1m 28s | 55.9 s | ok |
| wrong-w1-empty-string-prerequisite-allowed | oracle / w1-empty-string-prerequisite-allowed | 0.941176 | behaviour 16/17 pass, guards 2/2 pass | 2434 / 0 | 1m 28s | 48.8 s | ok |
| wrong-w2-unquoted-param-name-in-message | oracle / w2-unquoted-param-name-in-message | 0.764706 | behaviour 13/17 pass, guards 2/2 pass | 2434 / 0 | 1m 30s | 54.2 s | ok |
| wrong-w3-empty-custom-message-ignored | oracle / w3-empty-custom-message-ignored | 0.941176 | behaviour 16/17 pass, guards 2/2 pass | 2434 / 0 | 1m 35s | 50.5 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 17/17 pass, guards 2/2 pass | 2434 / 0 | 1m 37s | 57.1 s | ok |

Feature tests: 17 behaviour (must fail without the change), 2 guard (must pass with and without it).
Guards protect: Existing exception classes, usage errors, and command execution without MissingPrerequisite continue to format and exit as before.

## Wrong patches
- `wrong-w1-empty-string-prerequisite-allowed` (authored): R1: Allows an empty string prerequisite without raising ValueError because it skips validation on string inputs.
- `wrong-w2-unquoted-param-name-in-message` (authored): R2: Omits single quotes around the parameter name in the default error message format.
- `wrong-w3-empty-custom-message-ignored` (authored): R2: Checks if message is truthy rather than checking for None, overwriting empty string messages with the default message.
