# Validation of `click-envvar-error-hint`: **ACCEPTED**

Validation id `20261124T142500Z-d31ee9`, build `20261124T141359Z-25ceda`, contract `c713dbe775f8001e`, total 420.3 s.

| Run | Agent / patch | Reward | Feature passed / total | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | 15/15 | 2434 / 0 | 1m 2s | 38.7 s | ok |
| nop | nop / none | 0 | 6/15 | 2434 / 0 | 59s | 40.7 s | ok |
| wrong-w1-ignores-allow-from-autoenv | oracle / w1-ignores-allow-from-autoenv | 0 | 14/15 | 2434 / 0 | 58s | 33.6 s | ok |
| wrong-w2-root-prefix-in-subcommands | oracle / w2-root-prefix-in-subcommands | 0 | 14/15 | 2434 / 0 | 53s | 30.6 s | ok |
| wrong-w3-derived-name-without-show-envvar | oracle / w3-derived-name-without-show-envvar | 0 | 14/15 | 2434 / 0 | 51s | 30.4 s | ok |
| oracle-repeat | oracle / reference | 1 | 15/15 | 2434 / 0 | 56s | 35.7 s | ok |

## Wrong patches
- `wrong-w1-ignores-allow-from-autoenv` (authored): Derives the name without checking allow_from_autoenv, so an option that never reads the variable names it
- `wrong-w2-root-prefix-in-subcommands` (authored): Uses the root context's prefix, so a subcommand reports MYAPP_PORT instead of MYAPP_SERVE_PORT
- `wrong-w3-derived-name-without-show-envvar` (authored): Names the derived variable even when show_envvar=False
