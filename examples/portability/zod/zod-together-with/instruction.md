# Add `requireTogether` to zod

`/app` holds a checkout of zod, the TypeScript schema validation library (a pnpm workspace; the library is in `packages/zod`), with its dependencies installed.

## Goal

Add `z.object(shape).requireTogether(...groups: string[][])` to the classic zod v4 API.

```ts
import * as z from "zod/v4";

const Settings = z.object({ user: z.string().optional(), password: z.string().optional(), host: z.string().optional(), port: z.string().optional() }).requireTogether(["user", "password"], ["host", "port"]);
```

## Rules

1. The fields of the group `user`, `password` must be supplied together or not at all.
2. The fields of the group `host`, `port` must be supplied together or not at all.
3. A field is supplied when its key is present in the input with a value other than `undefined`. A value that comes from a schema `.default()` does not count.
4. When several groups fail, only one failure is reported: the one whose two named fields (the first supplied and the first missing field of the group, in the order the object declares them) come first in declaration order.

## Errors

A failed parse reports exactly one issue with the code and message below.

- code `custom`, message exactly:

  ```
  Option {given} cannot be used without option {missing}.
  ```

  `{given}` is the first supplied field of the group, in single quotes; `{missing}` is the first missing field of the group, in single quotes.

## Examples

These use the example schema above.

- Parsing `{"user": "alpha"}` fails with one issue: code `custom`, message:

  ```
  Option 'user' cannot be used without option 'password'.
  ```
- Parsing `{"host": "alpha"}` fails with one issue: code `custom`, message:

  ```
  Option 'host' cannot be used without option 'port'.
  ```
- Parsing `{"password": "alpha", "host": "alpha"}` fails with one issue: code `custom`, message:

  ```
  Option 'password' cannot be used without option 'user'.
  ```
- Parsing `{"user": "alpha", "password": "alpha", "host": "alpha", "port": "alpha"}` succeeds with `{"user": "alpha", "password": "alpha", "host": "alpha", "port": "alpha"}`.

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
