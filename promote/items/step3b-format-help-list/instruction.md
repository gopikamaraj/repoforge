# Add click.format_help_list for bulleted lists

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

click.format_help_list(items, bullet, indent, width) returns a string of wrapped, bulleted items.

## Public API

```python
def format_help_list(items: list[str], bullet: str = '-', indent: int = 2, width: int = 78) -> str  # click.format_help_list: Returns a string of wrapped, bulleted items.
```

## Rules

- **R1** (state). Given items=['a', 'b'], bullet='*', when click.format_help_list(items, bullet='*'), then returns '* a\n* b'.
  - Example: after `items = ['a', 'b']`, `click.format_help_list(items, bullet='*')` returns `'* a\n* b'`.
- **R2** (state). Given items=['a long item'], bullet='-', indent=2, width=10, when click.format_help_list(items, bullet='-', indent=2, width=10), then returns '- a long\n-  item'.
  - Example: after `items = ['a long item'] ; bullet = '-' ; indent = 2 ; width = 10`, `click.format_help_list(items, bullet=bullet, indent=indent, width=width)` returns `'- a long\n-  item'`.

## Constraints

- Keep all existing behaviour and click's existing test suite passing.
- Do not add new dependencies.
