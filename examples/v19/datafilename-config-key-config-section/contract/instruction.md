# DataFileName, config_key, config_section: new parameter type

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

New API DataFileName, config_key, config_section (a NEW parameter type, used by an option): read the value from a key path of the configuration file mapping before the option's own entry; inherit the value from a parent section of the configuration file mapping; accept only file names that end with one of a fixed set of extensions.

```python
import click

@click.command()
@click.option('--text', type=click.DataFileName(), envvar='APP_TEXT', config_key='settings.text', config_section='common')
@click.option('--name')
def cli(text, name):
    ...
```

Environment variables: `APP_TEXT` for `--text`.

## Public API

- `click.DataFileName()`: A parameter type that does the following: accept only file names that end with one of a fixed set of extensions. Its metavar in help output is `DATAFILENAME`.
- `click.Option(..., config_key=None)`: A dotted key path into the configuration file mapping; the option reads its value there before its own entry.
- `click.Option(..., config_section=None)`: A parent section of the configuration file mapping; the option inherits the section's entry for its own name.

## Rules

1. **Precedence (text_src).** `'--text'` takes its value from the first of the command line, its environment variable, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
2. **Precedence (name_src).** `'--name'` takes its value from the first of the command line, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
3. **File extension (text_extensions).** The value of `'--text'` must end with one of `.json`, `.yaml` (ASCII letters compared case-insensitively), checked after any transform described above. A value that is only the extension itself (such as `.json`) is accepted.
4. **Configuration (text_config).** When `'--text'` gets no value from the command line or its environment variable, it is looked up in the context's default map at the key path `settings` → `text` (`config_key="settings.text"`: the dotted keys of nested mappings); if that entry is missing, in the parent section `common` under the option's own key `text` (`config_section="common"`); if that is missing too, the default map's own `text` entry is used as before, then the declared default. An entry is missing when a key along the way is absent or its value is not a mapping (that is never an error). A value found this way counts as coming from the default map (`DEFAULT_MAP`) and goes through every check of the option like any other value.

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.

- **text_extensions_msg** (text_extensions): raise `click.BadParameter` for the option (click prints `Error: Invalid value for '<option strings>': <message>`) with the message exactly:

  ```
  {value} does not end with one of {choices}.
  ```

  `{value}` is Python's repr() of the value exactly as received; `{choices}` is the allowed values joined by ', '. Exit code 2.

## Examples

These use the example command above.

- `cli --text notes.json` succeeds.
- `cli --name alpha` succeeds.
- `cli --text notes.jsonx` fails with exit code 2; the last line of output is:

  ```
  Error: Invalid value for '--text': 'notes.jsonx' does not end with one of .json, .yaml.
  ```
- `cli` with `default_map={'settings': {'text': 'notes.json'}}` succeeds.

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
