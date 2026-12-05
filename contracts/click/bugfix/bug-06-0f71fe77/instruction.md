# Bug report: a command gives the wrong result

`/app` holds a checkout of click, the Python command-line library, with its dependencies installed. I think there is a bug in it.

## What I ran

```python
import click
from click.testing import CliRunner


@click.command(name='cli')
@click.option('--without-a', 'feat_a', is_flag=True, flag_value=False)
@click.option('--with-a', 'feat_a', is_flag=True, flag_value=True, default=True)
@click.option('--with-b', 'feat_b', is_flag=True, flag_value=True, default=True)
@click.option('--without-b', 'feat_b', is_flag=True, flag_value=False)
@click.option('--with-c', 'feat_c', is_flag=True, flag_value=True, default=True)
@click.option('--without-c', 'feat_c', is_flag=True, flag_value=False, default=False)
def cli(feat_a, feat_b, feat_c):
    click.echo(f"feat_a={feat_a!r}")
    click.echo(f"feat_b={feat_b!r}")
    click.echo(f"feat_c={feat_c!r}")


result = CliRunner().invoke(cli, ['--without-a'])
print('exit code:', result.exit_code)
if result.exception is not None and not isinstance(result.exception, SystemExit):
    print('exception:', repr(result.exception))
print(result.output, end='')
```

## What I expected

It should print exactly:

```text
exit code: 0
feat_a=False
feat_b=True
feat_c=False
```

## What happened

It printed:

```text
exit code: 0
feat_a=False
feat_b=True
feat_c=True
```

## What is needed

Find the cause and fix it in the library. The fix has to make the library follow the intended behaviour wherever the same rule applies, not only for this one program: other parameter names, values and sources will be tried. Keep all other behaviour and the repository's existing test suite working, and do not add dependencies.
