# Add argument parsing mode to CliRunner.invoke

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

Implement a new capability in `CliRunner.invoke` to control how the `args` argument is processed before being passed to the command, specifically allowing a mode that treats a single string as a shell-style command line.

## Public API

click.testing.CliRunner.invoke(cli, args=None, input=None, env=None, catch_exceptions=True, color=False, parsing_mode='sequence', **extra)

## Rules

- **R1.** If `parsing_mode` is set to 'sequence' (the default), and `args` is a string, `CliRunner.invoke` must raise a `TypeError` with the message 'args must be a sequence when parsing_mode is sequence'.
- **R2.** If `parsing_mode` is set to 'shell', and `args` is a string, `CliRunner.invoke` must parse the string using shell-like splitting (e.g., handling quoted substrings) before invoking the command. If `parsing_mode` is 'shell' and `args` is a sequence, it must raise a `TypeError` with the message 'args must be a string when parsing_mode is shell'.

## Constraints

- Keep all existing behaviour and click's existing test suite passing.
- Do not add new dependencies.
