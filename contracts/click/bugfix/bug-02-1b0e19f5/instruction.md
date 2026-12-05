# Bug report: a command gives the wrong result

`/app` holds a checkout of click, the Python command-line library, with its dependencies installed. I think there is a bug in it.

## What I ran

```python
import click
from click.testing import CliRunner


@click.command(name='cli')
@click.option('--foo', required=True, show_envvar=True)
@click.option('--bar', required=True, show_envvar=True, envvar='BAR')
@click.option('--baz', required=True, envvar='BAZ')
def cli(foo, bar, baz):
    click.echo(f"foo={foo!r}")
    click.echo(f"bar={bar!r}")
    click.echo(f"baz={baz!r}")


result = CliRunner().invoke(cli, ['--foo', 'alpha'], env={'BAR': None, 'BAZ': None})
print('exit code:', result.exit_code)
if result.exception is not None and not isinstance(result.exception, SystemExit):
    print('exception:', repr(result.exception))
print(result.output, end='')
```

## What I expected

The run should end with exit code 2 and this as the last line of its output:

```text
Error: Missing option '--bar' (env var: 'BAR').
```

## What happened

It printed:

```text
exit code: 0
foo='alpha'
bar=None
baz=None
```

## What is needed

Find the cause and fix it in the library. The fix has to make the library follow the intended behaviour wherever the same rule applies, not only for this one program: other parameter names, values and sources will be tried. Keep all other behaviour and the repository's existing test suite working, and do not add dependencies.
