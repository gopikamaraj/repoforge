# Validation of `click-envvar-error-hint`: **ACCEPTED**

Validation id `20261130T064813Z-e5b1df`, build `20261130T063602Z-47bf69`, contract `cb9c4ba6438dbcf5`, total 1852.3 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 9/9 pass, guards 6/6 pass | 2434 / 0 | 4m 33s | 163.7 s | ok |
| nop | nop / none | 0 | behaviour 0/9 pass, guards 6/6 pass | 2434 / 0 | 4m 34s | 193.2 s | ok |
| wrong-w1-ignores-allow-from-autoenv | oracle / w1-ignores-allow-from-autoenv | 0 | behaviour 9/9 pass, guards 5/6 pass | 2434 / 0 | 2m 46s | 83.5 s | ok |
| wrong-w2-root-prefix-in-subcommands | oracle / w2-root-prefix-in-subcommands | 0 | behaviour 8/9 pass, guards 6/6 pass | 2434 / 0 | 2m 44s | 84.1 s | ok |
| wrong-w3-derived-name-without-show-envvar | oracle / w3-derived-name-without-show-envvar | 0 | behaviour 9/9 pass, guards 5/6 pass | 2434 / 0 | 3m 18s | 104.1 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 9/9 pass, guards 6/6 pass | 2434 / 0 | 3m 59s | 169.6 s | ok |

Feature tests: 9 behaviour (must fail without the change), 6 guard (must pass with and without it).
Guards protect: The 6 guards keep an explicit envvar (string or list) taking priority over the derived name, and keep error messages free of any env var hint when show_envvar is False, allow_from_autoenv is False, there is no prefix, or get_error_hint has no context, so a fix that names the variable too eagerly fails.

## Wrong patches
- `wrong-w1-ignores-allow-from-autoenv` (authored): Derives the name without checking allow_from_autoenv, so an option that never reads the variable names it
- `wrong-w2-root-prefix-in-subcommands` (authored): Uses the root context's prefix, so a subcommand reports MYAPP_PORT instead of MYAPP_SERVE_PORT
- `wrong-w3-derived-name-without-show-envvar` (authored): Names the derived variable even when show_envvar=False
