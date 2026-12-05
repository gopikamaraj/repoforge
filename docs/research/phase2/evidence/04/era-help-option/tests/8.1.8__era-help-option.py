"""Era law probe era-help-option at click 8.1.8 (era 8.1.8).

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


class CustomOption(click.Option):
    """A custom option class (the fixture's cls="custom")."""


def _exit_with(text):
    """An eager flag's callback: print ``text`` and exit 0 (like a version option)."""

    def callback(ctx, param, value):
        if value and not ctx.resilient_parsing:
            click.echo(text)
            ctx.exit()

    return callback


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli', context_settings={'help_option_names': ['-h', '--help', '-?']})
    @click.option('-?', '--host', **_default(defaults, 'host', None))
    @click.option('--version', is_flag=True, is_eager=True, expose_value=False, callback=_exit_with('cli 1.0'))
    @click.option('--name', **_default(defaults, 'name', None))
    def cli(host, name):
        click.echo(f"host={host!r}")
        click.echo(f"name={name!r}")

    return cli


def invoke(args, env=None, default_map=None, defaults=None, plain=False):
    environ = {name: None for name in ENVVARS}
    environ.update(env or {})
    extra = {"default_map": default_map} if default_map else {}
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
    assert not any(out.startswith(('host=', 'name=')) for out in result.output.splitlines())


@rule('help_opt', 'eager', 'c001')
def test_help_opt_only_h_c001():
    result = invoke(['-h'])
    expect_exit(result, 'help', 'Show this message and exit.')


@rule('help_opt', 'eager', 'c002')
def test_help_opt_only_help_c002():
    result = invoke(['--help'])
    expect_exit(result, 'help', 'Show this message and exit.')


@rule('help_opt', 'eager', 'c003')
def test_help_opt_only_version_c003():
    result = invoke(['--version'])
    expect_exit(result, 'message', 'cli 1.0')


@rule('help_opt', 'eager-order', 'c004')
def test_help_opt_h_then_version_c004():
    result = invoke(['-h', '--version'])
    expect_exit(result, 'help', 'Show this message and exit.')


@rule('help_opt', 'eager-order', 'c005')
def test_help_opt_version_then_h_c005():
    result = invoke(['--version', '-h'])
    expect_exit(result, 'message', 'cli 1.0')


@rule('help_opt', 'eager-vs-value', 'c006')
def test_help_opt_help_after_value_c006():
    result = invoke(['--host', 'alpha', '-h'])
    expect_exit(result, 'help', 'Show this message and exit.')


@rule('help_opt', 'eager-vs-value', 'c007')
def test_help_opt_help_before_value_c007():
    result = invoke(['-h', '--host', 'alpha'])
    expect_exit(result, 'help', 'Show this message and exit.')


@rule('help_opt', 'help', 'h001')
def test_help_help_implicit_h001():
    cli = make_cli()
    ctx = click.Context(cli, **cli.context_settings)
    param = cli.get_help_option(ctx)
    assert param.get_help_record(ctx) == ('-h, --help', 'Show this message and exit.')


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {}, {'host': 'gamma', 'name': 'beta'}, {}, ["host='gamma'", "name='beta'"]),
    (['--host', 'delta', '--name', 'gamma'], {}, {'name': 'alpha'}, {}, ["host='delta'", "name='gamma'"]),
    (['--host', 'gamma'], {}, {'host': 'delta'}, {}, ["host='gamma'", 'name=None']),
    (['--host', 'beta', '--name', 'alpha'], {}, {'host': 'beta', 'name': 'gamma'}, {}, ["host='beta'", "name='alpha'"]),
    (['--name', 'gamma'], {}, {}, {}, ['host=None', "name='gamma'"]),
    ([], {}, {'name': 'alpha'}, {'host': 'alpha'}, ["host='alpha'", "name='alpha'"]),
    (['--host', 'gamma'], {}, {}, {'host': 'gamma', 'name': 'gamma'}, ["host='gamma'", "name='gamma'"]),
    (['--name', 'beta'], {}, {}, {}, ['host=None', "name='beta'"]),
    (['--name', 'delta', '--host', 'gamma'], {}, {}, {}, ["host='gamma'", "name='delta'"]),
    (['--name', 'alpha', '--host', 'beta'], {}, {'name': 'gamma'}, {}, ["host='beta'", "name='alpha'"]),
    (['--host', 'beta'], {}, {'host': 'beta'}, {'name': 'alpha', 'host': 'alpha'}, ["host='beta'", "name='alpha'"]),
    (['--host', 'gamma'], {}, {}, {}, ["host='gamma'", 'name=None']),
    (['--host', 'delta'], {}, {}, {}, ["host='delta'", 'name=None']),
    (['--name', 'delta'], {}, {}, {}, ['host=None', "name='delta'"]),
    (['--host', 'beta'], {}, {'name': 'delta', 'host': 'alpha'}, {'host': 'alpha'}, ["host='beta'", "name='delta'"]),
    (['--host', 'alpha'], {}, {}, {}, ["host='alpha'", 'name=None']),
    (['--host', 'gamma', '--name', 'beta'], {}, {}, {}, ["host='gamma'", "name='beta'"]),
    (['--host', 'beta'], {}, {}, {'name': 'delta'}, ["host='beta'", "name='delta'"]),
    (['--name', 'delta'], {}, {}, {'host': 'alpha'}, ["host='alpha'", "name='delta'"]),
    (['--name', 'alpha'], {}, {'host': 'alpha', 'name': 'alpha'}, {'name': 'delta'}, ["host='alpha'", "name='alpha'"]),
    (['--name', 'delta', '--host', 'gamma'], {}, {'name': 'gamma', 'host': 'alpha'}, {}, ["host='gamma'", "name='delta'"]),
    (['--host', 'alpha'], {}, {}, {'host': 'gamma'}, ["host='alpha'", 'name=None']),
    (['--name', 'gamma'], {}, {}, {'name': 'alpha'}, ['host=None', "name='gamma'"]),
    (['--host', 'gamma', '--name', 'delta'], {}, {}, {}, ["host='gamma'", "name='delta'"]),
    ([], {}, {'host': 'alpha'}, {'host': 'beta'}, ["host='alpha'", 'name=None']),
    ([], {}, {}, {'name': 'beta'}, ['host=None', "name='beta'"]),
    ([], {}, {'name': 'alpha'}, {'host': 'gamma'}, ["host='gamma'", "name='alpha'"]),
    (['--host', 'alpha'], {}, {'host': 'alpha'}, {'host': 'gamma'}, ["host='alpha'", 'name=None']),
    (['--name', 'delta'], {}, {'host': 'alpha'}, {}, ["host='alpha'", "name='delta'"]),
    ([], {}, {'host': 'delta'}, {'host': 'delta'}, ["host='delta'", 'name=None']),
    (['--name', 'alpha'], {}, {}, {'name': 'beta', 'host': 'gamma'}, ["host='gamma'", "name='alpha'"]),
    (['--host', 'beta'], {}, {}, {}, ["host='beta'", 'name=None']),
    ([], {}, {'name': 'gamma'}, {'name': 'gamma', 'host': 'delta'}, ["host='delta'", "name='gamma'"]),
    (['--host', 'alpha', '--name', 'delta'], {}, {}, {}, ["host='alpha'", "name='delta'"]),
    ([], {}, {}, {}, ['host=None', 'name=None']),
    (['--name', 'alpha'], {}, {'host': 'delta'}, {}, ["host='delta'", "name='alpha'"]),
    (['--name', 'alpha', '--host', 'beta'], {}, {}, {'name': 'alpha'}, ["host='beta'", "name='alpha'"]),
    ([], {}, {'host': 'gamma'}, {}, ["host='gamma'", 'name=None']),
    (['--name', 'alpha'], {}, {'name': 'delta'}, {'name': 'gamma'}, ['host=None', "name='alpha'"]),
    ([], {}, {'name': 'delta'}, {}, ['host=None', "name='delta'"]),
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
