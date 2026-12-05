# Validation of `click-metavar-ellipsis`: **ACCEPTED**

Validation id `20261124T153540Z-e76640`, build `20261124T153511Z-361212`, contract `836051cb73905d0a`, total 344.7 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 6/6 pass, guards 7/7 pass | 2434 / 0 | 57s | 35.8 s | ok |
| nop | nop / none | 0 | behaviour 0/6 pass, guards 7/7 pass | 2434 / 0 | 52s | 34.9 s | ok |
| wrong-w1-explicit-metavar-skipped-pr3839 | oracle / w1-explicit-metavar-skipped-pr3839 | 0 | behaviour 3/6 pass, guards 7/7 pass | 2434 / 0 | 54s | 32.1 s | ok |
| wrong-w2-help-only-double-ellipsis-pr3775 | oracle / w2-help-only-double-ellipsis-pr3775 | 0 | behaviour 5/6 pass, guards 5/7 pass | 2434 / 0 | 53s | 31.3 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 6/6 pass, guards 7/7 pass | 2434 / 0 | 58s | 36.4 s | ok |

Feature tests: 6 behaviour (must fail without the change), 7 guard (must pass with and without it).
Guards protect: The 7 guards keep everything outside repeatable value-taking options exactly as at the pin (single-value options, nargs options without multiple, flags and counters, argument usage forms, collected values) and forbid a second ellipsis where the pin already shows one (metavar='ITEM...', nargs=2 with multiple), which is what catches the help-only patch from PR #3775.

## Wrong patches
- `wrong-w1-explicit-metavar-skipped-pr3839` (derived from public rejected PR https://github.com/pallets/click/pull/3839): Adds the marker in Parameter.make_metavar after the explicit-metavar early return, so metavar='NAME' stays unmarked (src change of the PR, ported to the pin; its tests dropped)
- `wrong-w2-help-only-double-ellipsis-pr3775` (derived from public rejected PR https://github.com/pallets/click/pull/3775): Appends the marker only in the help row, unconditionally: FLOAT......, ITEM......, and make_metavar is unchanged (src change of the PR, ported to the pin; its tests dropped)
