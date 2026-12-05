# Validation of `click-format-help-list`: **ACCEPTED**

Validation id `20261126T145359Z-6d2c00`, build `20261126T145327Z-d2645b`, contract `6a66ed511e23b0bb`, total 560.1 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 10/10 pass, no guards | 2434 / 0 | 1m 3s | 36.9 s | ok |
| nop | nop / none | 0 | behaviour 0/10 pass, no guards | 2434 / 0 | 59s | 38.0 s | ok |
| wrong-w1-targeted-r1 | oracle / w1-targeted-r1 | 0 | behaviour 7/10 pass, no guards | 2434 / 0 | 1m 2s | 37.3 s | ok |
| wrong-w2-targeted-r2 | oracle / w2-targeted-r2 | 0 | behaviour 2/10 pass, no guards | 2434 / 0 | 59s | 34.5 s | ok |
| wrong-w3-mechanical-any | oracle / w3-mechanical-any | 0 | behaviour 0/10 pass, no guards | 2434 / 0 | 1m 0s | 34.9 s | ok |
| wrong-w4-mechanical-any | oracle / w4-mechanical-any | 0 | behaviour 2/10 pass, no guards | 2434 / 0 | 1m 14s | 48.1 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 10/10 pass, no guards | 2434 / 0 | 1m 24s | 51.0 s | ok |

Feature tests: 10 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-w1-targeted-r1` (authored): R1: The subsequent indent is set to a single space instead of two, causing wrapped lines to be misaligned.
- `wrong-w2-targeted-r2` (authored): R2: The bullet character is used without a trailing space, causing it to violate R2's expected output format.
- `wrong-w3-mechanical-any` (authored): mechanical mutant (return): `return '\n'.join(lines)` -> `return None` at src/click/formatting.py:135
- `wrong-w4-mechanical-any` (authored): mechanical mutant (statement): statement removed: `lines.append(wrap_text(item, width=width, initial_indent=f'{bullet} ', subsequen` at src/click/formatting.py:129
