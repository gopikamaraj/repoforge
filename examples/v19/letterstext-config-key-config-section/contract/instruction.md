# LettersText, config_key, config_section: new parameter type

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

New API LettersText, config_key, config_section (a NEW parameter type, used by an option): reject a value that does not fully match a pattern; read the value from a key path of the configuration file mapping before the option's own entry; inherit the value from a parent section of the configuration file mapping.

```python
import click

@click.command()
@click.option('--text', type=click.LettersText(), envvar='APP_TEXT', config_key='settings.text', config_section='common')
@click.option('--name')
def cli(text, name):
    ...
```

Environment variables: `APP_TEXT` for `--text`.

## Public API

- `click.LettersText()`: A parameter type that does the following: reject a value that does not fully match a pattern. Its metavar in help output is `LETTERSTEXT`.
- `click.Option(..., config_key=None)`: A dotted key path into the configuration file mapping; the option reads its value there before its own entry.
- `click.Option(..., config_section=None)`: A parent section of the configuration file mapping; the option inherits the section's entry for its own name.

## Rules

1. **Precedence (text_src).** `'--text'` takes its value from the first of the command line, its environment variable, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
2. **Precedence (name_src).** `'--name'` takes its value from the first of the command line, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
3. **Pattern (text_pattern).** The value of `'--text'` must fully match `[a-z]+`.
4. **Configuration (text_config).** When `'--text'` gets no value from the command line or its environment variable, it is looked up in the context's default map at the key path `settings` → `text` (`config_key="settings.text"`: the dotted keys of nested mappings); if that entry is missing, in the parent section `common` under the option's own key `text` (`config_section="common"`); if that is missing too, the default map's own `text` entry is used as before, then the declared default. An entry is missing when a key along the way is absent or its value is not a mapping (that is never an error). A value found this way counts as coming from the default map (`DEFAULT_MAP`) and goes through every check of the option like any other value.

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.

- **text_pattern_msg** (text_pattern): raise `click.BadParameter` for the option (click prints `Error: Invalid value for '<option strings>': <message>`) with the message exactly:

  ```
  {value} does not match the required pattern.
  ```

  `{value}` is Python's repr() of the value exactly as received. Exit code 2.

## Examples

These use the example command above.

- `cli --text alpha` succeeds.
- `cli --name alpha` succeeds.
- `cli --text !!` fails with exit code 2; the last line of output is:

  ```
  Error: Invalid value for '--text': '!!' does not match the required pattern.
  ```
- `cli` with `default_map={'settings': {'text': 'alpha'}}` succeeds.

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
