# Validation of `click-conflicts-with`: **ACCEPTED**

Validation id `20261202T125622Z-3b778b`, build `20261202T125129Z-2f5749`, contract `afc6fb57d4f5aa14`, total 678.3 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 27/27 pass, no guards | 2434 / 0 | 2m 14s | 58.4 s | ok |
| nop | nop / none | 0.0 | behaviour 0/27 pass, no guards | 2434 / 0 | 1m 38s | 65.8 s | ok |
| wrong-w1-non-default-source-counts | oracle / w1-non-default-source-counts | 0.925926 | behaviour 25/27 pass, no guards | 2434 / 0 | 1m 34s | 54.2 s | ok |
| wrong-w2-declaring-option-listed-first | oracle / w2-declaring-option-listed-first | 0.925926 | behaviour 25/27 pass, no guards | 2434 / 0 | 1m 29s | 52.1 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 27/27 pass, no guards | 2434 / 0 | 1m 41s | 56.6 s | ok |

Feature tests: 27 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-w1-non-default-source-counts` (authored): Treats every non-DEFAULT source as explicit, so DEFAULT_MAP and PROMPT values wrongly conflict
- `wrong-w2-declaring-option-listed-first` (authored): Lists the option that declared the conflict first instead of using declaration order
