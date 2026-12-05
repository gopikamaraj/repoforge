# Add format_result helper in click.testing for test diagnostics

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

When testing Click commands using `CliRunner`, assertion failures on `result.exit_code` often leave developers without actionable feedback—especially when `catch_exceptions=True` captures an unhandled exception while `result.output` remains empty. `format_result(result)` formats the exit code, exception information, and captured output into a standardized diagnostic string that can be used directly as assertion messages or in test failure reports.

```python
from click.testing import CliRunner, format_result

runner = CliRunner()
result = runner.invoke(cli, ["--flag"])
assert result.exit_code == 0, format_result(result)
```

## Public API

```python
# In click.testing
from click.testing import Result

def format_result(result: Result) -> str:
    """Return a formatted diagnostic summary of an invoked Result."""
```

## Rules

- **R1.** `format_result(result)` returns a string formatted as `Exit code: {result.exit_code}\nException: {exc_text}\n{output_text}` where `{exc_text}` is `'None'` if `result.exception` is `None`, `f'{type(result.exception).__name__}: {result.exception}'` if `result.exception` is not `None` and `str(result.exception)` is non-empty, and `f'{type(result.exception).__name__}'` if `result.exception` is not `None` and `str(result.exception)` is empty; and `{output_text}` is `'Output: (no output)'` if `result.output` is empty (`""`), or `f'Output:\n{result.output}'` if `result.output` is non-empty.

## Constraints

- Keep all existing behaviour and click's existing test suite passing.
- Do not add new dependencies.
