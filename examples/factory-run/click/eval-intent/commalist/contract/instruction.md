# CommaList: new parameter type

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

New API CommaList (a NEW parameter type, used by an option): remove surrounding whitespace before any check.

```python
import click

@click.command()
@click.option('--spec', type=click.CommaList(), envvar='APP_SPEC')
@click.option('--name')
def cli(spec, name):
    ...
```

Environment variables: `APP_SPEC` for `--spec`.

## Public API

- `click.CommaList()`: A parameter type that does the following: remove surrounding whitespace before any check. Its metavar in help output is `COMMALIST`.

## Rules

1. **Precedence (spec_src).** `'--spec'` takes its value from the first of the command line, its environment variable, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
2. **Precedence (name_src).** `'--name'` takes its value from the first of the command line, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.


## Examples

These use the example command above.

- `cli --spec alpha` succeeds.
- `cli --name alpha` succeeds.
- `cli --spec '  padded  '` succeeds.

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
