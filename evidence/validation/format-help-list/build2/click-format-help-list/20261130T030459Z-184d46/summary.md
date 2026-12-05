# Validation of `click-format-help-list`: **ACCEPTED**

Validation id `20261130T030459Z-184d46`, build `20261130T024303Z-48afc8`, contract `b240594286f4be8a`, total 1026.4 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 6/6 pass, no guards | 2434 / 0 | 2m 12s | 85.6 s | ok |
| nop | nop / none | 0 | behaviour 0/6 pass, no guards | 2434 / 0 | 1m 58s | 80.5 s | ok |
| wrong-w1-targeted-r1 | oracle / w1-targeted-r1 | 0 | behaviour 0/6 pass, no guards | 2434 / 0 | 1m 48s | 69.3 s | ok |
| wrong-w2-targeted-r2 | oracle / w2-targeted-r2 | 0 | behaviour 3/6 pass, no guards | 2434 / 0 | 1m 54s | 68.0 s | ok |
| wrong-w3-mechanical-any | oracle / w3-mechanical-any | 0 | behaviour 0/6 pass, no guards | 2434 / 0 | 1m 46s | 62.9 s | ok |
| wrong-w4-mechanical-any | oracle / w4-mechanical-any | 0 | behaviour 0/6 pass, no guards | 2434 / 0 | 2m 11s | 66.8 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 6/6 pass, no guards | 2434 / 0 | 2m 13s | 82.0 s | ok |

Feature tests: 6 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-w1-targeted-r1` (authored): R1: The implementation uses a single space for the first line prefix instead of allowing the bullet to be followed by a space as required by the test case logic.
- `wrong-w2-targeted-r2` (authored): R2: The subsequent indent uses a single space after the bullet instead of the specified indent amount.
- `wrong-w3-mechanical-any` (authored): mechanical mutant (return): `return '\n'.join(lines)` -> `return None` at src/click/formatting.py:131
- `wrong-w4-mechanical-any` (authored): mechanical mutant (statement): statement removed: `lines.append(wrapped)` at src/click/formatting.py:130
