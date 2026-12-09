# LowercasedEnvListDataFileName: new parameter type

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

New API LowercasedEnvListDataFileName (a NEW parameter type, used by a repeatable option): split the environment variable's text into several values at a comma; lower-case the value before any check; accept only file names that end with one of a fixed set of extensions.

```python
import click

@click.command()
@click.option('--text', type=click.LowercasedEnvListDataFileName(), multiple=True, envvar='APP_TEXT')
@click.option('--name')
def cli(text, name):
    ...
```

Environment variables: `APP_TEXT` for `--text`.

## Public API

- `click.LowercasedEnvListDataFileName()`: A parameter type that does the following: split the environment variable's text into several values at a comma; lower-case the value before any check; accept only file names that end with one of a fixed set of extensions. Its metavar in help output is `LOWERCASEDENVLISTDATAFILENAME`.

## Rules

1. **Precedence (text_src).** `'--text'` takes its value from the first of the command line, its environment variable, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
2. **Precedence (name_src).** `'--name'` takes its value from the first of the command line, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
3. **Environment list (text_split_env).** When `'--text'` takes its value from its environment variable, the text is split on `,`, surrounding whitespace is removed from each item, and empty items are dropped. Each item is then one value.
4. **Lower case (text_lower).** Each value of `'--text'` is lower-cased, whichever source it comes from, before any check listed below.
5. **File extension (text_extensions).** The value of `'--text'` must end with one of `.json`, `.yaml` (ASCII letters compared case-insensitively), checked after any transform described above. A value that is only the extension itself (such as `.json`) is accepted.

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.

- **text_split_env_msg** (text_split_env): raise `click.BadParameter` for the option (click prints `Error: Invalid value for '<option strings>': <message>`) with the message exactly:

  ```
  {value} is not a valid list.
  ```

  `{value}` is Python's repr() of the value exactly as received. Exit code 2.
- **text_extensions_msg** (text_extensions): raise `click.BadParameter` for the option (click prints `Error: Invalid value for '<option strings>': <message>`) with the message exactly:

  ```
  {value} does not end with one of {choices}.
  ```

  `{value}` is Python's repr() of the value exactly as received; `{choices}` is the allowed values joined by ', '. Exit code 2.

## Examples

These use the example command above.

- `cli --text notes.json` succeeds.
- `cli --name alpha` succeeds.
- `cli` with environment `APP_TEXT=notes.json,report.json` succeeds.
- `cli --text MiXeD` fails with exit code 2; the last line of output is:

  ```
  Error: Invalid value for '--text': 'MiXeD' does not end with one of .json, .yaml.
  ```
- `cli --text notes.jsonx` fails with exit code 2; the last line of output is:

  ```
  Error: Invalid value for '--text': 'notes.jsonx' does not end with one of .json, .yaml.
  ```

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
