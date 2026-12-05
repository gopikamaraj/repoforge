# String options can strip surrounding whitespace and require a minimum length

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

click.Option gains strip_whitespace= and min_length=. An option declared with strip_whitespace=True removes leading and trailing whitespace from its value, whichever source it came from (command line, environment variable, default map or default). An option declared with min_length=N rejects a value shorter than N characters, and the length is measured after stripping.

```python
import click

@click.command()
@click.option('-u', '--user', envvar='APP_USER', **_default(defaults, 'user', '  guest  '), strip_whitespace=True, min_length=3)
@click.option('--tag', **_default(defaults, 'tag', ' x '))
def cli(user, tag):
    ...
```

Environment variables: `APP_USER` for `--user`.

## Public API

- `click.Option(..., strip_whitespace=False)`: Remove leading and trailing whitespace from the option's string value, from every source.
- `click.Option(..., min_length=None)`: The fewest characters the option's string value may have (after stripping). None means no minimum.

## Rules

1. **Precedence (u_src).** `'-u' / '--user'` takes its value from the first of the command line, its environment variable, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
2. **Count (u_len).** `'-u' / '--user'` must end up with at least 3 values, checked after all sources are resolved, including the default.

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.

- **too_short_msg** (u_len): raise `click.BadParameter` for the option (click prints `Error: Invalid value for '<option strings>': <message>`) with the message exactly:

  ```
  '{value}' is shorter than {limit} characters.
  ```

  `{value}` is the value; `{limit}` is the limit. Exit code 2.

## Examples

These use the example command above.

- `cli --user alpha` succeeds.
- `cli --user '  padded  '` succeeds.
- `cli --user ab` fails with exit code 2; the last line of output is:

  ```
  Error: Invalid value for '-u' / '--user': 'ab' is shorter than 3 characters.
  ```

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
