# Step 1: feature candidates for pallets/click 8.5.1 (cf19179e8e2fd54c601378cec9e0d21bb12b6fb1)

Absence evidence: `03-feature-absence-grep.txt` (`grep -rniE` over `src/`, `docs/`, `CHANGES.md`).
The three candidates touch different parts of click (type conversion, cross-parameter validation, command dispatch and help), so they also differ as task types.

## A. `click.Duration`: a parameter type that parses "1h30m" into `datetime.timedelta`
**What:** `click.Duration(min=None, max=None)` converts strings such as `90`, `45s`, `1h30m` or `2d4h` to `timedelta`.
**Rules:**
- The value is one or more `<integer><unit>` segments. Units are `d`, `h`, `m` and `s`, lowercase only.
- Units must appear in descending order (`d > h > m > s`), and each unit at most once.
- A bare integer means seconds. Surrounding whitespace is stripped; internal whitespace, signs, decimals and empty strings are rejected.
- `min` and `max` are optional inclusive `timedelta` bounds. Out-of-range values are rejected with a message that names the bound.
- A `timedelta` value (for example a default) is passed through unchanged, but bounds still apply.
- Invalid input fails like other click types: exit code 2, with `'<value>' is not a valid duration`.
- The metavar is `DURATION`, and `to_info_dict()` includes `min` and `max`.

**Why absent:** no `timedelta`, `duration` or `Duration` anywhere in `src`, `docs` or `CHANGES.md`. `click/__init__.py` exports no such type.
**Size:** about 50–70 lines in `types.py`, plus a one-line export.
**Tests (CliRunner):**
1. `--timeout 1h30m` gives `timedelta(seconds=5400)`, and `--timeout 90` gives 90 seconds.
2. `30m1h` (wrong order) and `1h1h` (repeated unit) give exit 2 with the error text.
3. `1.5h`, `-5s`, `1H` and an empty string are rejected.
4. `Duration(max=timedelta(hours=1))` rejects `1h1s` but accepts `1h` (inclusive boundary).
5. A `default=timedelta(minutes=5)` passes through; `--help` shows `DURATION`.

## B. `conflicts_with`: mutually exclusive options
**What:** `@click.option("--json", conflicts_with=["yaml"])` makes `--json` and `--yaml` mutually exclusive.
**Rules:**
- A conflict is raised only when **both** parameters were supplied explicitly, meaning their `ParameterSource` is `COMMANDLINE` or `ENVIRONMENT`. Values from `DEFAULT` or `DEFAULT_MAP` never conflict.
- The rule is symmetric: declaring it on one side is enough, and the check works whichever option comes first on the command line.
- Names are parameter names (the Python identifier), not option strings.
- A name that isn't a parameter of the command raises `TypeError` when the command is invoked. This is a programming error, not a usage error.
- The error is a `UsageError` (exit 2) worded `Option '--json' cannot be used together with '--yaml'.`, listing the two options in declaration order.
- `Option.to_info_dict()` includes `conflicts_with`.

**Why absent:** no `conflicts_with`, `mutually exclusive` or `exclusive_with` anywhere. `docs/contrib.md:32` sends users to Cloup for "constraints".
**Size:** about 40–60 lines in `core.py`: an `Option.__init__` parameter, the info dict, and a check in `Command.parse_args` after all parameters are processed, because both sources must be known.
**Tests (CliRunner):**
1. `--json --yaml` gives exit 2 with the exact message; `--yaml --json` gives the same message.
2. Only `--json` exits 0.
3. `--json` with `YAML` set through `auto_envvar_prefix` conflicts (environment counts).
4. `--json` with `yaml` coming from `default_map` or a non-None default does not conflict.
5. `conflicts_with=["nope"]` raises `TypeError` on invocation.

## C. First-class command aliases on `Group`
**What:** `@cli.command(aliases=["rm", "del"])` and `Group.add_command(cmd, aliases=...)` register extra names for a subcommand.
**Rules:**
- An alias resolves to the same command object. `ctx.invoked_subcommand` and `ctx.info_name` keep the alias the user typed.
- An alias that matches an existing command name or alias raises `ValueError` at registration.
- Aliases are not listed as separate commands: `list_commands()` returns canonical names only.
- `--help` shows `remove (rm, del)` in the command list.
- Unknown-name errors and "Did you mean" suggestions still work.
- Aliases are matched exactly; `token_normalize_func` is applied to aliases as it is to names.

**Why absent:** `grep aliases` only finds `docs/extending-click.md` §Command Aliases, which is a do-it-yourself `Group` subclass recipe, and the Cloup entry in `docs/contrib.md`. The public API has no `aliases` parameter.
**Size:** about 50–80 lines in `core.py` and `decorators.py`.
**Tests (CliRunner):**
1. `cli rm x` runs `remove`.
2. Help output contains `remove (rm, del)` and no separate `rm` row.
3. Registering an alias that clashes with an existing command raises `ValueError`.
4. `list_commands()` excludes aliases.
5. With `token_normalize_func=str.lower`, `cli RM` resolves.
