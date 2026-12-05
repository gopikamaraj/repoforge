# Validation of `click-invoke-parameter-source`: **ACCEPTED**

Validation id `20261124T143201Z-839a50`, build `20261124T141905Z-1e8bbc`, contract `4d698fea979f564b`, total 379.5 s.

| Run | Agent / patch | Reward | Feature passed / total | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | 18/18 | 2434 / 0 | 54s | 33.2 s | ok |
| nop | nop / none | 0 | 5/18 | 2434 / 0 | 51s | 34.3 s | ok |
| wrong-w1-caller-source-for-kwargs-pr3790 | oracle / w1-caller-source-for-kwargs-pr3790 | 0 | 10/18 | 2434 / 0 | 51s | 30.2 s | ok |
| wrong-w2-forward-reports-invoke | oracle / w2-forward-reports-invoke | 0 | 14/18 | 2434 / 0 | 52s | 30.4 s | ok |
| wrong-w3-invoke-member-last | oracle / w3-invoke-member-last | 0 | 17/18 | 2434 / 0 | 54s | 30.7 s | ok |
| oracle-repeat | oracle / reference | 1 | 18/18 | 2434 / 0 | 55s | 33.3 s | ok |

## Wrong patches
- `wrong-w1-caller-source-for-kwargs-pr3790` (derived from public rejected PR https://github.com/pallets/click/pull/3790): Invoke keyword arguments copy the caller's source for the same name (else DEFAULT) instead of INVOKE, and default_map values report DEFAULT (src change of the PR ported to the pin, plus the INVOKE member the spec requires so tests compare behaviour, not a missing name; its tests dropped)
- `wrong-w2-forward-reports-invoke` (authored): forward reports INVOKE for copied values instead of the source the calling context recorded
- `wrong-w3-invoke-member-last` (authored): Appends INVOKE after DEFAULT, so it compares as less explicit than a default
