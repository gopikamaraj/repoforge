# Validation of `click-invoke-parameter-source`: **ACCEPTED**

Validation id `20261130T085135Z-41bae7`, build `20261130T082753Z-ea9e37`, contract `aa7694bebd35ec68`, total 1688.4 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 13/13 pass, guards 5/5 pass | 2434 / 0 | 2m 28s | 93.7 s | ok |
| nop | nop / none | 0 | behaviour 0/13 pass, guards 5/5 pass | 2434 / 0 | 2m 26s | 97.4 s | ok |
| wrong-w1-caller-source-for-kwargs-pr3790 | oracle / w1-caller-source-for-kwargs-pr3790 | 0 | behaviour 5/13 pass, guards 5/5 pass | 2434 / 0 | 3m 14s | 145.3 s | ok |
| wrong-w2-forward-reports-invoke | oracle / w2-forward-reports-invoke | 0 | behaviour 9/13 pass, guards 5/5 pass | 2434 / 0 | 5m 29s | 152.8 s | ok |
| wrong-w3-invoke-member-last | oracle / w3-invoke-member-last | 0 | behaviour 12/13 pass, guards 5/5 pass | 2434 / 0 | 3m 44s | 127.8 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 13/13 pass, guards 5/5 pass | 2434 / 0 | 3m 28s | 135.9 s | ok |

Feature tests: 13 behaviour (must fail without the change), 5 guard (must pass with and without it).
Guards protect: The 5 guards keep the calling context's own sources unchanged, keep None for parameters with expose_value=False and for unknown names, keep a plain-callable invoke free of recorded sources, and keep command-line parsing and the values passed by invoke/forward exactly as at the pin.

## Wrong patches
- `wrong-w1-caller-source-for-kwargs-pr3790` (derived from public rejected PR https://github.com/pallets/click/pull/3790): Invoke keyword arguments copy the caller's source for the same name (else DEFAULT) instead of INVOKE, and default_map values report DEFAULT (src change of the PR ported to the pin, plus the INVOKE member the spec requires so tests compare behaviour, not a missing name; its tests dropped)
- `wrong-w2-forward-reports-invoke` (authored): forward reports INVOKE for copied values instead of the source the calling context recorded
- `wrong-w3-invoke-member-last` (authored): Appends INVOKE after DEFAULT, so it compares as less explicit than a default
