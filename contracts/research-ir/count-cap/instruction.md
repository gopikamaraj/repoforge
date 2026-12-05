# Count options can cap how often they are repeated

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Implement the feature below in click's source code (`/app/src/click`).

## Goal

click.Option gains max_count=. A count option (count=True) with max_count=N rejects more than N occurrences on the command line with a usage error.

```python
import click

@click.command()
@click.option('-v', '--verbose', count=True, max_count=3)
@click.option('-q', '--quiet', count=True)
def cli(verbose, quiet):
    ...
```

## Public API

- `click.Option(..., max_count=None)`: For a count option: the most occurrences allowed on the command line. None means no limit.

## Rules

1. **Precedence (v_src).** `'-v' / '--verbose'` takes its value from the first of the command line, the default map, the default that supplies one (in that order); a command-line value replaces an environment value entirely, it is not merged.
2. **Help (v_count).** The help record of the count option `-v` / `--verbose` does not include the range item `x>=0`.
3. **Range (v_max).** The value of `'-v' / '--verbose'`, in base units, must be at most 3.
4. **Help (q_count).** The help record of the count option `-q` / `--quiet` does not include the range item `x>=0`.

## Errors

Every error stops the command before its callback runs. When several rules would fail, only the first failure is reported:

- Rules about a single option are checked option by option: first the options in the order they first appear on the command line, then the remaining options in declaration order. For each option, its rules are checked in the order they are listed above.
- Rules about a pair or group of options are checked after every option has been processed. If more than one pair or group fails, the reported one is the failure whose two named options come first in declaration order: compare the earlier-declared of the two options first, then the later-declared one.

- **too_many_msg** (v_max): raise `click.UsageError` with the command's context (click prints the usage line and `Error: <message>`) with the message exactly:

  ```
  Option {option} may be given at most {bound} times.
  ```

  `{option}` is the option's strings, each in single quotes, joined by ' / '; `{bound}` is the bound. Exit code 2.

## Examples

These use the example command above.

- `cli --verbose` succeeds.
- `cli --verbose --verbose --verbose` succeeds.
- `cli --verbose --verbose --verbose --verbose` fails with exit code 2; the last line of output is:

  ```
  Error: Option '-v' / '--verbose' may be given at most 3 times.
  ```
- `cli --quiet` succeeds.

## Constraints

- Keep all existing behaviour and the repository's existing test suite passing.
- Do not add new dependencies.
