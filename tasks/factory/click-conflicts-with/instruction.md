# Add mutually exclusive options to click (`conflicts_with`)

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

Users of click often have options that must not be combined, such as `--json` and `--yaml`. Add a `conflicts_with` parameter to `click.Option`, and therefore to the `@click.option(...)` decorator, so that click rejects such combinations itself:

```python
@click.command()
@click.option("--json", "json_", is_flag=True, conflicts_with=["yaml"])
@click.option("--yaml", is_flag=True)
def cli(json_, yaml): ...
```

Running `cli --json --yaml` must fail with a usage error.

## Public API

- `click.Option(..., conflicts_with=None)` accepts a sequence of **parameter names**: the Python identifier stored in `ctx.params` (`"json_"`), not option strings like `"--json"`.
- A single string is treated as one name: `conflicts_with="yaml"` means the same as `conflicts_with=["yaml"]`.
- `None` or an empty sequence means no conflicts. Options behave exactly as before.

## Rules

1. **Explicit values only.** Two conflicting options are an error only when **both** were supplied explicitly. A value is explicit when its `click.core.ParameterSource` is `COMMANDLINE` or `ENVIRONMENT` (an `envvar=` or `auto_envvar_prefix` variable counts).
   - `DEFAULT`, `DEFAULT_MAP` and `PROMPT` values never count.
   - The source decides, not the value. A flag the user typed counts as supplied even if its value is false or empty; for example `--no-json` of a `--json/--no-json` switch counts.
2. **Symmetric.** Declaring the conflict on either option is enough. The order in which the user types the options does not matter.
3. **Not transitive.** If `a` conflicts with `b` and with `c`, then `b` and `c` can still be used together, unless one of them declares a conflict with the other.
4. **Error.** A conflict raises `click.UsageError` with the command's context, so the standalone exit code is 2 and the usage line is printed. The message is exactly:

   ```
   Option {first} cannot be used together with option {second}.
   ```

   - `{first}` and `{second}` are the two options in the order they are declared on the command, regardless of which one declared the conflict or the order they were typed in.
   - Each option is written as its option strings, each in single quotes, joined by `" / "`. Example: `'-o' / '--output'`. Secondary (`--no-…`) names are not included.
   - If several conflicting pairs are supplied, report only one: the pair whose earlier-declared option comes first in declaration order, with ties broken by the later-declared option.
5. **When it is checked.** The check runs while the command parses its arguments, after all of that command's parameters are processed and before its callback runs. On a conflict the callback must not run. Each command checks only its own options, so a group option and a subcommand option are never compared with each other.
6. **Eager options still work.** Options that exit early, such as `--help` and `--version`, take effect as usual even if conflicting options were also given.
7. **Resilient parsing.** When `ctx.resilient_parsing` is true (for example during shell completion), no conflict error is raised.
8. **Invalid declarations are programming errors.** Raise `TypeError` when the command parses its arguments if any name in `conflicts_with` is not another option of the same command. That covers an unknown name, the option's own name and the name of an argument. Raise it even when neither option was supplied.
9. **Introspection.** `Option.to_info_dict()` includes a `"conflicts_with"` key, a list of the declared names in the given order, **only when** the option declares at least one conflict. Options without conflicts produce exactly the same info dict as before.

## Constraints

- Keep all existing behaviour and click's existing test suite passing.
- Do not add new dependencies.
