# LowercasedColorEnvListName: new parameter type

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

New API LowercasedColorEnvListName (a NEW parameter type, used by a repeatable option): split the environment variable's text into several values at a comma; lower-case the value before any check; accept only values from a fixed set.

```python
import click

@click.command()
@click.option('--color', type=click.LowercasedColorEnvListName(), multiple=True, envvar='APP_COLOR')
@click.option('--name')
def cli(color, name):
    ...
```

Environment variables: `APP_COLOR` for `--color`.

## Public API

- `click.LowercasedColorEnvListName()`: A parameter type that does the following: split the environment variable's text into several values at a comma; lower-case the value before any check; accept only values from a fixed set. Its metavar in help output is `LOWERCASEDCOLORENVLISTNAME`.

## Rules

1. **Precedence (color_src).** `'--color'` takes its value from the first of the command line, its environment variable, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
2. **Precedence (name_src).** `'--name'` takes its value from the first of the command line, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
3. **Environment list (color_split_env).** When `'--color'` takes its value from its environment variable, the text is split on `,`, surrounding whitespace is removed from each item, and empty items are dropped. Each item is then one value.
4. **Lower-case (color_lower).** Each value of `'--color'`, from every source, is lower-cased before the rules listed below are applied; the command receives the lower-cased value.
5. **Choice (color_one_of).** The value of `'--color'` must be one of red, green, blue.

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.

- **color_split_env_msg** (color_split_env): raise `click.BadParameter` for the option (click prints `Error: Invalid value for '<option strings>': <message>`) with the message exactly:

  ```
  {value} is not a valid list.
  ```

  `{value}` is Python's repr() of the value exactly as received. Exit code 2.
- **color_one_of_msg** (color_one_of): raise `click.BadParameter` for the option (click prints `Error: Invalid value for '<option strings>': <message>`) with the message exactly:

  ```
  {value} is not an allowed value.
  ```

  `{value}` is Python's repr() of the value exactly as received. Exit code 2.

## Examples

These use the example command above.

- `cli --color red` succeeds.
- `cli --name alpha` succeeds.
- `cli` with environment `APP_COLOR=red,green` succeeds.
- `cli --color MiXeD` fails with exit code 2; the last line of output is:

  ```
  Error: Invalid value for '--color': 'MiXeD' is not an allowed value.
  ```
- `cli --color zz-outsider` fails with exit code 2; the last line of output is:

  ```
  Error: Invalid value for '--color': 'zz-outsider' is not an allowed value.
  ```

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
