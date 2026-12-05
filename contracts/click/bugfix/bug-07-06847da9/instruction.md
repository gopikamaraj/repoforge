# Bug report: a command gives the wrong result

`/app` holds a checkout of click, the Python command-line library, with its dependencies installed. I think there is a bug in it.

## What I ran

```python
import click
from click.testing import CliRunner


@click.command(name='cli')
@click.option('--upper', 'case', is_flag=True, flag_value='upper', default=True)
@click.option('--no-cache', 'cache', is_flag=True, flag_value=False, default=True)
@click.option('--name', default=None)
def cli(case, cache, name):
    click.echo(f"case={case!r}")
    click.echo(f"cache={cache!r}")
    click.echo(f"name={name!r}")


result = CliRunner().invoke(cli, ['--no-cache'])
print('exit code:', result.exit_code)
if result.exception is not None and not isinstance(result.exception, SystemExit):
    print('exception:', repr(result.exception))
print(result.output, end='')
```

## What I expected

It should print exactly:

```text
exit code: 0
case='upper'
cache=False
name=None
```

## What happened

It printed:

```text
exit code: 0
case='True'
cache=False
name=None
```

## What is needed

Find the cause and fix it in the library. The fix has to make the library follow the intended behaviour wherever the same rule applies, not only for this one program: other parameter names, values and sources will be tried. Keep all other behaviour and the repository's existing test suite working, and do not add dependencies.
