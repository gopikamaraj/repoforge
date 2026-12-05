# Validation of `click-conflicts-with`: **REJECTED**

Validation id `20261124T122244Z-3f8e6d`, build `20261124T122205Z-8a58b6`, contract `ce26fbe4fbb5cb3d`, total 361.2 s.

| Run | Agent / patch | Reward | Feature passed / total | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | 27/27 | 2434 / 0 | 1m 3s | 40.6 s | feature tests not passing: ['test_single_or_no_option_runs_normally[args0-json=False', 'yaml=False]', 'test_single_or_no_option_runs_normally[args1-json=True', 'yaml=False]', 'test_single_or_no_option_runs_normally[args2-json=False', 'yaml=True]'] |
| nop | nop / none | 0 | 0/27 | 2434 / 0 | 59s | 41.1 s | ok |
| wrong-w1-non-default-source-counts | oracle / w1-non-default-source-counts | 0 | 25/27 | 2434 / 0 | 59s | 36.0 s | ok |
| wrong-w2-declaring-option-listed-first | oracle / w2-declaring-option-listed-first | 0 | 25/27 | 2434 / 0 | 53s | 31.0 s | ok |
| oracle-repeat | oracle / reference | 1 | 27/27 | 2434 / 0 | 58s | 36.6 s | feature tests not passing: ['test_single_or_no_option_runs_normally[args0-json=False', 'yaml=False]', 'test_single_or_no_option_runs_normally[args1-json=True', 'yaml=False]', 'test_single_or_no_option_runs_normally[args2-json=False', 'yaml=True]'] |

## Reasons
- oracle: feature tests not passing: ['test_single_or_no_option_runs_normally[args0-json=False', 'yaml=False]', 'test_single_or_no_option_runs_normally[args1-json=True', 'yaml=False]', 'test_single_or_no_option_runs_normally[args2-json=False', 'yaml=True]']
- oracle-repeat: feature tests not passing: ['test_single_or_no_option_runs_normally[args0-json=False', 'yaml=False]', 'test_single_or_no_option_runs_normally[args1-json=True', 'yaml=False]', 'test_single_or_no_option_runs_normally[args2-json=False', 'yaml=True]']
