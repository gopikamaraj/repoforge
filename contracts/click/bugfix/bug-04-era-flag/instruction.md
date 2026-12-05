# Bug report: a command gives the wrong result

`/app` holds a checkout of click, the Python command-line library, with its dependencies installed. I think there is a bug in it.

## What I ran

```python
import click
from click.testing import CliRunner


@click.command(name='cli')
@click.option('--plain', is_flag=True, envvar='PLAIN')
@click.option('--lit', is_flag=True, envvar='LIT', default=True)
@click.option('--sw/--no-sw', envvar='SW', default=True)
@click.option('--up', is_flag=True, flag_value='upper', envvar='UP')
@click.option('--lo', is_flag=True, flag_value='lower', envvar='LO', default=True)
def cli(plain, lit, sw, up, lo):
    click.echo(f"plain={plain!r}")
    click.echo(f"lit={lit!r}")
    click.echo(f"sw={sw!r}")
    click.echo(f"up={up!r}")
    click.echo(f"lo={lo!r}")


result = CliRunner().invoke(cli, [], env={'PLAIN': None, 'LIT': None, 'SW': None, 'UP': None, 'LO': None})
print('exit code:', result.exit_code)
if result.exception is not None and not isinstance(result.exception, SystemExit):
    print('exception:', repr(result.exception))
print(result.output, end='')
```

## What I expected

It should print exactly:

```text
exit code: 0
plain=False
lit=True
sw=True
up=None
lo='lower'
```

## What happened

It printed:

```text
exit code: 0
plain=False
lit=True
sw=True
up=None
lo='True'
```

## What is needed

Find the cause and fix it in the library. The fix has to make the library follow the intended behaviour wherever the same rule applies, not only for this one program: other parameter names, values and sources will be tried. Keep all other behaviour and the repository's existing test suite working, and do not add dependencies.
