# Validation of `click-format-test-result`: **ACCEPTED**

Validation id `20261130T032619Z-b74c7a`, build `20261130T032212Z-195793`, contract `f8ad6fc6d856568e`, total 911.4 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 10/10 pass, guards 2/2 pass | 2434 / 0 | 2m 17s | 88.1 s | ok |
| nop | nop / none | 0 | behaviour 0/10 pass, guards 2/2 pass | 2434 / 0 | 2m 17s | 100.3 s | ok |
| wrong-w1-omit-empty-exception-message-handling | oracle / w1-omit-empty-exception-message-handling | 0 | behaviour 8/10 pass, guards 2/2 pass | 2434 / 0 | 2m 11s | 64.5 s | ok |
| wrong-w2-empty-output-newline-mismatch | oracle / w2-empty-output-newline-mismatch | 0 | behaviour 5/10 pass, guards 2/2 pass | 2434 / 0 | 1m 56s | 64.7 s | ok |
| wrong-w3-non-empty-output-inline | oracle / w3-non-empty-output-inline | 0 | behaviour 5/10 pass, guards 2/2 pass | 2434 / 0 | 1m 46s | 59.2 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 10/10 pass, guards 2/2 pass | 2434 / 0 | 2m 7s | 82.5 s | ok |

Feature tests: 10 behaviour (must fail without the change), 2 guard (must pass with and without it).
Guards protect: Existing CliRunner invocation, output stream isolation, and Result attributes remain unchanged.

## Wrong patches
- `wrong-w1-omit-empty-exception-message-handling` (authored): R1: Always formats exception with a colon and message even when the exception message is empty.
- `wrong-w2-empty-output-newline-mismatch` (authored): R1: Adds a newline after 'Output:' when result.output is empty instead of formatting it as a single line.
- `wrong-w3-non-empty-output-inline` (authored): R1: Formats non-empty output inline with 'Output: ' instead of on a newline following 'Output:'.
