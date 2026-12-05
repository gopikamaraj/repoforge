# Add argument parsing mode to CliRunner.invoke

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

Implement a new capability in `CliRunner.invoke` to control how the `args` argument is processed before being passed to the command, specifically allowing for a mode that treats the entire string as a single argument (useful for testing commands that take a single string argument containing spaces).

## Public API

click.testing.CliRunner.invoke(cli, args=None, input=None, env=None, catch_exceptions=True, color=False, parsing_mode='shell', **extra)

## Rules

- **R1.** If `parsing_mode` is set to 'shell', the `args` string is parsed using standard shell-like rules (e.g., handling quotes). If `parsing_mode` is set to 'literal', the `args` string is treated as a single, undivided argument, regardless of spaces or quotes within it.
- **R2.** If `parsing_mode` is provided with a value other than 'shell' or 'literal', `CliRunner.invoke` must raise a `ValueError` with the exact message 'invalid parsing_mode: must be one of shell, literal'.

## Constraints

- Keep all existing behaviour and click's existing test suite passing.
- Do not add new dependencies.
