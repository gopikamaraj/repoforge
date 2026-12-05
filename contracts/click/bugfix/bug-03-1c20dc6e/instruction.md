# Bug report: a command gives the wrong result

`/app` holds a checkout of click, the Python command-line library, with its dependencies installed. I think there is a bug in it.

## What I ran

```python
import click
from click.testing import CliRunner


@click.command(name='cli')
@click.option('--fast', 'mode', is_flag=True, flag_value='fast')
@click.option('--slow', 'mode', is_flag=True, flag_value='slow', default='slow')
@click.option('--high', 'level', is_flag=True, flag_value='high', default='high')
@click.option('--low', 'level', is_flag=True, flag_value='low')
def cli(mode, level):
    click.echo(f"mode={mode!r}")
    click.echo(f"level={level!r}")


result = CliRunner().invoke(cli, ['--fast'])
print('exit code:', result.exit_code)
if result.exception is not None and not isinstance(result.exception, SystemExit):
    print('exception:', repr(result.exception))
print(result.output, end='')
```

## What I expected

It should print exactly:

```text
exit code: 0
mode='fast'
level='high'
```

## What happened

It printed:

```text
exit code: 0
mode='fast'
level=None
```

## What is needed

Find the cause and fix it in the library. The fix has to make the library follow the intended behaviour wherever the same rule applies, not only for this one program: other parameter names, values and sources will be tried. Keep all other behaviour and the repository's existing test suite working, and do not add dependencies.
