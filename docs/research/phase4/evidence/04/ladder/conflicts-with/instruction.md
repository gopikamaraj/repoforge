# Add mutually exclusive options to click (conflicts_with)

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

Options can declare other options of the same command they must not be combined with. Two conflicting options are a usage error only when both were supplied explicitly (command line or environment).

```python
import click

@click.command()
@click.option('--json', 'json_', is_flag=True, envvar='APP_JSON', conflicts_with=['yaml'])
@click.option('--yaml', is_flag=True, envvar='APP_YAML')
@click.option('-o', '--output', envvar='APP_OUTPUT', conflicts_with=['yaml'])
def cli(json_, yaml, output):
    ...
```

Environment variables: `APP_JSON` for `--json`, `APP_YAML` for `--yaml`, `APP_OUTPUT` for `--output`.

## Public API

- `click.Option(..., conflicts_with=None)`: Names of other options of the same command (the Python identifiers stored in ctx.params) that cannot be supplied together with this one. A single string is one name; None or an empty sequence means no conflicts. `to_info_dict()` includes `"conflicts_with"` only when it is set.

## Rules

1. **Precedence (json_src).** `'--json'` takes its value from the first of the command line, its environment variable, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
2. **Precedence (yaml_src).** `'--yaml'` takes its value from the first of the command line, its environment variable, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
3. **Precedence (out_src).** `'-o' / '--output'` takes its value from the first of the command line, its environment variable, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
4. **Conflict (json_vs_yaml).** `'--json'` and `'--yaml'` must not both be supplied explicitly. A value counts as explicit when it comes from the command line or its environment variable; defaults and default-map values never count. Declaring the conflict on either option is enough, and the order the user types them in does not matter.
5. **Conflict (yaml_vs_output).** `'-o' / '--output'` and `'--yaml'` must not both be supplied explicitly. A value counts as explicit when it comes from the command line or its environment variable; defaults and default-map values never count. Declaring the conflict on either option is enough, and the order the user types them in does not matter.

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.

- **conflict_msg** (json_vs_yaml, yaml_vs_output): raise `click.UsageError` with the command's context (click prints the usage line and `Error: <message>`) with the message exactly:

  ```
  Option {first} cannot be used together with option {second}.
  ```

  `{first}` is the earlier-declared option, written as its option strings in single quotes joined by ' / '; `{second}` is the later-declared option, written the same way. Exit code 2.

## Examples

These use the example command above.

- `cli --json` succeeds.
- `cli --yaml` succeeds.
- `cli --output alpha` succeeds.
- `cli --json --yaml` fails with exit code 2; the last line of output is:

  ```
  Error: Option '--json' cannot be used together with option '--yaml'.
  ```
- `cli --output alpha --yaml` fails with exit code 2; the last line of output is:

  ```
  Error: Option '--yaml' cannot be used together with option '-o' / '--output'.
  ```

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
