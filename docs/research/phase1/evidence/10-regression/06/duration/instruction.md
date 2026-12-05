# Add a click.Duration parameter type (1h30m -> timedelta)

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

A parameter type that reads a compact duration such as 1h30m and gives the command a datetime.timedelta, with optional inclusive bounds.

```python
from datetime import timedelta
import click

@click.command()
@click.option('--timeout', type=click.Duration(min=timedelta(seconds=30), max=timedelta(seconds=3600)), envvar='APP_TIMEOUT')
def cli(timeout):
    ...
```

Environment variables: `APP_TIMEOUT` for `--timeout`.

## Public API

- `click.Duration(min=None, max=None)`: A click.ParamType named "duration" that converts a string such as 1h30m into a datetime.timedelta. Its metavar in help output is `DURATION`.

## Rules

1. **Precedence (t_src).** `'--timeout'` takes its value from the first of the command line, its environment variable, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
2. **Grammar (t_parse).** A value of `'--timeout'` is one or more `<digits><unit>` segments with no separators; units (`d` = 86400, `h` = 3600, `m` = 60, `s` = 1 base units) must appear largest first, each at most once; units are case-sensitive; leading and trailing whitespace is removed first; digits are ASCII 0-9 only; a bare number means `s`; totals above 86399999999999 base units are invalid.
3. **Range (t_min).** The value of `'--timeout'`, in base units, must be at least 30.
4. **Range (t_max).** The value of `'--timeout'`, in base units, must be at most 3600.

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.

- **invalid_msg** (t_parse): raise `click.BadParameter` for the option (click prints `Error: Invalid value for '<option strings>': <message>`) with the message exactly:

  ```
  {value} is not a valid duration.
  ```

  `{value}` is Python's repr() of the value exactly as received. Exit code 2.
- **short_msg** (t_min): raise `click.BadParameter` for the option (click prints `Error: Invalid value for '<option strings>': <message>`) with the message exactly:

  ```
  {value} is shorter than the minimum {min}.
  ```

  `{value}` is the value in compact form; `{min}` is the bound in compact form. Exit code 2.
- **long_msg** (t_max): raise `click.BadParameter` for the option (click prints `Error: Invalid value for '<option strings>': <message>`) with the message exactly:

  ```
  {value} is longer than the maximum {max}.
  ```

  `{value}` is the value in compact form; `{max}` is the bound in compact form. Exit code 2.

## Examples

These use the example command above.

- `cli --timeout 30s` succeeds.
- `cli --timeout 30m1h` fails with exit code 2; the last line of output is:

  ```
  Error: Invalid value for '--timeout': '30m1h' is not a valid duration.
  ```
- `cli --timeout 29s` fails with exit code 2; the last line of output is:

  ```
  Error: Invalid value for '--timeout': 29s is shorter than the minimum 30s.
  ```
- `cli --timeout 1h1s` fails with exit code 2; the last line of output is:

  ```
  Error: Invalid value for '--timeout': 1h1s is longer than the maximum 1h.
  ```

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
