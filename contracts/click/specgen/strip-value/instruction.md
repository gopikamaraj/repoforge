# strip_value: new keyword for the context (context_settings)

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

New keyword(s) on click.Context (a context_settings key) for the text options of a command: when strip_value is set, surrounding whitespace is removed before any check.

```python
import click

@click.command(context_settings={'strip_value': True})
@click.option('--token', envvar='APP_TOKEN')
@click.option('--count', type=int)
def cli(token, count):
    ...
```

Environment variables: `APP_TOKEN` for `--token`.

## Public API

- `click.Context(..., strip_value=False)`: When strip_value is set, surrounding whitespace is removed before any check.

## Rules

1. **Precedence (token_src).** `'--token'` takes its value from the first of the command line, its environment variable, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
2. **Whitespace (token_strip).** Surrounding whitespace is removed from each value of `'--token'`, whichever source it comes from, before any check listed below.

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.


## Examples

These use the example command above.

- `cli --token alpha` succeeds.
- `cli --token '  padded  '` succeeds.

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
