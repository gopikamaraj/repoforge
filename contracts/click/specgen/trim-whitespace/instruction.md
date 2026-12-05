# trim_whitespace: new keyword for the Choice type

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

New keyword(s) on click.Choice for an option of the choice type: when trim_whitespace is set, surrounding whitespace is removed before any check.

```python
import click

@click.command()
@click.option('--mode', type=click.Choice(['red', 'green', 'blue'], trim_whitespace=True), envvar='APP_MODE')
@click.option('--name')
def cli(mode, name):
    ...
```

Environment variables: `APP_MODE` for `--mode`.

## Public API

- `click.Choice(..., trim_whitespace=False)`: When trim_whitespace is set, surrounding whitespace is removed before any check.

## Rules

1. **Precedence (mode_src).** `'--mode'` takes its value from the first of the command line, its environment variable, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
2. **Whitespace (mode_strip).** Surrounding whitespace is removed from each value of `'--mode'`, whichever source it comes from, before any check listed below.
3. **Choice (mode_choice).** The value of `'--mode'` must be one of red, green, blue.

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.

- **mode_choice_msg** (mode_choice): raise `click.BadParameter` for the option (click prints `Error: Invalid value for '<option strings>': <message>`) with the message exactly:

  ```
  {value} is not one of {choices}.
  ```

  `{value}` is Python's repr() of the value exactly as received; `{choices}` is the allowed values, each in single quotes, joined by ', '. Exit code 2.

## Examples

These use the example command above.

- `cli --mode red` succeeds.
- `cli --mode '  padded  '` fails with exit code 2; the last line of output is:

  ```
  Error: Invalid value for '--mode': '  padded  ' is not one of 'red', 'green', 'blue'.
  ```
- `cli --mode zz-outsider` fails with exit code 2; the last line of output is:

  ```
  Error: Invalid value for '--mode': 'zz-outsider' is not one of 'red', 'green', 'blue'.
  ```

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
