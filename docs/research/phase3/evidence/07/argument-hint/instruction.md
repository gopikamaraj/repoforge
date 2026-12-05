# Arguments can carry a short hint shown in their help record

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

click.Argument gains hint=. An argument with help and a hint shows "[hint: <text>]" after its help text in its help record.

```python
import click

@click.command()
@click.argument('src', help='Source file.', hint='a path or -')
@click.argument('dst', help='Destination.')
def cli(src, dst):
    ...
```

## Public API

- `click.Argument(..., hint=None)`: A short usage hint shown after the argument's help as '[hint: <text>]'.

## Rules

1. **Help (help_hint).** In the help record of every option (`get_help_record(ctx)`), when `hint` is set, the bracketed extra list ends with `hint: {value}` (`{value}` is the value of `hint`). Items are joined by `; ` inside `[...]`, after two spaces when there is help text.

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.


## Examples

These use the example command above.


## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
