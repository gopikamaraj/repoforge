# Add all-or-none option groups to click commands (all_or_none)

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

A command can declare groups of its options that must be used all together or not at all. If some but not all options of a group are supplied explicitly (command line or environment), the command fails with a usage error naming one missing option and one given option.

```python
import click

@click.command(all_or_none=[['cert', 'key'], ['proxy_host', 'proxy_port', 'proxy_user']])
@click.option('-v', '--verbose', is_flag=True)
@click.option('--cert', envvar='APP_CERT')
@click.option('--key', envvar='APP_KEY')
@click.option('--proxy-host', envvar='APP_PROXY_HOST')
@click.option('--proxy-port')
@click.option('--proxy-user')
def cli(verbose, cert, key, proxy_host, proxy_port, proxy_user):
    ...
```

Environment variables: `APP_CERT` for `--cert`, `APP_KEY` for `--key`, `APP_PROXY_HOST` for `--proxy-host`.

## Public API

- `click.Command(..., all_or_none=None)`: A sequence of groups; each group is a sequence of option names (the Python identifiers stored in ctx.params) of this command. A group given as a single string is a group of one. None or an empty sequence means no groups. Also accepted by the @click.command(...) decorator.

## Rules

1. **Together (tls_group).** The options `'--cert'`, `'--key'` form a group: if any of them is supplied explicitly (from the command line or its environment variable), all of them must be. Default and default-map values do not count as supplied.
2. **Together (proxy_group).** The options `'--proxy-host'`, `'--proxy-port'`, `'--proxy-user'` form a group: if any of them is supplied explicitly (from the command line or its environment variable), all of them must be. Default and default-map values do not count as supplied.

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.

- **group_msg** (tls_group, proxy_group): raise `click.UsageError` with the command's context (click prints the usage line and `Error: <message>`) with the message exactly:

  ```
  Option {missing} is required when option {given} is used.
  ```

  `{missing}` is the earliest-declared option of the group that was not supplied, written the same way; `{given}` is the earliest-declared option of the group that was supplied, written as its option strings in single quotes joined by ' / '. Exit code 2.

## Examples

These use the example command above.

- `cli --cert alpha` fails with exit code 2; the last line of output is:

  ```
  Error: Option '--key' is required when option '--cert' is used.
  ```
- `cli --proxy-host alpha` fails with exit code 2; the last line of output is:

  ```
  Error: Option '--proxy-port' is required when option '--proxy-host' is used.
  ```

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
