# Add click.MissingPrerequisite exception for cross-parameter dependency validation

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

When implementing CLI commands with interdependent options (such as `--format` requiring `--output`, or `--cert` requiring `--key`), developers currently construct ad-hoc error messages using generic `UsageError` or `BadOptionUsage`. Introducing `click.MissingPrerequisite` provides a standardized exception that formats consistent error messages and exposes the missing prerequisites programmatically.

```python
import click

@click.command()
@click.option("--output", help="Output file path.")
@click.option("--format", help="Output file format.")
@click.pass_context
def export_data(ctx, output, format):
    if format and not output:
        raise click.MissingPrerequisite("--format", "--output", ctx=ctx)
```

## Public API

```python
from click.exceptions import UsageError
import collections.abc as cabc

class MissingPrerequisite(UsageError):
    param_name: str
    prerequisites: tuple[str, ...]

    def __init__(self,
        param_name: str,
        prerequisites: str | cabc.Sequence[str],
        message: str | None = None,
        ctx: Context | None = None,
    ) -> None: ...
```

## Rules

- **R1.** `click.MissingPrerequisite` inherits from `click.UsageError` and accepts `param_name: str`, `prerequisites: str | cabc.Sequence[str]`, optional `message: str | None = None`, and optional `ctx: Context | None = None`. If `prerequisites` is a non-empty `str`, it is normalized to a 1-tuple `(prerequisites,)`; if it is a sequence of strings, it is converted to `tuple[str, ...]`. If `prerequisites` is empty (an empty string or an empty sequence), `ValueError` is raised with the message `'At least one prerequisite must be provided.'`. The instance stores `param_name` as `self.param_name`, the normalized tuple as `self.prerequisites`, and `ctx` as `self.ctx`.
- **R2.** If `message` is `None`, `self.message` is formatted as `'Missing prerequisite for \'{param_name}\': {formatted_prereqs}'`, where `formatted_prereqs` is `', '.join(self.prerequisites)`. If `message` is a non-`None` string, `self.message` is set to that string. Calling `format_message()` returns `self.message`.

## Constraints

- Keep all existing behaviour and click's existing test suite passing.
- Do not add new dependencies.
