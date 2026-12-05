# Validation of `click-conflicts-with`: **ACCEPTED**

Validation id `20261124T122916Z-d81d83`, build `20261124T122205Z-8a58b6`, contract `ce26fbe4fbb5cb3d`, total 366.8 s.

| Run | Agent / patch | Reward | Feature passed / total | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | 27/27 | 2434 / 0 | 1m 12s | 45.7 s | ok |
| nop | nop / none | 0 | 0/27 | 2434 / 0 | 56s | 37.9 s | ok |
| wrong-w1-non-default-source-counts | oracle / w1-non-default-source-counts | 0 | 25/27 | 2434 / 0 | 56s | 32.8 s | ok |
| wrong-w2-declaring-option-listed-first | oracle / w2-declaring-option-listed-first | 0 | 25/27 | 2434 / 0 | 53s | 31.8 s | ok |
| oracle-repeat | oracle / reference | 1 | 27/27 | 2434 / 0 | 58s | 37.0 s | ok |
