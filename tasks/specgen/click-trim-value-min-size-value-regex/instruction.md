# trim_value, min_size, value_regex: new keywords for the Path type

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

New keyword(s) on click.Path for an option of the path type: when trim_value is set, surrounding whitespace is removed before any check; a value shorter than min_size (characters, or items for a repeated parameter) is rejected; a value that does not fully match the regular expression value_regex is rejected.

```python
import click

@click.command()
@click.option('--token', type=click.Path(trim_value=True, min_size=3, value_regex='[a-z0-9]+'), envvar='APP_TOKEN')
@click.option('--name')
def cli(token, name):
    ...
```

Environment variables: `APP_TOKEN` for `--token`.

## Public API

- `click.Path(..., trim_value=False)`: When trim_value is set, surrounding whitespace is removed before any check.
- `click.Path(..., min_size=None)`: A value shorter than min_size (characters, or items for a repeated parameter) is rejected.
- `click.Path(..., value_regex=None)`: A value that does not fully match the regular expression value_regex is rejected.

## Rules

1. **Precedence (token_src).** `'--token'` takes its value from the first of the command line, its environment variable, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
2. **Whitespace (token_strip).** Surrounding whitespace is removed from each value of `'--token'`, whichever source it comes from, before any check listed below.
3. **Length (token_length_min).** The value of `'--token'` must have at least 3 characters, measured after any transform described above, checked after all sources are resolved, including the default.
4. **Pattern (token_pattern).** The value of `'--token'` must fully match `[a-z0-9]+`.

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.

- **token_length_min_msg** (token_length_min): raise `click.BadParameter` for the option (click prints `Error: Invalid value for '<option strings>': <message>`) with the message exactly:

  ```
  got {count} characters or items, but at least {limit} are required.
  ```

  `{count}` is the number of characters in the value; `{limit}` is the limit. Exit code 2.
- **token_pattern_msg** (token_pattern): raise `click.BadParameter` for the option (click prints `Error: Invalid value for '<option strings>': <message>`) with the message exactly:

  ```
  the value does not match the required pattern.
  ```

   Exit code 2.

## Examples

These use the example command above.

- `cli --token alpha` succeeds.
- `cli --token '  padded  '` succeeds.
- `cli --token ab` fails with exit code 2; the last line of output is:

  ```
  Error: Invalid value for '--token': got 2 characters or items, but at least 3 are required.
  ```
- `cli --token !!!` fails with exit code 2; the last line of output is:

  ```
  Error: Invalid value for '--token': the value does not match the required pattern.
  ```

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
