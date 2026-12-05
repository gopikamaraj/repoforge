# Options can show an example value in their help

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

Option gains example=. When it is set, the option's help record (get_help_record) ends its bracketed extra list with 'e.g. <example>', after the env var and default items.

```python
import click

@click.command()
@click.option('-t', '--timeout', type=int, help='Seconds to wait.', show_default=True, **_default(defaults, 'timeout', 30), example='90')
@click.option('--user', example='alice')
@click.option('--mode', type=click.Choice(['fast', 'slow']), help='Mode.', show_envvar=True, envvar='APP_MODE', example='fast')
@click.option('--plain', help='No example.')
def cli(timeout, user, mode, plain):
    ...
```

Environment variables: `APP_MODE` for `--mode`.

## Public API

- `click.Option(..., example=None)`: An example value shown at the end of the option's help, as 'e.g. <example>'.

## Rules

1. **Precedence (timeout_src).** `'-t' / '--timeout'` takes its value from the first of the command line, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
2. **Precedence (user_src).** `'--user'` takes its value from the first of the command line, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
3. **Precedence (mode_src).** `'--mode'` takes its value from the first of the command line, its environment variable, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
4. **Precedence (plain_src).** `'--plain'` takes its value from the first of the command line, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
5. **Help (help_example).** In the help record of `'-t' / '--timeout'`, `'--user'`, `'--mode'`, `'--plain'` (`get_help_record(ctx)`), when `example` is set, the bracketed extra list ends with `e.g. {value}` (`{value}` is the value of `example`). Items are joined by `; ` inside `[...]`, after two spaces when there is help text.
6. **Choice (mode_choice).** The value of `'--mode'` must be one of fast, slow.

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.

- **bad_mode** (mode_choice): raise `click.BadParameter` for the option (click prints `Error: Invalid value for '<option strings>': <message>`) with the message exactly:

  ```
  {value} is not one of {choices}.
  ```

  `{value}` is Python's repr() of the value exactly as received; `{choices}` is the allowed values, each in single quotes, joined by ', '. Exit code 2.

## Examples

These use the example command above.

- `cli --timeout 1` succeeds.
- `cli --user alpha` succeeds.
- `cli --mode fast` succeeds.
- `cli --plain alpha` succeeds.
- `cli --mode zz-outsider` fails with exit code 2; the last line of output is:

  ```
  Error: Invalid value for '--mode' (env var: 'APP_MODE'): 'zz-outsider' is not one of 'fast', 'slow'.
  ```

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
