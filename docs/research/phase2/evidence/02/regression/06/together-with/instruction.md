# Add options that must be used together to click (together_with)

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

An option can name other options of the same command that must be supplied together with it. If some but not all options of such a group are supplied explicitly (command line or environment), the command fails with a usage error naming one option that was given and one that is missing.

```python
import click

@click.command()
@click.option('-u', '--user', envvar='APP_USER', together_with=['password'])
@click.option('--password', envvar='APP_PASSWORD')
@click.option('--host', envvar='APP_HOST', together_with=['port'])
@click.option('--port')
def cli(user, password, host, port):
    ...
```

Environment variables: `APP_USER` for `--user`, `APP_PASSWORD` for `--password`, `APP_HOST` for `--host`.

## Public API

- `click.Option(..., together_with=None)`: Names of other options of the same command (the Python identifiers stored in ctx.params) that must be supplied together with this one. A single string is one name; None or an empty sequence means none. The option and the names form one group. `to_info_dict()` includes `"together_with"` only when it is set.

## Rules

1. **Together (login_pair).** The options `'-u' / '--user'`, `'--password'` form a group: if any of them is supplied explicitly (from the command line or its environment variable), all of them must be. Default and default-map values do not count as supplied. Declaring the group on one of its options is enough.
2. **Together (address_pair).** The options `'--host'`, `'--port'` form a group: if any of them is supplied explicitly (from the command line or its environment variable), all of them must be. Default and default-map values do not count as supplied. Declaring the group on one of its options is enough.

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.

- **missing_msg** (login_pair, address_pair): raise `click.UsageError` with the command's context (click prints the usage line and `Error: <message>`) with the message exactly:

  ```
  Option {given} cannot be used without option {missing}.
  ```

  `{given}` is the earliest-declared option of the group that was supplied, written as its option strings in single quotes joined by ' / '; `{missing}` is the earliest-declared option of the group that was not supplied, written the same way. Exit code 2.

## Examples

These use the example command above.

- `cli --user alpha` fails with exit code 2; the last line of output is:

  ```
  Error: Option '-u' / '--user' cannot be used without option '--password'.
  ```
- `cli --host alpha` fails with exit code 2; the last line of output is:

  ```
  Error: Option '--host' cannot be used without option '--port'.
  ```

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
