# Add `compactDuration` to zod

`/app` holds a checkout of zod, the TypeScript schema validation library (a pnpm workspace; the library is in `packages/zod`), with its dependencies installed.

## Goal

Add `z.compactDuration(options?: { min?: number; max?: number })` to the classic zod v4 API.

```ts
import * as z from "zod/v4";

const Value = z.compactDuration({ min: 30, max: 3600 });
```

## Rules

1. The input is one or more `<digits><unit>` segments with no separators; units: `d` = 86400 s, `h` = 3600 s, `m` = 60 s, `s` = 1 s, largest first, each at most once, case-sensitive; surrounding whitespace is removed first; digits are ASCII. Digits alone mean `s`. Totals above 86399999999999 seconds are invalid. The result is the number of seconds.
2. When `min` is given, the result must be at least `min` seconds (inclusive).
3. When `max` is given, the result must be at most `max` seconds (inclusive).
4. Rules are applied in the order listed; only the first failure is reported.

## Errors

A failed parse reports exactly one issue with the code and message below.

- code `invalid_format`, message exactly:

  ```
  {value} is not a valid duration.
  ```

  `{value}` is the input as given, in quotes with backslash escapes (single quotes, or double quotes if it contains a single quote and no double quote).
- code `too_small`, message exactly:

  ```
  {value} is shorter than the minimum {min}.
  ```

  `{value}` is the number of seconds written compactly (for example `1m30s`; zero is `0s`); `{min}` is the bound written compactly.
- code `too_big`, message exactly:

  ```
  {value} is longer than the maximum {max}.
  ```

  `{value}` is the number of seconds written compactly (for example `1m30s`; zero is `0s`); `{max}` is the bound written compactly.

## Examples

These use the example schema above.

- Parsing `"30s"` succeeds with `30`.
- Parsing `"30m1h"` fails with one issue: code `invalid_format`, message:

  ```
  '30m1h' is not a valid duration.
  ```
- Parsing `"29s"` fails with one issue: code `too_small`, message:

  ```
  29s is shorter than the minimum 30s.
  ```
- Parsing `"1h1s"` fails with one issue: code `too_big`, message:

  ```
  1h1s is longer than the maximum 1h.
  ```
- Parsing `"1x"` fails with one issue: code `invalid_format`, message:

  ```
  '1x' is not a valid duration.
  ```
- Parsing `"1D"` fails with one issue: code `invalid_format`, message:

  ```
  '1D' is not a valid duration.
  ```

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
