# Options and arguments can require their value to match a pattern

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

click.Parameter gains value_pattern=, so both click.Option and click.Argument accept it. A parameter declared with value_pattern=P rejects a value that does not match the regular expression P as a whole, whichever source the value came from (command line, environment variable, default map or default); the error quotes the value as given. Parameters without it accept any value, as before.

```python
import click

@click.command()
@click.option('--code', envvar='APP_CODE', **_default(defaults, 'code', 'abc'), value_pattern='[a-z]+')
@click.argument('ref', **_default(defaults, 'ref', 'main'))
@click.option('--note', **_default(defaults, 'note', 'x!'))
def cli(code, ref, note):
    ...
```

Environment variables: `APP_CODE` for `--code`.

## Public API

- `click.Option(..., value_pattern=None) / click.Argument(..., value_pattern=None)`: A regular expression the parameter's whole value must match. None means any value.

## Rules

1. **Precedence (c_src).** `'--code'` takes its value from the first of the command line, its environment variable, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
2. **Pattern (c_pat).** The value of `'--code'` must fully match `[a-z]+`.

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.

- **no_match_msg** (c_pat): raise `click.BadParameter` for the option (click prints `Error: Invalid value for '<option strings>': <message>`) with the message exactly:

  ```
  {value} does not match the required pattern.
  ```

  `{value}` is Python's repr() of the value exactly as received. Exit code 2.

## Examples

These use the example command above.

- `cli --code alpha` succeeds.
- `cli --code !!` fails with exit code 2; the last line of output is:

  ```
  Error: Invalid value for '--code': '!!' does not match the required pattern.
  ```

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
