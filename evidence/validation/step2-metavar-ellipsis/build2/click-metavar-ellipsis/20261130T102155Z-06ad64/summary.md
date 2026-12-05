# Validation of `click-metavar-ellipsis`: **ACCEPTED**

Validation id `20261130T102155Z-06ad64`, build `20261130T100652Z-ff1fde`, contract `836051cb73905d0a`, total 930.0 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 6/6 pass, guards 7/7 pass | 2434 / 0 | 2m 16s | 93.4 s | ok |
| nop | nop / none | 0 | behaviour 0/6 pass, guards 7/7 pass | 2434 / 0 | 1m 59s | 84.2 s | ok |
| wrong-w1-explicit-metavar-skipped-pr3839 | oracle / w1-explicit-metavar-skipped-pr3839 | 0 | behaviour 3/6 pass, guards 7/7 pass | 2434 / 0 | 1m 56s | 72.1 s | ok |
| wrong-w2-help-only-double-ellipsis-pr3775 | oracle / w2-help-only-double-ellipsis-pr3775 | 0 | behaviour 5/6 pass, guards 5/7 pass | 2434 / 0 | 2m 59s | 120.9 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 6/6 pass, guards 7/7 pass | 2434 / 0 | 2m 50s | 122.1 s | ok |

Feature tests: 6 behaviour (must fail without the change), 7 guard (must pass with and without it).
Guards protect: The 7 guards keep everything outside repeatable value-taking options exactly as at the pin (single-value options, nargs options without multiple, flags and counters, argument usage forms, collected values) and forbid a second ellipsis where the pin already shows one (metavar='ITEM...', nargs=2 with multiple), which is what catches the help-only patch from PR #3775.

## Wrong patches
- `wrong-w1-explicit-metavar-skipped-pr3839` (derived from public rejected PR https://github.com/pallets/click/pull/3839): Adds the marker in Parameter.make_metavar after the explicit-metavar early return, so metavar='NAME' stays unmarked (src change of the PR, ported to the pin; its tests dropped)
- `wrong-w2-help-only-double-ellipsis-pr3775` (derived from public rejected PR https://github.com/pallets/click/pull/3775): Appends the marker only in the help row, unconditionally: FLOAT......, ITEM......, and make_metavar is unchanged (src change of the PR, ported to the pin; its tests dropped)
