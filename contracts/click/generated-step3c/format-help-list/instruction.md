# Add click.formatting.format_help_list for bulleted help text

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

The library will provide a utility to format a list of strings into a wrapped, bulleted list suitable for help pages.

## Public API

```python
def format_help_list(items: list[str], width: int = 78, bullet: str = '-') -> str  # click.formatting.format_help_list: Formats a list of strings into a wrapped, bulleted list suitable for help pages.
```

## Rules

- **R1** (state). Given items=['a very long string that exceeds the width'], width=10, bullet='-', when click.formatting.format_help_list(items, width, bullet), then it returns '- a very
  long
  string
  that
  exceeds
  the
  width'.
  - Example: `click.formatting.format_help_list(['a very long string that exceeds the width'], width=10, bullet='-')` returns `'- a very\n  long\n  string\n  that\n  exceeds\n  the\n  width'`.
- **R2** (state). Given items=['short', 'medium length'], width=78, bullet='*', when click.formatting.format_help_list(items, width, bullet), then it returns '* short\n* medium length'.
  - Example: `click.formatting.format_help_list(items=['short', 'medium length'], width=78, bullet='*')` returns `'* short\n* medium length'`.

## Constraints

- Keep all existing behaviour and click's existing test suite passing.
- Do not add new dependencies.
