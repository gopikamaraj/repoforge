# Ratio: new parameter type

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

New API Ratio (a NEW parameter type, used by a repeatable option): parse NAME=VALUE text into a pair.

```python
import click

@click.command()
@click.option('--spec', type=click.Ratio(), multiple=True, envvar='APP_SPEC')
@click.option('--name')
def cli(spec, name):
    ...
```

Environment variables: `APP_SPEC` for `--spec`.

## Public API

- `click.Ratio()`: A parameter type that does the following: parse NAME=VALUE text into a pair. Its metavar in help output is `RATIO`.

## Rules

1. **Precedence (spec_src).** `'--spec'` takes its value from the first of the command line, its environment variable, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
2. **Precedence (name_src).** `'--name'` takes its value from the first of the command line, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
3. **Pair (spec_key_value).** Each value of `'--spec'` is `NAME=VALUE` (leading and trailing whitespace is removed first). It is split at the first `=`; NAME must fully match `[A-Za-z_][A-Za-z0-9_]*`; VALUE is any text, possibly empty. The result is the tuple `(NAME, VALUE)` of strings.

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.

- **spec_key_value_msg** (spec_key_value): raise `click.BadParameter` for the option (click prints `Error: Invalid value for '<option strings>': <message>`) with the message exactly:

  ```
  {value} is not a valid NAME=VALUE pair.
  ```

  `{value}` is Python's repr() of the value exactly as received. Exit code 2.

## Examples

These use the example command above.

- `cli --spec alpha=1` succeeds.
- `cli --name alpha` succeeds.
- `cli --spec novalue` fails with exit code 2; the last line of output is:

  ```
  Error: Invalid value for '--spec': 'novalue' is not a valid NAME=VALUE pair.
  ```

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
