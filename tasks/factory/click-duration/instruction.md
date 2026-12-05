# Add a `click.Duration` parameter type

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

Command-line tools often take a time span: a timeout, a retry interval, a cache lifetime. Add a parameter type, `click.Duration`, that reads a compact form such as `1h30m` and gives the command a `datetime.timedelta`:

```python
from datetime import timedelta

@click.command()
@click.option("--timeout", type=click.Duration(max=timedelta(hours=1)), default="5m")
def cli(timeout): ...
```

Running `cli --timeout 1h30m` calls `cli` with `timedelta(seconds=5400)`, unless a bound forbids the value.

## Public API

- `click.Duration(min=None, max=None)` is a `click.ParamType`, exported as `click.Duration` and `click.types.Duration`.
- `min` and `max` are `datetime.timedelta` values or `None`. Both are **inclusive**.
- The constructor raises `ValueError` in these cases:
  - a bound is negative;
  - a bound has a fraction of a second (non-zero microseconds);
  - a bound is not a `timedelta`;
  - `min` is greater than `max`.
- The type's `name` is `"duration"`, and the metavar in help output is `DURATION` (for example `--timeout DURATION`).

## Accepted values

The type converts a **string** or a **`datetime.timedelta`**. Any other kind of value is invalid.

For a string, leading and trailing whitespace is removed first. What remains must be one of the following:

1. **A bare number:** one or more ASCII digits (`0`–`9`), read as a number of seconds. `90` means 90 seconds.
2. **A sequence of segments:** one or more `<digits><unit>` segments written together, with no separators. Each segment is ASCII digits followed by a unit:
   - The units are `d` (days), `h` (hours), `m` (minutes) and `s` (seconds), lowercase only.
   - The units must appear from largest to smallest: `d`, then `h`, then `m`, then `s`.
   - Each unit appears at most once.
   - Any unit can be left out: `2d5s` is valid.
   - Leading zeros are allowed (`007m`), so is zero (`0s`), and a unit's count may exceed the next unit's size (`90m`).
   - The result is the sum of the segments.

Everything else is invalid. That includes:
- an empty or whitespace-only string;
- whitespace inside the value (`1h 30m`);
- signs (`-5s`, `+5s`) and decimal points (`1.5h`);
- uppercase or unknown units (`1H`, `1w`);
- units out of order or repeated (`30m1h`, `1h1h`);
- digits after the last unit (`1h30`);
- digits that are not ASCII 0–9;
- a value too large for `datetime.timedelta`.

A `timedelta` value is used as given, provided it is not negative and has no fraction of a second. Otherwise it is invalid.

## Errors

Every error is reported through the type's normal failure path (`self.fail(...)`, which raises `click.BadParameter`). On the command line it exits with code 2 and prints click's usual `Invalid value for '--timeout': …` message.

- **Invalid value.** The message is `{value!r} is not a valid duration.`, where `{value!r}` is Python's `repr` of the value exactly as received, before whitespace is removed. Example: `'1x' is not a valid duration.`
- **Below `min`.** The message is `{value} is shorter than the minimum {min}.`
- **Above `max`.** The message is `{value} is longer than the maximum {max}.`

In the bound messages, `{value}`, `{min}` and `{max}` are written in **compact form**:
- units from largest to smallest;
- units with a zero count left out;
- no separators;
- `0s` for zero.

For example, 5400 seconds is `1h30m`, 3601 seconds is `1h1s`, and one day plus 60 seconds is `1d1m`.

The bounds apply to every converted value, including a `timedelta` given as the option's default.

## Introspection

`Duration.to_info_dict()` adds `"min"` and `"max"` to the usual `param_type` and `name` keys. Each is the bound in compact form, or `None` when the bound is not set. Example: `{"param_type": "Duration", "name": "duration", "min": "1m30s", "max": "1d"}`.

## Constraints

- Keep all existing behaviour and click's existing test suite passing.
- Do not add new dependencies.
