# Count options can show their accepted range in help

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

Option gains show_count_range=. A count option (count=True) declared with show_count_range=True shows its accepted range 'x>=0' in its help record's bracketed extra list, after the default item. Count options without it keep hiding the range, as before.

```python
import click

@click.command()
@click.option('-v', '--verbose', help='Verbosity.', count=True, show_count_range=True)
@click.option('-q', '--quiet', help='Less output.', count=True)
@click.option('-d', '--debug', help='Debug level.', show_default=True, count=True, envvar='APP_DEBUG', show_count_range=True)
def cli(verbose, quiet, debug):
    ...
```

Environment variables: `APP_DEBUG` for `--debug`.

## Public API

- `click.Option(..., show_count_range=False)`: For an option declared with count=True, show its accepted range (x>=0) in its help text.

## Rules

1. **Help (verbose_count).** A count option (`count=True`, such as `-v` / `--verbose`) declared with `show_count_range=True` shows its accepted range in its help record (`get_help_record(ctx)`): the bracketed extra list includes `x>=0`, after the default item and before `required`. Without `show_count_range` (or with it false) the range stays hidden, as today.
2. **Help (quiet_count).** A count option (`count=True`, such as `-q` / `--quiet`) declared with `show_count_range=True` shows its accepted range in its help record (`get_help_record(ctx)`): the bracketed extra list includes `x>=0`, after the default item and before `required`. Without `show_count_range` (or with it false) the range stays hidden, as today.
3. **Help (debug_count).** A count option (`count=True`, such as `-d` / `--debug`) declared with `show_count_range=True` shows its accepted range in its help record (`get_help_record(ctx)`): the bracketed extra list includes `x>=0`, after the default item and before `required`. Without `show_count_range` (or with it false) the range stays hidden, as today.

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.


## Examples

These use the example command above.

- `cli --verbose` succeeds.
- `cli --quiet` succeeds.
- `cli --debug` succeeds.

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
