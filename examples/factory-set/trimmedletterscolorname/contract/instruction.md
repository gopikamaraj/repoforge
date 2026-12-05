# TrimmedLettersColorName: new parameter type

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

New API TrimmedLettersColorName (a NEW parameter type, used by an option): remove surrounding whitespace before any check; reject a value that does not fully match a pattern; accept only values from a fixed set.

```python
import click

@click.command()
@click.option('--color', type=click.TrimmedLettersColorName(), envvar='APP_COLOR')
@click.option('--name')
def cli(color, name):
    ...
```

Environment variables: `APP_COLOR` for `--color`.

## Public API

- `click.TrimmedLettersColorName()`: A parameter type that does the following: remove surrounding whitespace before any check; reject a value that does not fully match a pattern; accept only values from a fixed set. Its metavar in help output is `TRIMMEDLETTERSCOLORNAME`.

## Rules

1. **Precedence (color_src).** `'--color'` takes its value from the first of the command line, its environment variable, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
2. **Precedence (name_src).** `'--name'` takes its value from the first of the command line, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
3. **Trim (color_strip).** Surrounding whitespace is removed from each value of `'--color'`, from every source, before the rules listed below are applied; the command receives the trimmed value.
4. **Pattern (color_pattern).** The value of `'--color'` must fully match `[a-z]+`.
5. **Choice (color_one_of).** The value of `'--color'` must be one of red, green, blue.

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.

- **color_pattern_msg** (color_pattern): raise `click.BadParameter` for the option (click prints `Error: Invalid value for '<option strings>': <message>`) with the message exactly:

  ```
  {value} does not match the required pattern.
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
- `cli --color '  padded  '` fails with exit code 2; the last line of output is:

  ```
  Error: Invalid value for '--color': '  padded  ' is not an allowed value.
  ```
- `cli --color !!` fails with exit code 2; the last line of output is:

  ```
  Error: Invalid value for '--color': '!!' does not match the required pattern.
  ```
- `cli --color green` succeeds.

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
