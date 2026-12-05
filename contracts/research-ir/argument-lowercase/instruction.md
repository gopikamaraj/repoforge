# Arguments can lower-case their value

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

click.Argument gains force_lower=. An argument declared with force_lower=True receives its value lower-cased, whether it came from the command line, the argument's environment variable, the default map or its default. Other arguments and options keep their values as given.

```python
import click

@click.command()
@click.argument('color', envvar='APP_COLOR', **_default(defaults, 'color', 'Blue'), force_lower=True)
@click.argument('shape', **_default(defaults, 'shape', 'Square'))
@click.option('--label', **_default(defaults, 'label', 'Big'))
def cli(color, shape, label):
    ...
```

Environment variables: `APP_COLOR` for `COLOR`.

## Public API

- `click.Argument(..., force_lower=False)`: Lower-case the argument's string value, from every source.

## Rules

1. **Precedence (c_src).** `'COLOR'` takes its value from the first of the command line, its environment variable, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.


## Examples

These use the example command above.

- `cli alpha` succeeds.
- `cli MiXeD` succeeds.

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
