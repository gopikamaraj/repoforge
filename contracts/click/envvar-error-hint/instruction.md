# Fix: error messages leave out the environment variable derived from `auto_envvar_prefix`

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Fix the bug below in click's source code (`/app/src/click`).

## The bug

An option with `show_envvar=True` can read an environment variable whose name click derives from the context's `auto_envvar_prefix`, so no `envvar=` is given. Click's help page names that variable, but its error messages do not:

```python
@click.command()
@click.option("--port", type=int, required=True, show_envvar=True)
def cli(port): ...

cli(auto_envvar_prefix="MYAPP")
```

```
$ cli --help
  --port INTEGER  [env var: MYAPP_PORT; required]
$ cli
Error: Missing option '--port'.
$ cli --port abc
Error: Invalid value for '--port': 'abc' is not a valid integer.
```

With `envvar="MYAPP_PORT"` written out explicitly, the same errors already read `Missing option '--port' (env var: 'MYAPP_PORT').` and `Invalid value for '--port' (env var: 'MYAPP_PORT'): …`. The derived variable must be reported the same way.

## Required behaviour

1. **When it applies.** All four conditions must hold:
   - the option has `show_envvar=True`;
   - it has no explicit `envvar` (none given, or an empty value);
   - `allow_from_autoenv` is true;
   - the command's context has an `auto_envvar_prefix`.

   Then every error message that names the option also names the derived variable. That includes a missing required value and an invalid value, whether the value came from the command line, from the environment variable itself, or failed in a parameter callback that raises `click.BadParameter`.
2. **Format.** Use exactly the existing format for explicit variables: ` (env var: 'NAME')` directly after the quoted option name.
3. **Which name.** The name is the one the help page shows for the option in that context: the context's prefix, an underscore, then the parameter's name in upper case. In particular:
   - a subcommand uses its own context's prefix, so `serve` in a group run with prefix `MYAPP` gives `MYAPP_SERVE_PORT`;
   - dashes become underscores, so prefix `my-app` gives `MY_APP_PORT`, and `--max-retries` gives `MYAPP_MAX_RETRIES`;
   - a custom parameter name is used as is: `@click.option("--port", "listen_port", …)` gives `MYAPP_LISTEN_PORT`.
4. **`Option.get_error_hint(ctx)`** returns the hint with the derived variable, for example `'--port' (env var: 'MYAPP_PORT')`. With `ctx=None` it returns only the option name, as before.
5. **Unchanged:**
   - an explicit `envvar` (a string or a list) is reported exactly as before and takes priority over the derived name;
   - with `show_envvar=False`, with `allow_from_autoenv=False`, or with no prefix, error messages contain no env var hint;
   - the help page is unchanged.

## Constraints

- Keep all existing behaviour not covered above, and click's existing test suite passing.
- Do not add new dependencies.
