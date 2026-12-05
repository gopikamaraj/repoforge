# Add `keyValue` to zod

`/app` holds a checkout of zod, the TypeScript schema validation library (a pnpm workspace; the library is in `packages/zod`), with its dependencies installed.

## Goal

Add `z.keyValue()` to the classic zod v4 API.

```ts
import * as z from "zod/v4";

const Value = z.keyValue();
```

## Rules

1. The input is a string or an array of strings. A string is split on `,`, whitespace around each item is removed and empty items are dropped; an array is taken item by item, as given.
2. Each item is `NAME=VALUE` (surrounding whitespace removed first), split at the first `=`; NAME must fully match `[A-Za-z_][A-Za-z0-9_]*`; VALUE is any text, possibly empty. The result is an array of `[NAME, VALUE]` pairs in input order. The first invalid item fails.

## Errors

A failed parse reports exactly one issue with the code and message below.

- code `invalid_format`, message exactly:

  ```
  {value} is not a valid NAME=VALUE pair.
  ```

  `{value}` is the input as given, in quotes with backslash escapes (single quotes, or double quotes if it contains a single quote and no double quote).

## Examples

These use the example schema above.

- Parsing `["alpha=1"]` succeeds with `[["alpha", "1"]]`.
- Parsing `["novalue"]` fails with one issue: code `invalid_format`, message:

  ```
  'novalue' is not a valid NAME=VALUE pair.
  ```

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
