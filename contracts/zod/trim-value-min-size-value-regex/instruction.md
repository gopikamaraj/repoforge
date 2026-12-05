# Add `sanitize` to zod

`/app` holds a checkout of zod, the TypeScript schema validation library (a pnpm workspace; the library is in `packages/zod`), with its dependencies installed.

## Goal

Add `z.string().sanitize(options?: { trimValue?: boolean; minSize?: number; valueRegex?: string })` to the classic zod v4 API.

```ts
import * as z from "zod/v4";

const Value = z.string().sanitize({ trimValue: true, minSize: 3, valueRegex: "[a-z0-9]+" });
```

## Rules

1. When `trimValue` is given, surrounding whitespace is removed before any check.
2. When `minSize` is given, the value must have at least `minSize` characters.
3. When `valueRegex` is given, the whole value must match `valueRegex` (a regular expression source).
4. Rules are applied in the order listed; only the first failure is reported.

## Errors

A failed parse reports exactly one issue with the code and message below.

- code `too_small`, message exactly:

  ```
  got {count} characters or items, but at least {limit} are required.
  ```

  `{count}` is the number of characters in the value; `{limit}` is the limit that was broken.
- code `invalid_format`, message exactly:

  ```
  the value does not match the required pattern.
  ```

## Examples

These use the example schema above.

- Parsing `"alpha"` succeeds with `"alpha"`.
- Parsing `"ab"` fails with one issue: code `too_small`, message:

  ```
  got 2 characters or items, but at least 3 are required.
  ```
- Parsing `"!!!"` fails with one issue: code `invalid_format`, message:

  ```
  the value does not match the required pattern.
  ```

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
