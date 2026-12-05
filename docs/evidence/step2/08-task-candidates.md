# Step 2 §5: six candidate click tasks (pin `cf19179e`, click 8.5.1)

**Evidence:**
- **Absence and bug reproductions:** `07-candidate-repros-at-pin.txt`, run inside the pinned click image.
- **Upstream `main`:** none of these areas changed after 8.5.1. 28 commits; the only related one adds `context_settings` to `CliRunner.invoke`.
- **Contamination check:** pull requests on pallets/click matching each issue or keyword, read on 2026-11-24. A public PR means a model may have seen an attempted solution. The rejected "AI junk" PRs were closed by the maintainers, but their diffs are still public.

## Coverage (with Step 1's task)
| # | Task | Type | Area | Rule kinds | API surface | Size (ref. lines) | Public prior attempt |
|---|---|---|---|---|---|---|---|
| S1 | conflicts-with (done) | feature | core-parsing | source-precedence, cross-parameter, ordering, error-format | new-parameter | 68 | none found |
| C1 | `click.Duration` type | feature | types | parsing, boundary, ordering, error-format | new-type | 50–70 | none found |
| C2 | Group command aliases | feature | command-dispatch | cross-command, output-format, compatibility | new-parameter | 50–80 | old closed PR #1675 (2020, different API) |
| C3 | `...` after metavars of `multiple=True` options (#3652) | **change** | help-formatting | output-format, compatibility, boundary | changed-behaviour | 15–30 | rejected AI PRs #3839, #3775, #3725 |
| C4 | `NO_COLOR` / `FORCE_COLOR` support (#3022) | **change** | terminal-output | source-precedence, boundary, compatibility | changed-behaviour | 20–40 | rejected AI PRs #3845, #3629, #3568 |
| C5 | Env var missing from error hints with `auto_envvar_prefix` (#3914) | **bugfix** (real at pin) | error-reporting | error-format, source-precedence, cross-command | changed-behaviour | 15–30 | none found |
| C6 | `get_parameter_source` after `ctx.invoke`/`ctx.forward` (#2753) | **bugfix** (real at pin) | core-context | state, source-precedence | changed-behaviour (+ maybe a new enum member) | 30–50 | closed "AI junk" PR #3790 |

Any four of C1–C6 plus S1 cover all three task types. Every set of four covers at least 4 areas and 4 rule kinds, except sets that leave out both change and bugfix tasks.

---

## C1. `click.Duration`: parse `1h30m` into `datetime.timedelta` (feature)
- **Rules:**
  - The value is one or more `<integer><unit>` segments, with units `d`, `h`, `m`, `s` in lowercase.
  - Units must come in descending order, and each unit at most once.
  - A bare integer means seconds.
  - Surrounding whitespace is stripped. Internal whitespace, signs, decimals and empty strings are rejected.
  - Optional `min` and `max` bounds are inclusive.
  - A `timedelta` default passes through unchanged, but the bounds still apply.
  - Errors exit with code 2: `'<value>' is not a valid duration`.
  - The metavar is `DURATION`, and `to_info_dict()` includes `min` and `max`.
- **Absent:** no `timedelta` or `duration` anywhere in `src`, `docs` or `CHANGES.md` (Step 1 grep).
- **Tests:**
  - `1h30m` gives 5400 s, and `90` gives 90 s.
  - `30m1h` and `1h1h` are rejected.
  - `1.5h`, `-5s` and `1H` are rejected.
  - With `max=1h`, `1h` is accepted and `1h1s` is rejected.
  - A timedelta default passes through, and help shows `DURATION`.
- **Wrong patches:** W1 makes the `max` bound exclusive (off by one). W2 accepts units in any order.

## C2. Command aliases on `Group` (feature)
- **Rules:**
  - `@group.command(aliases=[...])` and `add_command(cmd, aliases=...)` resolve to the same command, and `ctx.info_name` is the alias the user typed.
  - An alias that clashes with an existing name or alias raises `ValueError` at registration.
  - `list_commands()` returns canonical names only.
  - Help shows `remove (rm, del)` with no separate alias rows.
  - `token_normalize_func` applies to aliases.
  - Unknown-command errors are unchanged.
- **Absent:** `docs/extending-click.md` only shows a do-it-yourself `Group` subclass recipe, and `docs/contrib.md` points to Cloup for aliases.
- **Wrong patches:** W1 lists aliases as separate commands in `list_commands()` and in help. W2 skips the clash check against existing aliases.

## C3. Show `...` after the metavar of repeatable options (#3652) (change)
- **Rules:**
  - In the help option list, an option with `multiple=True` shows its metavar followed by `...` (`--foo TEXT...`). This also applies to an explicit `metavar=` (`--tag NAME...`) and to a `Choice` (`--mode [a|b]...`).
  - There is never a double ellipsis: a metavar that already ends in `...` is left alone.
  - With `nargs>1`, the ellipsis comes once, after the whole group (`--point FLOAT FLOAT...`).
  - Flags and counters (no metavar) are unchanged, and so are arguments, which already use `...` for `nargs=-1`.
  - `Option.make_metavar(ctx)` returns the ellipsis form, so custom formatters see it.
  - `to_info_dict()` is unchanged.
- **Regression safety:** no existing click test pins the help text of a `multiple=True` option; they only check defaults. Build calibration will confirm this.
- **Wrong patches:** W1 adds the ellipsis to flags as well (`--verbose...`). W2 doubles an explicit `metavar="X..."`.

## C4. `NO_COLOR` / `FORCE_COLOR` (#3022) (change)
- **Rules:**
  - Applies only when no explicit preference exists, meaning `color` is not passed to `echo`/`secho` and the context has no `color` setting.
  - A non-empty `NO_COLOR` strips ANSI.
  - Otherwise, a non-empty `FORCE_COLOR` keeps ANSI even on a non-terminal stream.
  - Otherwise, the current terminal detection applies.
  - `NO_COLOR` beats `FORCE_COLOR`. Empty values are ignored. An explicit `color=True/False` (argument or context) beats both. `style()` is unchanged.
- **Absent:** neither variable appears anywhere in click's source. At the pin, `FORCE_COLOR=1` did not keep ANSI on a `StringIO`.
- **Wrong patches:** W1 lets `FORCE_COLOR` beat `NO_COLOR`. W2 treats an empty `NO_COLOR=""` as set.

## C5. `show_envvar` drops the derived env var from error messages (#3914) (bugfix, reproduced at the pin)
- **Reproduction at the pin:**
  - `--help` shows `[env var: MYAPP_PORT; required]`.
  - A missing value gives `Error: Missing option '--port'.`, and an invalid one gives `Invalid value for '--port': …`, both **without** the env var.
  - With `envvar="MYAPP_PORT"` set explicitly, the error does include `(env var: 'MYAPP_PORT')`.
- **Rules:**
  - With `show_envvar=True`, no explicit `envvar`, `allow_from_autoenv=True` and a context `auto_envvar_prefix`, missing and invalid-value errors include the derived name in the same `(env var: '…')` format.
  - The name is exactly the one help shows, including nested-group prefixes (`MYAPP_SUB_PORT`) and dashes turned into underscores.
  - An explicit `envvar` wins.
  - Nothing changes with `show_envvar=False`, `allow_from_autoenv=False`, or no prefix.
- **Wrong patches:** W1 ignores `allow_from_autoenv=False`. W2 uses only the root prefix in nested groups (`MYAPP_PORT` instead of `MYAPP_SUB_PORT`).

## C6. `get_parameter_source` after `ctx.invoke` / `ctx.forward` (#2753) (bugfix, reproduced at the pin)
- **Reproduction at the pin:** inside a command reached through `ctx.forward(t)` or `ctx.invoke(t, count=42)`, `ctx.get_parameter_source("count")` returns `None`, even for a plain default. A direct call gives `DEFAULT`.
- **Proposed rules:**
  - Parameters filled from their default report `DEFAULT`.
  - Values passed as keyword arguments to `invoke` report a new `ParameterSource.INVOKE` member (alternative: `COMMANDLINE`, with no new API).
  - `forward` copies the source the parent recorded for that parameter, so a value typed on the command line stays `COMMANDLINE`.
  - The parent context's sources are never changed.
- **Decision needed if picked:** `INVOKE` (new enum member, more API) or `COMMANDLINE` (none).
- **Wrong patches:** W1 marks forwarded values as `INVOKE` instead of copying the parent's source. W2 leaves defaulted parameters as `None` (fixes only the kwargs).

## Recommendation
Pick **C1, C3, C5 and C6**. Together with S1, that gives 2 features, 1 change and 2 bug fixes across 5 areas, with rule kinds from parsing and boundaries to state.
- **C5 and C1** have no public prior attempt.
- **C3** is the smaller of the two changes. **C4** has richer rules but a rejected public PR covering the same three variables.
- **C2** adds more lines than variety: like S1, it adds a new parameter to an existing decorator.
