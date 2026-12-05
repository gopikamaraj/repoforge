# Bug report: a command gives the wrong result

`/app` holds a checkout of click, the Python command-line library, with its dependencies installed. I think there is a bug in it.

## What I ran

```python
import click
from click.testing import CliRunner


@click.command(name='cli')
@click.option('--arg1', prompt=True, show_default='custom', default='my-default-value')
@click.option('--arg2', prompt=True, show_default=False, default='hidden')
def cli(arg1, arg2):
    click.echo(f"arg1={arg1!r}")
    click.echo(f"arg2={arg2!r}")


result = CliRunner().invoke(cli, [], input='typed\n\n')
print('exit code:', result.exit_code)
if result.exception is not None and not isinstance(result.exception, SystemExit):
    print('exception:', repr(result.exception))
print(result.output, end='')
```

## What I expected

It should print exactly:

```text
exit code: 0
Arg1 [(custom)]: typed
Arg2: 
arg1='typed'
arg2='hidden'
```

## What happened

It printed:

```text
exit code: 0
Arg1 [my-default-value]: typed
Arg2 [hidden]: 
arg1='typed'
arg2='hidden'
```

## What is needed

Find the cause and fix it in the library. The fix has to make the library follow the intended behaviour wherever the same rule applies, not only for this one program: other parameter names, values and sources will be tried. Keep all other behaviour and the repository's existing test suite working, and do not add dependencies.
