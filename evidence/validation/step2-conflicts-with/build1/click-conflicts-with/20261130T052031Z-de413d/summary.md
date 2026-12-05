# Validation of `click-conflicts-with`: **ACCEPTED**

Validation id `20261130T052031Z-de413d`, build `20261130T051551Z-5b5ed4`, contract `afc6fb57d4f5aa14`, total 800.3 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 27/27 pass, no guards | 2434 / 0 | 2m 12s | 83.7 s | ok |
| nop | nop / none | 0 | behaviour 0/27 pass, no guards | 2434 / 0 | 2m 7s | 96.3 s | ok |
| wrong-w1-non-default-source-counts | oracle / w1-non-default-source-counts | 0 | behaviour 25/27 pass, no guards | 2434 / 0 | 2m 22s | 67.4 s | ok |
| wrong-w2-declaring-option-listed-first | oracle / w2-declaring-option-listed-first | 0 | behaviour 25/27 pass, no guards | 2434 / 0 | 1m 59s | 73.1 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 27/27 pass, no guards | 2434 / 0 | 2m 13s | 81.1 s | ok |

Feature tests: 27 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-w1-non-default-source-counts` (authored): Treats every non-DEFAULT source as explicit, so DEFAULT_MAP and PROMPT values wrongly conflict
- `wrong-w2-declaring-option-listed-first` (authored): Lists the option that declared the conflict first instead of using declaration order
