# Variadic arguments can require a minimum number of values

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

click.Argument gains min_values=. An argument with nargs=-1 and min_values=N must receive at least N values (from the command line, or its envvar); fewer is an error that names both counts.

```python
import click

@click.command()
@click.option('--name', **_default(defaults, 'name', 'anon'))
@click.argument('files', nargs=-1, envvar='APP_FILES', min_values=2)
def cli(name, files):
    ...
```

Environment variables: `APP_FILES` for `FILES`.

## Public API

- `click.Argument(..., min_values=None)`: For an argument with nargs=-1: the least number of values it must receive. None means no minimum.

## Rules

1. **Precedence (files_src).** `'FILES'` takes its value from the first of the command line, its environment variable, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
2. **Count (files_min).** `'FILES'` must end up with at least 2 values, checked after all sources are resolved, including the default.

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.

- **too_few_msg** (files_min): raise `click.BadParameter` for the option (click prints `Error: Invalid value for '<option strings>': <message>`) with the message exactly:

  ```
  needs at least {limit} values, got {count}.
  ```

  `{limit}` is the limit; `{count}` is the number of values received. Exit code 2.

## Examples

These use the example command above.

- `cli alpha` fails with exit code 2; the last line of output is:

  ```
  Error: Invalid value for '[FILES]...': needs at least 2 values, got 1.
  ```
- `cli alpha alpha alpha` succeeds.
- `cli alpha beta gamma` succeeds.

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
