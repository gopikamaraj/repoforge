# TrimmedLowercasedColorName: new parameter type

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

New API TrimmedLowercasedColorName (a NEW parameter type, used by an argument): remove surrounding whitespace before any check; lower-case the value before any check; accept only values from a fixed set.

```python
import click

@click.command()
@click.argument('color', type=click.TrimmedLowercasedColorName())
@click.option('--name')
def cli(color, name):
    ...
```

## Public API

- `click.TrimmedLowercasedColorName()`: A parameter type that does the following: remove surrounding whitespace before any check; lower-case the value before any check; accept only values from a fixed set. Its metavar in help output is `TRIMMEDLOWERCASEDCOLORNAME`.

## Rules

1. **Precedence (color_src).** `'COLOR'` takes its value from the first of the command line, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
2. **Precedence (name_src).** `'--name'` takes its value from the first of the command line, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
3. **Trim (color_strip).** Surrounding whitespace is removed from each value of `'COLOR'`, from every source, before the rules listed below are applied; the command receives the trimmed value.
4. **Lower-case (color_lower).** Each value of `'COLOR'`, from every source, is lower-cased before the rules listed below are applied; the command receives the lower-cased value.
5. **Choice (color_one_of).** The value of `'COLOR'` must be one of red, green, blue.

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.

- **color_one_of_msg** (color_one_of): raise `click.BadParameter` for the option (click prints `Error: Invalid value for '<option strings>': <message>`) with the message exactly:

  ```
  {value} is not an allowed value.
  ```

  `{value}` is Python's repr() of the value exactly as received. Exit code 2.

## Examples

These use the example command above.

- `cli red` succeeds.
- `cli '  padded  '` fails with exit code 2; the last line of output is:

  ```
  Error: Invalid value for 'TRIMMEDLOWERCASEDCOLORNAME': '  padded  ' is not an allowed value.
  ```
- `cli MiXeD` fails with exit code 2; the last line of output is:

  ```
  Error: Invalid value for 'TRIMMEDLOWERCASEDCOLORNAME': 'MiXeD' is not an allowed value.
  ```
- `cli zz-outsider` fails with exit code 2; the last line of output is:

  ```
  Error: Invalid value for 'TRIMMEDLOWERCASEDCOLORNAME': 'zz-outsider' is not an allowed value.
  ```

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
