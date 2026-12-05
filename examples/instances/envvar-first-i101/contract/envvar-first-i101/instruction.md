# An option can prefer its environment variable over the command line

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

Option gains envvar_first=. With envvar_first=True a non-empty environment variable wins over the command line (then the default map, then the default). Declaring envvar_first=True on an option without an envvar raises TypeError.

```python
import click

@click.command()
@click.option('--region-label', envvar='APP_REGION_LABEL', envvar_first=True)
@click.option('--region-code', envvar='APP_REGION_CODE')
def cli(region_label, region_code):
    ...
```

Environment variables: `APP_REGION_LABEL` for `--region-label`, `APP_REGION_CODE` for `--region-code`.

## Public API

- `click.Option(..., envvar_first=False)`: When True, the option's environment variable takes precedence over the command line.

## Rules

1. **Precedence (region_label_src).** `'--region-label'` takes its value from the first of its environment variable, the command line, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
2. **Precedence (region_code_src).** `'--region-code'` takes its value from the first of the command line, its environment variable, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
3. **Declaration (first_needs_envvar).** Constructing an option where `envvar_first` is `True` and `envvar` is not given raises `TypeError` with the message `'envvar_first' requires 'envvar' to be set.` (placeholders: `{name}` is the first option string, `{attr_<name>}` the attribute's value). No command needs to run.

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.


## Examples

These use the example command above.

- `cli` with environment `APP_REGION_LABEL=alpha` succeeds.
- `cli --region-code alpha` succeeds.

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
