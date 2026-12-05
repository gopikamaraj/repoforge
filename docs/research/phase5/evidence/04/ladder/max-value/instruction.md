# Integer options can declare a maximum value, shown in help

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

click.Option gains max_value=. For an integer option with max_value=N, a value above N from any source (command line, envvar, default map or default) is an error, and the option's help record shows "max N".

```python
import click

@click.command()
@click.option('-w', '--workers', type=int, help='Worker count.', envvar='APP_WORKERS', **_default(defaults, 'workers', 4), max_value=8)
@click.option('--retries', type=int, help='Retries.', **_default(defaults, 'retries', 1))
def cli(workers, retries):
    ...
```

Environment variables: `APP_WORKERS` for `--workers`.

## Public API

- `click.Option(..., max_value=None)`: For an integer option: the largest value allowed. None means no limit. Shown in help as 'max N'.

## Rules

1. **Precedence (w_src).** `'-w' / '--workers'` takes its value from the first of the command line, its environment variable, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
2. **Range (w_max).** The value of `'-w' / '--workers'`, in base units, must be at most 8.
3. **Help (help_max).** In the help record of `'-w' / '--workers'` (`get_help_record(ctx)`), when `max_value` is set, the bracketed extra list ends with `max {value}` (`{value}` is the value of `max_value`). Items are joined by `; ` inside `[...]`, after two spaces when there is help text.

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.

- **too_big_msg** (w_max): raise `click.BadParameter` for the option (click prints `Error: Invalid value for '<option strings>': <message>`) with the message exactly:

  ```
  {value} is above the maximum of {bound}.
  ```

  `{value}` is the value; `{bound}` is the bound. Exit code 2.

## Examples

These use the example command above.

- `cli --workers 1` succeeds.
- `cli --workers 9` fails with exit code 2; the last line of output is:

  ```
  Error: Invalid value for '-w' / '--workers': 9 is above the maximum of 8.
  ```

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
