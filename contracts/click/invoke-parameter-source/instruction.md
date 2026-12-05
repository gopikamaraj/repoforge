# Fix: `get_parameter_source` returns `None` in commands run by `ctx.invoke` / `ctx.forward`

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Fix the bug below in click's source code (`/app/src/click`). The fix adds one member to `click.core.ParameterSource`.

## The bug

`Context.get_parameter_source(name)` tells a command where a parameter's value came from. It works when click parses the command line itself, but returns `None` for every parameter of a command started from code with `ctx.invoke(...)` or `ctx.forward(...)`:

```python
@cli.command()
@click.option("--count", default=1)
@click.pass_context
def target(ctx, count):
    print(count, ctx.get_parameter_source("count"))

@cli.command()
@click.option("--count", default=1)
@click.pass_context
def dist(ctx, count):
    ctx.forward(target)           # prints: 1 None
    ctx.invoke(target, count=42)  # prints: 42 None
    ctx.invoke(target)            # prints: 1 None
```

Running `cli target` directly prints `1 ParameterSource.DEFAULT`.

## New enum member

Add `ParameterSource.INVOKE`, meaning "the value was passed as a keyword argument to `Context.invoke` or `Context.forward`". The members are ordered from most to least explicit, and `INVOKE` goes **between `ENVIRONMENT` and `DEFAULT_MAP`**:

```
PROMPT < COMMANDLINE < ENVIRONMENT < INVOKE < DEFAULT_MAP < DEFAULT
```

`list(ParameterSource)` must return the members in exactly this order, and comparisons follow it, so `source < ParameterSource.DEFAULT_MAP` counts an `INVOKE` value as explicitly provided. The relative order of the existing members does not change. Their integer values may change, and nothing may depend on them. `click.ParameterSource.INVOKE` is the same object.

## Required behaviour

When `ctx.invoke(cmd, ...)` or `ctx.forward(cmd, ...)` runs a **command** `cmd`, click creates a new context for it. Inside `cmd`, `get_parameter_source(name)` returns, for each of `cmd`'s own parameters (options and arguments) with `expose_value=True`:

1. **Values passed as keyword arguments to `ctx.invoke`:** `ParameterSource.INVOKE`.
   - This holds whatever the value is, even if it equals the default.
   - It also ignores the calling command's own source for a parameter of the same name. For example, `dist --count 5` calling `ctx.invoke(target, count=42)` gives `INVOKE` in `target`, not `COMMANDLINE`.
2. **Parameters filled in during `ctx.invoke`,** meaning those not passed as keyword arguments: the source matches where click took the value from.
   - `ParameterSource.DEFAULT_MAP` if it came from the new context's `default_map`. Click builds that map from the calling context's `default_map` entry for the command's name. Example: `default_map={"dist": {"target": {"count": 7}}}` gives `7` with `DEFAULT_MAP` when `dist` invokes `target`.
   - `ParameterSource.DEFAULT` otherwise, including when the parameter has no default.
3. **Values passed through `ctx.forward`:**
   - A value that `forward` copies from the calling context's `params` reports the **source the calling context has recorded for that name** (`ctx.get_parameter_source(name)` in the caller). That might be `COMMANDLINE`, `ENVIRONMENT`, `DEFAULT_MAP`, `DEFAULT`, `PROMPT` or `INVOKE`.
   - If the calling context has no source for that name (it returns `None`, for example because code put the value into `ctx.params` directly), report `INVOKE`.
   - Keyword arguments passed to `forward` itself (`ctx.forward(target, count=8)`) report `INVOKE`, like rule 1.
   - Because `forward` copies recorded sources, a value passed with `invoke` and then forwarded again stays `INVOKE`.

Unchanged behaviour:

- **The calling context.** Its recorded sources are never modified by `invoke` or `forward`.
- **Parameters with no source.** Parameters with `expose_value=False`, and names that are not parameters of `cmd`, still return `None`.
- **Plain callables.** `ctx.invoke(some_function, ...)` with a plain callable, not a command, creates no context and records no sources.
- **Command-line parsing.** Sources are reported exactly as before and are never `INVOKE`.
- **Values.** `invoke` and `forward` pass the same values as before.

## Constraints

- Keep all existing behaviour not covered above, and click's existing test suite passing.
- Do not add new dependencies.
