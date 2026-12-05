# Hostname: new parameter type

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

New API Hostname (a NEW parameter type, used by a repeatable option): split the environment variable's text into several values at a comma.

```python
import click

@click.command()
@click.option('--spec', type=click.Hostname(), multiple=True, envvar='APP_SPEC')
@click.option('--name')
def cli(spec, name):
    ...
```

Environment variables: `APP_SPEC` for `--spec`.

## Public API

- `click.Hostname()`: A parameter type that does the following: split the environment variable's text into several values at a comma. Its metavar in help output is `HOSTNAME`.

## Rules

1. **Precedence (spec_src).** `'--spec'` takes its value from the first of the command line, its environment variable, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
2. **Precedence (name_src).** `'--name'` takes its value from the first of the command line, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
3. **Environment list (spec_split_env).** When `'--spec'` takes its value from its environment variable, the text is split on `,`, surrounding whitespace is removed from each item, and empty items are dropped. Each item is then one value.

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.

- **spec_split_env_msg** (spec_split_env): raise `click.BadParameter` for the option (click prints `Error: Invalid value for '<option strings>': <message>`) with the message exactly:

  ```
  {value} is not a valid list.
  ```

  `{value}` is Python's repr() of the value exactly as received. Exit code 2.

## Examples

These use the example command above.

- `cli --spec alpha` succeeds.
- `cli --name alpha` succeeds.
- `cli` with environment `APP_SPEC=alpha,beta` succeeds.

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
