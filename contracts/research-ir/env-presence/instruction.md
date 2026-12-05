# Flags can be activated by the mere presence of their envvar

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

Option gains env_presence=. For a flag with env_presence=True, any non-empty value of its environment variable activates the flag (it takes its flag value), instead of being read as a boolean word. The command line still wins over the environment. Declaring env_presence=True on an option without an envvar raises TypeError.

```python
import click

@click.command()
@click.option('--upper', is_flag=True, flag_value='upper', envvar='APP_UPPER', env_presence=True)
@click.option('--shout', is_flag=True, envvar='APP_SHOUT', env_presence=True)
@click.option('--quiet', is_flag=True, envvar='APP_QUIET')
def cli(upper, shout, quiet):
    ...
```

Environment variables: `APP_UPPER` for `--upper`, `APP_SHOUT` for `--shout`, `APP_QUIET` for `--quiet`.

## Public API

- `click.Option(..., env_presence=False)`: When True and the option is a flag, any non-empty value of its environment variable activates it.

## Rules

1. **Precedence (upper_src).** `'--upper'` takes its value from the first of the command line, its environment variable, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
2. **Precedence (shout_src).** `'--shout'` takes its value from the first of the command line, its environment variable, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
3. **Precedence (quiet_src).** `'--quiet'` takes its value from the first of the command line, its environment variable, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
4. **Environment activation (upper_act).** When `'--upper'` reads its environment variable `APP_UPPER`, any non-empty value activates it: the option takes its flag value `'upper'`, whatever the text is ("0" and "false" included). An empty or unset variable gives no value.
5. **Environment activation (shout_act).** When `'--shout'` reads its environment variable `APP_SHOUT`, any non-empty value activates it: the option takes the value it has when given, whatever the text is ("0" and "false" included). An empty or unset variable gives no value.
6. **Declaration (presence_needs_envvar).** Constructing an option where `env_presence` is `True` and `envvar` is not given raises `TypeError` with the message `'env_presence' requires 'envvar' to be set.` (placeholders: `{name}` is the first option string, `{attr_<name>}` the attribute's value). No command needs to run.

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.


## Examples

These use the example command above.

- `cli --upper` succeeds.
- `cli --shout` succeeds.
- `cli --quiet` succeeds.
- `cli` with environment `APP_UPPER=1` succeeds.
- `cli` with environment `APP_SHOUT=1` succeeds.

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
