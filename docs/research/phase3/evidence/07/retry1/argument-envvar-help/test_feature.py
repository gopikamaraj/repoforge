"""Feature tests for argument-envvar-help, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ('APP_TARGET', 'APP_PORT')


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.argument('target', help='Target host.', envvar='APP_TARGET', **_default(defaults, 'target', None), **({} if plain else {'show_envvar': True}))
    @click.argument('port', type=int, help='Port.', envvar='APP_PORT', **_default(defaults, 'port', None))
    def cli(target, port):
        click.echo(f"target={target!r}")
        click.echo(f"port={port!r}")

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
    assert not any(out.startswith(('target=', 'port=')) for out in result.output.splitlines())


@rule('help_names', 'help', 'h001')
def test_help_target_plain_h001():
    cli = make_cli()
    ctx = click.Context(cli)
    param = cli.params[0]
    assert param.get_help_record(ctx) == ('TARGET', 'Target host.  [env var: APP_TARGET]')


@rule('help_names', 'help-direct', 'h001')
def test_help_target_plain_h001_direct():
    ctx = click.Context(click.Command('cli'))
    assert click.Argument(['target'], help='Target host.', envvar='APP_TARGET', show_envvar=True).get_help_record(ctx) == ('TARGET', 'Target host.  [env var: APP_TARGET]')


@rule('help_names', 'help', 'h002')
def test_help_port_plain_h002():
    cli = make_cli()
    ctx = click.Context(cli)
    param = cli.params[1]
    assert param.get_help_record(ctx) == ('PORT', 'Port.')


@rule('help_names', 'help-direct', 'h002')
def test_help_port_plain_h002_direct():
    ctx = click.Context(click.Command('cli'))
    assert click.Argument(['port'], type=int, help='Port.', envvar='APP_PORT').get_help_record(ctx) == ('PORT', 'Port.')


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    (['alpha', '1'], {}, {'target': 'alpha'}, {'target': 'alpha'}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {'APP_PORT': '1'}, {}, {}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {}, {}, {'target': 'alpha'}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {'APP_PORT': '1'}, {'target': 'alpha'}, {}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {'APP_TARGET': 'alpha', 'APP_PORT': '1'}, {}, {'target': 'alpha'}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {'APP_TARGET': 'alpha'}, {'port': '1'}, {'target': 'alpha', 'port': '1'}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {}, {}, {}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {}, {}, {'port': '1'}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {'APP_TARGET': 'alpha'}, {'target': 'alpha'}, {}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {'APP_PORT': '1'}, {}, {'target': 'alpha'}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {'APP_PORT': '1'}, {'target': 'alpha'}, {'target': 'alpha'}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {}, {'target': 'alpha'}, {}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {'APP_TARGET': 'alpha'}, {'target': 'alpha', 'port': '1'}, {'port': '1'}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {'APP_TARGET': 'alpha'}, {}, {'port': '1'}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {'APP_TARGET': 'alpha'}, {}, {}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {'APP_TARGET': 'alpha', 'APP_PORT': '1'}, {'target': 'alpha', 'port': '1'}, {'port': '1'}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {}, {'port': '1'}, {'port': '1'}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {}, {}, {'target': 'alpha', 'port': '1'}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {'APP_PORT': '1'}, {'port': '1'}, {'target': 'alpha'}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {'APP_PORT': '1'}, {}, {'port': '1'}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {}, {'port': '1'}, {}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {'APP_TARGET': 'alpha'}, {'port': '1'}, {'port': '1'}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {'APP_TARGET': 'alpha'}, {'port': '1'}, {}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {'APP_PORT': '1'}, {'target': 'alpha', 'port': '1'}, {}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {}, {'port': '1'}, {'target': 'alpha'}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {'APP_TARGET': 'alpha', 'APP_PORT': '1'}, {'port': '1'}, {'target': 'alpha', 'port': '1'}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {'APP_PORT': '1'}, {'port': '1'}, {}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {'APP_PORT': '1'}, {'target': 'alpha'}, {'port': '1'}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {'APP_PORT': '1'}, {'target': 'alpha'}, {'target': 'alpha', 'port': '1'}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {'APP_TARGET': 'alpha', 'APP_PORT': '1'}, {}, {}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {}, {'target': 'alpha'}, {'port': '1'}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {'APP_TARGET': 'alpha'}, {}, {'target': 'alpha'}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {'APP_TARGET': 'alpha'}, {'target': 'alpha'}, {'port': '1'}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {'APP_PORT': '1'}, {'port': '1'}, {'target': 'alpha', 'port': '1'}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {}, {'target': 'alpha'}, {'target': 'alpha', 'port': '1'}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {'APP_PORT': '1'}, {}, {'target': 'alpha', 'port': '1'}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {'APP_PORT': '1'}, {'port': '1'}, {'port': '1'}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {'APP_TARGET': 'alpha'}, {'target': 'alpha'}, {'target': 'alpha'}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {'APP_TARGET': 'alpha', 'APP_PORT': '1'}, {'port': '1'}, {}, ["target='alpha'", 'port=1']),
    (['alpha', '1'], {'APP_TARGET': 'alpha', 'APP_PORT': '1'}, {}, {'target': 'alpha', 'port': '1'}, ["target='alpha'", 'port=1']),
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
