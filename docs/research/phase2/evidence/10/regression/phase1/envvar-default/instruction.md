# A flag's environment variable can act as its default

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

Option gains envvar_default=. For a flag with envvar_default=True the environment variable supplies the default: the command line and the default map win over it, any non-empty value activates the flag, and the help record ends with 'default from <ENVVAR>'.

```python
import click

@click.command()
@click.option('--color', is_flag=True, flag_value='always', help='Colour output.', envvar='APP_COLOR', envvar_default=True)
@click.option('--pager', is_flag=True, envvar='APP_PAGER', envvar_default=True)
@click.option('--fast', is_flag=True, help='Go fast.', envvar='APP_FAST')
def cli(color, pager, fast):
    ...
```

Environment variables: `APP_COLOR` for `--color`, `APP_PAGER` for `--pager`, `APP_FAST` for `--fast`.

## Public API

- `click.Option(..., envvar_default=False)`: When True on a flag, its environment variable supplies the default (below the command line and the default map) and activates the flag by presence.

## Rules

1. **Precedence (color_src).** `'--color'` takes its value from the first of the command line, the default map, its environment variable, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
2. **Environment activation (color_act).** When `'--color'` reads its environment variable `APP_COLOR`, any non-empty value activates it: the option takes its flag value `'always'`, whatever the text is ("0" and "false" included). An empty or unset variable gives no value.
3. **Precedence (pager_src).** `'--pager'` takes its value from the first of the command line, the default map, its environment variable, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
4. **Environment activation (pager_act).** When `'--pager'` reads its environment variable `APP_PAGER`, any non-empty value activates it: the option takes the value it has when given, whatever the text is ("0" and "false" included). An empty or unset variable gives no value.
5. **Precedence (fast_src).** `'--fast'` takes its value from the first of the command line, its environment variable, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
6. **Help (help_env_default).** In the help record of `'--color'`, `'--pager'`, `'--fast'` (`get_help_record(ctx)`), when `envvar` is set and `envvar_default` is set, the bracketed extra list ends with `default from {value}` (`{value}` is the value of `envvar`). Items are joined by `; ` inside `[...]`, after two spaces when there is help text.

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.


## Examples

These use the example command above.

- `cli --color` succeeds.
- `cli` with environment `APP_COLOR=0` succeeds.
- `cli --pager` succeeds.
- `cli` with environment `APP_PAGER=0` succeeds.
- `cli --fast` succeeds.

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
