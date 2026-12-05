# Factory report (repoforge-0.1.0, 2026-11-24 15:41 UTC)

5 contract(s), 5 accepted, total wall time 2058.6 s (34.3 min).

Feature tests are split into **behaviour** tests (must fail without the change) and **guard** tests (already pass at the pin; must pass with and without the change). The validator enforces both groups in the oracle and nop runs, not only the reward.

| Contract | Type | Prior attempt | Verdict | Oracle | Nop | Wrong patches (derived from public PRs) | Wrong-patch rewards | Oracle repeat | Repro pin -> ref | Build s | Validate s | Total s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `conflicts-with` | feature | none | **ACCEPTED** | 1 (behaviour 27/27 pass, no guards) | 0 (behaviour 0/27 pass, no guards) | 2 (0) | 0,0 | 1 (behaviour 27/27 pass, no guards) | - | 32.3 | 356.3 | 388.6 |
| `duration` | feature | none | **ACCEPTED** | 1 (behaviour 29/29 pass, no guards) | 0 (behaviour 0/29 pass, no guards) | 3 (0) | 0,0,0 | 1 (behaviour 29/29 pass, no guards) | - | 29.8 | 407.6 | 437.4 |
| `envvar-error-hint` | bugfix | none | **ACCEPTED** | 1 (behaviour 9/9 pass, guards 6/6 pass) | 0 (behaviour 0/9 pass, guards 6/6 pass) | 3 (0) | 0,0,0 | 1 (behaviour 9/9 pass, guards 6/6 pass) | exit 1 -> 0 | 30.4 | 401.2 | 431.6 |
| `invoke-parameter-source` | bugfix | rejected_ai_pr | **ACCEPTED** | 1 (behaviour 13/13 pass, guards 5/5 pass) | 0 (behaviour 0/13 pass, guards 5/5 pass) | 3 (1) | 0,0,0 | 1 (behaviour 13/13 pass, guards 5/5 pass) | exit 1 -> 0 | 31.4 | 395.3 | 426.7 |
| `metavar-ellipsis` | change | rejected_ai_pr | **ACCEPTED** | 1 (behaviour 6/6 pass, guards 7/7 pass) | 0 (behaviour 0/6 pass, guards 7/7 pass) | 2 (2) | 0,0 | 1 (behaviour 6/6 pass, guards 7/7 pass) | - | 29.6 | 344.8 | 374.3 |

## What the guard tests protect

- `conflicts-with` (0 guards): no guards; every feature test needs the change.
- `duration` (0 guards): no guards; every feature test needs the change.
- `envvar-error-hint` (6 guards): The 6 guards keep an explicit envvar (string or list) taking priority over the derived name, and keep error messages free of any env var hint when show_envvar is False, allow_from_autoenv is False, there is no prefix, or get_error_hint has no context, so a fix that names the variable too eagerly fails.
- `invoke-parameter-source` (5 guards): The 5 guards keep the calling context's own sources unchanged, keep None for parameters with expose_value=False and for unknown names, keep a plain-callable invoke free of recorded sources, and keep command-line parsing and the values passed by invoke/forward exactly as at the pin.
- `metavar-ellipsis` (7 guards): The 7 guards keep everything outside repeatable value-taking options exactly as at the pin (single-value options, nargs options without multiple, flags and counters, argument usage forms, collected values) and forbid a second ellipsis where the pin already shows one (metavar='ITEM...', nargs=2 with multiple), which is what catches the help-only patch from PR #3775.

## Wrong patches

- `conflicts-with` / `w1-non-default-source-counts` (authored): Treats every non-DEFAULT source as explicit, so DEFAULT_MAP and PROMPT values wrongly conflict
- `conflicts-with` / `w2-declaring-option-listed-first` (authored): Lists the option that declared the conflict first instead of using declaration order
- `duration` / `w1-max-bound-exclusive` (authored): Treats max as exclusive: a value equal to max is rejected (off by one)
- `duration` / `w2-units-in-any-order` (authored): Accepts units in any order (30m1h) instead of largest to smallest; still rejects repeats
- `duration` / `w3-uppercase-units-accepted` (authored): Matches units case-insensitively, so 1H is accepted
- `envvar-error-hint` / `w1-ignores-allow-from-autoenv` (authored): Derives the name without checking allow_from_autoenv, so an option that never reads the variable names it
- `envvar-error-hint` / `w2-root-prefix-in-subcommands` (authored): Uses the root context's prefix, so a subcommand reports MYAPP_PORT instead of MYAPP_SERVE_PORT
- `envvar-error-hint` / `w3-derived-name-without-show-envvar` (authored): Names the derived variable even when show_envvar=False
- `invoke-parameter-source` / `w1-caller-source-for-kwargs-pr3790` (derived from public rejected PR https://github.com/pallets/click/pull/3790): Invoke keyword arguments copy the caller's source for the same name (else DEFAULT) instead of INVOKE, and default_map values report DEFAULT (src change of the PR ported to the pin, plus the INVOKE member the spec requires so tests compare behaviour, not a missing name; its tests dropped)
- `invoke-parameter-source` / `w2-forward-reports-invoke` (authored): forward reports INVOKE for copied values instead of the source the calling context recorded
- `invoke-parameter-source` / `w3-invoke-member-last` (authored): Appends INVOKE after DEFAULT, so it compares as less explicit than a default
- `metavar-ellipsis` / `w1-explicit-metavar-skipped-pr3839` (derived from public rejected PR https://github.com/pallets/click/pull/3839): Adds the marker in Parameter.make_metavar after the explicit-metavar early return, so metavar='NAME' stays unmarked (src change of the PR, ported to the pin; its tests dropped)
- `metavar-ellipsis` / `w2-help-only-double-ellipsis-pr3775` (derived from public rejected PR https://github.com/pallets/click/pull/3775): Appends the marker only in the help row, unconditionally: FLOAT......, ITEM......, and make_metavar is unchanged (src change of the PR, ported to the pin; its tests dropped)

## Evidence

- `conflicts-with`: `docs/evidence/step2/runs/click-conflicts-with/20261124T150739Z-10bfe5`
- `duration`: `docs/evidence/step2/runs/click-duration/20261124T151405Z-6e3438`
- `envvar-error-hint`: `docs/evidence/step2/runs/click-envvar-error-hint/20261124T152123Z-80a588`
- `invoke-parameter-source`: `docs/evidence/step2/runs/click-invoke-parameter-source/20261124T152836Z-b2177d`
- `metavar-ellipsis`: `docs/evidence/step2/runs/click-metavar-ellipsis/20261124T153540Z-e76640`
