# Bug report: a command gives the wrong result

`/app` holds a checkout of click, the Python command-line library, with its dependencies installed. I think there is a bug in it.

## What I ran

```python
import click
from click.testing import CliRunner


@click.command(name='cli')
@click.option('--user-name', prompt=True, default='ann')
@click.option('--city', prompt='Your city', show_default=False, default='oslo')
@click.option('--color', prompt=True, show_default=True, default='red')
@click.option('--size', prompt=True, show_default='custom', default='m')
@click.option('--mode', type=click.Choice(['fast', 'slow']), prompt=True, default='fast')
def cli(user_name, city, color, size, mode):
    click.echo(f"user_name={user_name!r}")
    click.echo(f"city={city!r}")
    click.echo(f"color={color!r}")
    click.echo(f"size={size!r}")
    click.echo(f"mode={mode!r}")


result = CliRunner().invoke(cli, [], input='typed\n\n\n\n\n')
print('exit code:', result.exit_code)
if result.exception is not None and not isinstance(result.exception, SystemExit):
    print('exception:', repr(result.exception))
print(result.output, end='')
```

## What I expected

It should print exactly:

```text
exit code: 0
User name [ann]: typed
Your city: 
Color [red]: 
Size [(custom)]: 
Mode (fast, slow) [fast]: 
user_name='typed'
city='oslo'
color='red'
size='m'
mode='fast'
```

## What happened

It printed:

```text
exit code: 0
User name [ann]: typed
Your city [oslo]: 
Color [red]: 
Size [(custom)]: 
Mode (fast, slow) [fast]: 
user_name='typed'
city='oslo'
color='red'
size='m'
mode='fast'
```

## What is needed

Find the cause and fix it in the library. The fix has to make the library follow the intended behaviour wherever the same rule applies, not only for this one program: other parameter names, values and sources will be tried. Keep all other behaviour and the repository's existing test suite working, and do not add dependencies.
