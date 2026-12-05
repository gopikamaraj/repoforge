# Port: new parameter type

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

New API Port (a NEW parameter type, used by an argument): lower-case the value before any check.

```python
import click

@click.command()
@click.argument('spec', type=click.Port())
@click.option('--name')
def cli(spec, name):
    ...
```

## Public API

- `click.Port()`: A parameter type that does the following: lower-case the value before any check. Its metavar in help output is `PORT`.

## Rules

1. **Precedence (spec_src).** `'SPEC'` takes its value from the first of the command line, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
2. **Precedence (name_src).** `'--name'` takes its value from the first of the command line, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.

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
