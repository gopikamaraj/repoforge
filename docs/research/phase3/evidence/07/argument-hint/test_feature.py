"""Feature tests for argument-hint, generated from its IR by RepoForge (Phase 0).

Only click's public API is used. Expected outcomes come from the IR interpreter.
"""

import pytest

import click
from click.testing import CliRunner


def rule(op_id, kind, case_id):
    """RepoForge tag: the IR operation, the boundary kind and the case this test pins."""

    def tag(fn):
        fn.repoforge_rules = getattr(fn, "repoforge_rules", ()) + ((op_id, kind, case_id),)
        return fn

    return tag


ENVVARS = ()


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.argument('src', help='Source file.', **_default(defaults, 'src', None), **({} if plain else {'hint': 'a path or -'}))
    @click.argument('dst', help='Destination.', **_default(defaults, 'dst', None))
    def cli(src, dst):
        click.echo(f"src={src!r}")
        click.echo(f"dst={dst!r}")

    return cli


def invoke(args, env=None, default_map=None, defaults=None, plain=False, input=None):
    environ = {name: None for name in ENVVARS}
    environ.update(env or {})
    extra = {"default_map": default_map} if default_map else {}
    if input is not None:
        extra["input"] = input
    return CliRunner().invoke(make_cli(defaults, plain), args, env=environ, **extra)


def expect_ok(result, lines):
    assert result.exit_code == 0, result.output
    assert result.output.splitlines() == lines


def expect_exit(result, kind, text):
    assert result.exit_code == 0, result.output
    if kind == "help":
        assert result.output.startswith("Usage:"), result.output
        assert text in result.output
    else:
        assert result.output.splitlines() == [text]


def expect_error(result, line):
    assert result.exit_code == 2, result.output
    assert result.output.splitlines()[-1] == line
    assert "Usage:" in result.output
    assert not any(out.startswith(('src=', 'dst=')) for out in result.output.splitlines())


@rule('help_names', 'help', 'h001')
def test_help_src_plain_h001():
    cli = make_cli()
    ctx = click.Context(cli)
    param = cli.params[0]
    assert param.get_help_record(ctx) == ('SRC', 'Source file.  [hint: a path or -]')


@rule('help_names', 'help-direct', 'h001')
def test_help_src_plain_h001_direct():
    ctx = click.Context(click.Command('cli'))
    assert click.Argument(['src'], help='Source file.', hint='a path or -').get_help_record(ctx) == ('SRC', 'Source file.  [hint: a path or -]')


@rule('help_names', 'help', 'h002')
def test_help_dst_plain_h002():
    cli = make_cli()
    ctx = click.Context(cli)
    param = cli.params[1]
    assert param.get_help_record(ctx) == ('DST', 'Destination.')


@rule('help_names', 'help-direct', 'h002')
def test_help_dst_plain_h002_direct():
    ctx = click.Context(click.Command('cli'))
    assert click.Argument(['dst'], help='Destination.').get_help_record(ctx) == ('DST', 'Destination.')


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    (['alpha', 'alpha'], {}, {'src': 'alpha'}, {}, ["src='alpha'", "dst='alpha'"]),
    (['alpha', 'alpha'], {}, {}, {}, ["src='alpha'", "dst='alpha'"]),
    (['alpha', 'alpha'], {}, {'dst': 'alpha'}, {'dst': 'alpha'}, ["src='alpha'", "dst='alpha'"]),
    (['alpha', 'alpha'], {}, {}, {'src': 'alpha', 'dst': 'alpha'}, ["src='alpha'", "dst='alpha'"]),
    (['alpha', 'alpha'], {}, {}, {'src': 'alpha'}, ["src='alpha'", "dst='alpha'"]),
    (['alpha', 'alpha'], {}, {'dst': 'alpha'}, {'src': 'alpha'}, ["src='alpha'", "dst='alpha'"]),
    (['alpha', 'alpha'], {}, {}, {'dst': 'alpha'}, ["src='alpha'", "dst='alpha'"]),
    (['alpha', 'alpha'], {}, {'dst': 'alpha', 'src': 'alpha'}, {}, ["src='alpha'", "dst='alpha'"]),
    (['alpha', 'alpha'], {}, {'dst': 'alpha'}, {}, ["src='alpha'", "dst='alpha'"]),
    (['alpha', 'alpha'], {}, {'dst': 'alpha'}, {'dst': 'alpha', 'src': 'alpha'}, ["src='alpha'", "dst='alpha'"]),
    (['alpha', 'alpha'], {}, {'src': 'alpha'}, {'src': 'alpha'}, ["src='alpha'", "dst='alpha'"]),
    (['alpha', 'alpha'], {}, {'dst': 'alpha', 'src': 'alpha'}, {'dst': 'alpha'}, ["src='alpha'", "dst='alpha'"]),
    (['alpha', 'alpha'], {}, {'src': 'alpha'}, {'dst': 'alpha'}, ["src='alpha'", "dst='alpha'"]),
    (['alpha', 'alpha'], {}, {'src': 'alpha'}, {'dst': 'alpha', 'src': 'alpha'}, ["src='alpha'", "dst='alpha'"]),
    (['alpha', 'alpha'], {}, {'dst': 'alpha', 'src': 'alpha'}, {'src': 'alpha'}, ["src='alpha'", "dst='alpha'"]),
    (['alpha', 'alpha'], {}, {'src': 'alpha', 'dst': 'alpha'}, {'src': 'alpha', 'dst': 'alpha'}, ["src='alpha'", "dst='alpha'"]),
]


@rule('*', 'differential', 'diff')
@pytest.mark.parametrize("row", range(len(DIFFERENTIAL)))
def test_differential_against_interpreter(row):
    args, env, default_map, defaults, expected = DIFFERENTIAL[row]
    result = invoke(args, env=env, default_map=default_map or None, defaults=defaults)
    if isinstance(expected, list):
        expect_ok(result, expected)
    else:
        expect_error(result, expected)
