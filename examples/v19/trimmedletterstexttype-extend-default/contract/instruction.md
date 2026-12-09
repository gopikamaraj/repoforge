# TrimmedLettersTextType, extend_default: new parameter type

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

New API TrimmedLettersTextType, extend_default (a NEW parameter type, used by a repeatable option): remove surrounding whitespace before any check; reject a value that does not fully match a pattern; add values given on the command line, in the environment or in the configuration to the option's default instead of replacing it.

```python
import click

@click.command()
@click.option('--text', type=click.TrimmedLettersTextType(), multiple=True, envvar='APP_TEXT', **_default(defaults, 'text', ('alpha', 'beta')), extend_default=True)
@click.option('--name')
def cli(text, name):
    ...
```

Environment variables: `APP_TEXT` for `--text`.

## Public API

- `click.TrimmedLettersTextType()`: A parameter type that does the following: remove surrounding whitespace before any check; reject a value that does not fully match a pattern; add values given on the command line, in the environment or in the configuration to the option's default instead of replacing it. Its metavar in help output is `TRIMMEDLETTERSTEXTTYPE`.
- `click.Option(..., extend_default=False)`: When true, values given on the command line, in the environment or in the configuration are added after the items of the default instead of replacing them.

## Rules

1. **Precedence (text_src).** `'--text'` takes its value from the first of the command line, its environment variable, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
2. **Precedence (name_src).** `'--name'` takes its value from the first of the command line, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
3. **Whitespace (text_strip).** Surrounding whitespace is removed from each value of `'--text'`, whichever source it comes from, before any check listed below.
4. **Pattern (text_pattern).** The value of `'--text'` must fully match `[a-z]+`.
5. **Default as starting value (text_default_extend).** When the option keyword `extend_default` is true, values of `'--text'` given from the command line, the environment or the configuration are added after the items of the option's default, in order, instead of replacing them; the reported source is the source of the given values. With no value given, the value is the default, unchanged. Without the keyword, behaviour is unchanged.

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
- `cli --text '  padded  '` succeeds.
- `cli --text !!` fails with exit code 2; the last line of output is:

  ```
  Error: Invalid value for '--text': '!!' does not match the required pattern.
  ```
- `cli` succeeds.

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
