# Arguments can show their environment variable in help

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

click.Argument gains show_envvar=. An argument with help, an envvar and show_envvar=True shows "[env var: NAME]" after its help text in its help record.

```python
import click

@click.command()
@click.argument('target', help='Target host.', envvar='APP_TARGET', show_envvar=True)
@click.argument('port', type=int, help='Port.', envvar='APP_PORT')
def cli(target, port):
    ...
```

Environment variables: `APP_TARGET` for `TARGET`, `APP_PORT` for `PORT`.

## Public API

- `click.Argument(..., show_envvar=False)`: Show the argument's environment variable in its help record as '[env var: NAME]'.

## Rules


## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.


## Examples

These use the example command above.


## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
