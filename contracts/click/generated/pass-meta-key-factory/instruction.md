# Let pass_meta_key create and store a missing meta value via meta_factory

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the change below in click's source code (`/app/src/click`).

## Goal

`click.decorators.pass_meta_key(key)` builds a decorator that passes `ctx.meta[key]` as the first argument. Today the decorated callback fails with a bare `KeyError` if no earlier code has set that key. Plugins and shared resources (caches, HTTP sessions, registries) are usually created lazily, so every caller has to write a pre-seeding callback first. With the new keyword-only `meta_factory`, the decorator can create the value on first use. It stores the value in the shared `Context.meta` so that later callbacks in the same invocation reuse the same object.

```python
from click.decorators import pass_meta_key

pass_cache = pass_meta_key("myapp.cache", meta_factory=dict)

@click.group()
@pass_cache
def cli(cache):
    cache["seen"] = 1

@cli.command()
@pass_cache
def show(cache):
    click.echo(cache["seen"])   # same dict as the group got -> prints 1
```

## Public API

```python
# src/click/decorators.py
def pass_meta_key(
    key: str,
    *,
    doc_description: str | None = None,
    meta_factory: t.Callable[[], t.Any] | None = None,
) -> t.Callable[[t.Callable[te.Concatenate[T, P], R]], t.Callable[P, R]]: ...
```
`meta_factory` is keyword-only and defaults to `None`. When it is `None`, the current behaviour is kept exactly. No new exports are added.

## Rules

- **R1.** For a callback decorated with `pass_meta_key(key, meta_factory=fn)` and run inside an invoked command, these cases apply:
(a) If `key` is not in `ctx.meta`, the decorator calls `fn()` once with no arguments. It stores the result at `ctx.meta[key]` and passes that object as the callback's first argument. After the invocation, `ctx.meta[key]` is that same object (`is`-identical).
(b) If `key` is already in `ctx.meta`, `fn` is not called and the existing value is passed unchanged. This includes a stored value of `None`.
(c) `Context.meta` is shared between parent and child contexts. So when a group callback and a subcommand callback both use the same decorator in one invocation (`cli sub`), `fn` is called exactly once in total, and both callbacks receive the identical object.
(d) If `fn()` raises, the exception propagates unchanged and `key` is not added to `ctx.meta`.
(e) With `meta_factory=None` (the default), a missing key still raises `KeyError(key)` as before. A present key is passed through as before.

## Constraints

- Keep all existing behaviour and click's existing test suite passing.
- Do not add new dependencies.
