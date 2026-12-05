# Validation of `click-format-test-result`: **ACCEPTED**

Validation id `20261202T075706Z-c4466f`, build `20261202T075314Z-dcb8f1`, contract `f8ad6fc6d856568e`, total 731.3 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 10/10 pass, guards 2/2 pass | 2434 / 0 | 1m 35s | 55.8 s | ok |
| nop | nop / none | 0.0 | behaviour 0/10 pass, guards 2/2 pass | 2434 / 0 | 2m 4s | 80.2 s | ok |
| wrong-w1-omit-empty-exception-message-handling | oracle / w1-omit-empty-exception-message-handling | 0.8 | behaviour 8/10 pass, guards 2/2 pass | 2434 / 0 | 1m 37s | 58.7 s | ok |
| wrong-w2-empty-output-newline-mismatch | oracle / w2-empty-output-newline-mismatch | 0.5 | behaviour 5/10 pass, guards 2/2 pass | 2434 / 0 | 1m 26s | 48.2 s | ok |
| wrong-w3-non-empty-output-inline | oracle / w3-non-empty-output-inline | 0.5 | behaviour 5/10 pass, guards 2/2 pass | 2434 / 0 | 1m 29s | 52.7 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 10/10 pass, guards 2/2 pass | 2434 / 0 | 1m 30s | 53.3 s | ok |

Feature tests: 10 behaviour (must fail without the change), 2 guard (must pass with and without it).
Guards protect: Existing CliRunner invocation, output stream isolation, and Result attributes remain unchanged.

## Wrong patches
- `wrong-w1-omit-empty-exception-message-handling` (authored): R1: Always formats exception with a colon and message even when the exception message is empty.
- `wrong-w2-empty-output-newline-mismatch` (authored): R1: Adds a newline after 'Output:' when result.output is empty instead of formatting it as a single line.
- `wrong-w3-non-empty-output-inline` (authored): R1: Formats non-empty output inline with 'Output: ' instead of on a newline following 'Output:'.
