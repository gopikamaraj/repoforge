# Limit how often a multiple option may be used (min_uses / max_uses)

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

Options with multiple=True gain max_uses and min_uses. Explicit uses (command-line occurrences, or the items of an environment variable) above max_uses are a usage error; fewer than min_uses values, from any source including the default, are an invalid value.

```python
import click

@click.command()
@click.option('-t', '--tag', multiple=True, envvar='APP_TAGS', max_uses=3, min_uses=2)
@click.option('--name')
def cli(tag, name):
    ...
```

Environment variables: `APP_TAGS` for `--tag`.

## Public API

- `click.Option(..., max_uses=None)`: Largest number of values the option accepts from the command line or the environment. None means no limit. `to_info_dict()` includes `"max_uses"` only when it is set.
- `click.Option(..., min_uses=None)`: Smallest number of values the option must end up with, from whatever source. None means no minimum. `to_info_dict()` includes `"min_uses"` only when it is set.

## Rules

1. **Precedence (tag_src).** `'-t' / '--tag'` takes its value from the first of the command line, its environment variable, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
2. **Maximum (tag_uses).** When the values of `'-t' / '--tag'` come from the command line or its environment variable, there may be at most 3 of them. Each command-line occurrence is one value; an environment value counts as its whitespace-separated items. Values from the default map or the default are not limited.
3. **Count (tag_min).** `'-t' / '--tag'` must end up with at least 2 values, checked after all sources are resolved, including the default.

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.

- **too_many_msg** (tag_uses): raise `click.UsageError` with the command's context (click prints the usage line and `Error: <message>`) with the message exactly:

  ```
  Option {option} was used {count} times; at most {limit} are allowed.
  ```

  `{option}` is the option's strings, each in single quotes, joined by ' / '; `{count}` is the number of values received; `{limit}` is the limit. Exit code 2.
- **too_few_msg** (tag_min): raise `click.BadParameter` for the option (click prints `Error: Invalid value for '<option strings>': <message>`) with the message exactly:

  ```
  got {count} values, but at least {limit} are required.
  ```

  `{count}` is the number of values received; `{limit}` is the limit. Exit code 2.

## Examples

These use the example command above.

- `cli --tag alpha` fails with exit code 2; the last line of output is:

  ```
  Error: Invalid value for '-t' / '--tag': got 1 values, but at least 2 are required.
  ```
- `cli --tag alpha --tag alpha --tag alpha --tag alpha` fails with exit code 2; the last line of output is:

  ```
  Error: Option '-t' / '--tag' was used 4 times; at most 3 are allowed.
  ```

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
