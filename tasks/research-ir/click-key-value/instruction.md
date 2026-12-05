# Add a click.KeyValue parameter type (NAME=VALUE pairs, comma-separated in the environment)

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

A parameter type that turns NAME=VALUE text into a (name, value) tuple. In an environment variable, several pairs are separated by commas. Command-line values replace environment values entirely, and the command can see which source supplied the pairs.

```python
import click

@click.command()
@click.option('-D', '--define', type=click.KeyValue(), multiple=True, envvar='APP_DEFINE')
def cli(define):
    ...
```

Environment variables: `APP_DEFINE` for `--define`.

## Public API

- `click.KeyValue()`: A click.ParamType named "key_value" that converts NAME=VALUE text into a (name, value) tuple of strings. Its metavar in help output is `NAME=VALUE`.

## Rules

1. **Precedence (def_src).** `'-D' / '--define'` takes its value from the first of the command line, its environment variable, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
2. **Environment list (def_split).** When `'-D' / '--define'` takes its value from its environment variable, the text is split on `,`, surrounding whitespace is removed from each item, and empty items are dropped. Each item is then one value.
3. **Pair (def_pair).** Each value of `'-D' / '--define'` is `NAME=VALUE` (leading and trailing whitespace is removed first). It is split at the first `=`; NAME must fully match `[A-Za-z_][A-Za-z0-9_]*`; VALUE is any text, possibly empty. The result is the tuple `(NAME, VALUE)` of strings.
4. **Source (def_state).** `click.Context.get_parameter_source` keeps reporting which source supplied `define` (COMMANDLINE, ENVIRONMENT, DEFAULT_MAP or DEFAULT).

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.

- **pair_msg** (def_split, def_pair): raise `click.BadParameter` for the option (click prints `Error: Invalid value for '<option strings>': <message>`) with the message exactly:

  ```
  {value} is not a valid NAME=VALUE pair.
  ```

  `{value}` is Python's repr() of the value exactly as received. Exit code 2.

## Examples

These use the example command above.

- `cli --define alpha=1` succeeds.
- `cli` with environment `APP_DEFINE=alpha=1,beta=two` succeeds.
- `cli --define novalue` fails with exit code 2; the last line of output is:

  ```
  Error: Invalid value for '-D' / '--define': 'novalue' is not a valid NAME=VALUE pair.
  ```
- `cli` with `default_map={'define': ['alpha=1']}` succeeds.

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
