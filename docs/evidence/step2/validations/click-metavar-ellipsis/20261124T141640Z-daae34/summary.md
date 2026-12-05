# Validation of `click-metavar-ellipsis`: **ACCEPTED**

Validation id `20261124T141640Z-daae34`, build `20261124T140940Z-3ed0da`, contract `15c21cf8dbf53ccf`, total 487.7 s.

| Run | Agent / patch | Reward | Feature passed / total | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | 13/13 | 2434 / 0 | 1m 40s | 55.5 s | ok |
| nop | nop / none | 0 | 7/13 | 2434 / 0 | 1m 26s | 62.5 s | ok |
| wrong-w1-explicit-metavar-skipped-pr3839 | oracle / w1-explicit-metavar-skipped-pr3839 | 0 | 10/13 | 2434 / 0 | 1m 5s | 35.2 s | ok |
| wrong-w2-help-only-double-ellipsis-pr3775 | oracle / w2-help-only-double-ellipsis-pr3775 | 0 | 10/13 | 2434 / 0 | 1m 2s | 37.2 s | ok |
| oracle-repeat | oracle / reference | 1 | 13/13 | 2434 / 0 | 1m 25s | 56.9 s | ok |

## Wrong patches
- `wrong-w1-explicit-metavar-skipped-pr3839` (derived from public rejected PR https://github.com/pallets/click/pull/3839): Adds the marker in Parameter.make_metavar after the explicit-metavar early return, so metavar='NAME' stays unmarked (src change of the PR, ported to the pin; its tests dropped)
- `wrong-w2-help-only-double-ellipsis-pr3775` (derived from public rejected PR https://github.com/pallets/click/pull/3775): Appends the marker only in the help row, unconditionally: FLOAT......, ITEM......, and make_metavar is unchanged (src change of the PR, ported to the pin; its tests dropped)
