# Limit how often a multiple option may be used (size_floor / max_size)

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

Options with multiple=True gain max_size and size_floor. Explicit uses (command-line occurrences, or the items of an environment variable) above max_size are a usage error; fewer than size_floor values, from any source including the default, are an invalid value.

```python
import click

@click.command()
@click.option('-p', '--path-file', multiple=True, envvar='APP_PATH_FILE', max_size=5, size_floor=4)
@click.option('--name')
def cli(path_file, name):
    ...
```

Environment variables: `APP_PATH_FILE` for `--path-file`.

## Public API

- `click.Option(..., max_size=None)`: Largest number of values the option accepts from the command line or the environment. None means no limit. `to_info_dict()` includes `"max_size"` only when it is set.
- `click.Option(..., size_floor=None)`: Smallest number of values the option must end up with, from whatever source. None means no minimum. `to_info_dict()` includes `"size_floor"` only when it is set.

## Rules

1. **Precedence (path_file_src).** `'-p' / '--path-file'` takes its value from the first of the command line, its environment variable, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
2. **Maximum (path_file_uses).** When the values of `'-p' / '--path-file'` come from the command line or its environment variable, there may be at most 5 of them. Each command-line occurrence is one value; an environment value counts as its whitespace-separated items. Values from the default map or the default are not limited.
3. **Count (path_file_min).** `'-p' / '--path-file'` must end up with at least 4 values, checked after all sources are resolved, including the default.

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.

- **too_many_msg** (path_file_uses): raise `click.UsageError` with the command's context (click prints the usage line and `Error: <message>`) with the message exactly:

  ```
  got {count} characters or items, but at most {limit} are allowed.
  ```

  `{count}` is the number of values received; `{limit}` is the limit. Exit code 2.
- **too_few_msg** (path_file_min): raise `click.BadParameter` for the option (click prints `Error: Invalid value for '<option strings>': <message>`) with the message exactly:

  ```
  got {count} characters or items, but at least {limit} are required.
  ```

  `{count}` is the number of values received; `{limit}` is the limit. Exit code 2.

## Examples

These use the example command above.

- `cli --path-file alpha` fails with exit code 2; the last line of output is:

  ```
  Error: Invalid value for '-p' / '--path-file': got 1 characters or items, but at least 4 are required.
  ```
- `cli --path-file alpha --path-file alpha --path-file alpha --path-file alpha --path-file alpha --path-file alpha` fails with exit code 2; the last line of output is:

  ```
  Error: got 6 characters or items, but at most 5 are allowed.
  ```
- `cli --path-file alpha --path-file alpha --path-file alpha` fails with exit code 2; the last line of output is:

  ```
  Error: Invalid value for '-p' / '--path-file': got 3 characters or items, but at least 4 are required.
  ```

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
