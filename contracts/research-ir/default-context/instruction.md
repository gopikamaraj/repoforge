# Callable defaults can receive the context

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

When an option's default is a callable that accepts exactly one positional parameter, click calls it with the current click.Context instead of with no arguments. Callables that accept no parameter, or more than one, are still called with no arguments.

```python
import click

def _ctx_default(without, with_ctx=None, params=0):
    """A function default with ``params`` optional positional parameters (the first one is the context)."""
    if params == 0:
        def default():
            return without
    elif params == 1:
        def default(ctx=None):
            return without if ctx is None else with_ctx
    else:
        def default(ctx=None, other=None):
            return without if ctx is None else with_ctx
    return default


class _CallableDefault:
    """An object default with ``__call__`` and ``__str__``."""

    def __init__(self, without, text, with_ctx=None):
        self.without, self.text, self.with_ctx = without, text, with_ctx

    def __str__(self):
        return self.text


class _CallableDefault0(_CallableDefault):
    def __call__(self):
        return self.without


class _CallableDefault1(_CallableDefault):
    def __call__(self, ctx=None):
        return self.without if ctx is None else self.with_ctx


class _CallableDefault2(_CallableDefault):
    def __call__(self, ctx=None, other=None):
        return self.without if ctx is None else self.with_ctx


@click.command()
@click.option('--user', envvar='APP_USER', default=_ctx_default('anonymous', 'from-context', 1))
@click.option('--mode', default=_CallableDefault1('plain-mode', 'auto mode', 'context-mode'))
@click.option('--tag', default=_ctx_default('no-tag', 'ctx-tag', 2))
@click.option('--level', default=_ctx_default('low', None, 0))
def cli(user, mode, tag, level):
    ...
```

Environment variables: `APP_USER` for `--user`.

## Public API


## Rules

1. **Callable defaults (user_call).** When an option's default is a callable that accepts exactly one positional parameter (as `inspect.signature` reports it, optional parameters included), click calls it with the current `click.Context` as that argument. Any other callable default is still called with no arguments.
2. **Precedence (user_src).** `'--user'` takes its value from the first of the command line, its environment variable, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
3. **Precedence (mode_src).** `'--mode'` takes its value from the first of the command line, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
4. **Precedence (tag_src).** `'--tag'` takes its value from the first of the command line, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.


## Examples

These use the example command above.

- `cli` succeeds.
- `cli` with option defaults `mode='plain'` succeeds.
- `cli` with option defaults `tag='plain'` succeeds.
- `cli` with option defaults `level='plain'` succeeds.
- `cli --user alpha` succeeds.
- `cli --mode alpha` succeeds.
- `cli --tag alpha` succeeds.

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
