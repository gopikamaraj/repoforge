"""Feature tests for percentage, generated from its IR by RepoForge (Phase 0).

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
    @click.argument('limit', type=click.Percentage(), **_default(defaults, 'limit', None))
    @click.option('--name', **_default(defaults, 'name', None))
    def cli(limit, name):
        click.echo(f"limit={limit!r}")
        click.echo(f"name={name!r}")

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
    assert not any(out.startswith(('limit=', 'name=')) for out in result.output.splitlines())


@rule('limit_src', 'single-source', 'c001')
@rule('limit_one_of', 'member', 'c001')
def test_limit_src_cli_only_c001():
    result = invoke(['red'])
    expect_ok(result, ["limit='red'", 'name=None'])


@rule('limit_src', 'source-pair', 'c002')
def test_limit_src_cli_and_config_c002():
    result = invoke(['red'], default_map={'limit': 'green'})
    expect_ok(result, ["limit='red'", 'name=None'])


@rule('limit_src', 'source-pair', 'c003')
def test_limit_src_cli_and_default_c003():
    result = invoke(['red'], defaults={'limit': 'blue'})
    expect_ok(result, ["limit='red'", 'name=None'])


@rule('limit_one_of', 'member', 'c004')
def test_limit_one_of_member_green_c004():
    result = invoke(['green'])
    expect_ok(result, ["limit='green'", 'name=None'])


@rule('limit_one_of', 'member', 'c005')
def test_limit_one_of_member_blue_c005():
    result = invoke(['blue'])
    expect_ok(result, ["limit='blue'", 'name=None'])


@rule('limit_one_of', 'outsider', 'c006')
def test_limit_one_of_outsider_c006():
    result = invoke(['zz-outsider'])
    expect_error(result, "Error: Invalid value for 'LIMIT': 'zz-outsider' is not an allowed value.")


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    (['red', '--name', 'alpha'], {}, {'limit': 'blue', 'name': 'alpha'}, {}, ["limit='red'", "name='alpha'"]),
    (['green'], {}, {}, {'limit': 'blue'}, ["limit='green'", 'name=None']),
    (['blue'], {}, {}, {}, ["limit='blue'", 'name=None']),
    (['blue'], {}, {}, {'name': 'alpha', 'limit': 'green'}, ["limit='blue'", "name='alpha'"]),
    (['--name', 'alpha', 'blue'], {}, {}, {}, ["limit='blue'", "name='alpha'"]),
    (['red'], {}, {'limit': 'green'}, {}, ["limit='red'", 'name=None']),
    (['--name', 'alpha', 'blue'], {}, {'limit': 'blue'}, {}, ["limit='blue'", "name='alpha'"]),
    (['green'], {}, {}, {}, ["limit='green'", 'name=None']),
    (['blue', '--name', 'alpha'], {}, {}, {}, ["limit='blue'", "name='alpha'"]),
    (['--name', 'alpha', 'green'], {}, {'name': 'alpha'}, {}, ["limit='green'", "name='alpha'"]),
    (['red'], {}, {}, {'name': 'alpha'}, ["limit='red'", "name='alpha'"]),
    (['red'], {}, {}, {}, ["limit='red'", 'name=None']),
    (['blue'], {}, {}, {'limit': 'blue'}, ["limit='blue'", 'name=None']),
    (['--name', 'alpha', 'blue'], {}, {}, {'limit': 'red'}, ["limit='blue'", "name='alpha'"]),
    (['blue', '--name', 'alpha'], {}, {}, {'name': 'alpha'}, ["limit='blue'", "name='alpha'"]),
    (['red', '--name', 'alpha'], {}, {}, {'name': 'alpha'}, ["limit='red'", "name='alpha'"]),
    (['--name', 'alpha', 'green'], {}, {'name': 'alpha'}, {'name': 'alpha'}, ["limit='green'", "name='alpha'"]),
    (['blue'], {}, {}, {'limit': 'red'}, ["limit='blue'", 'name=None']),
    (['red'], {}, {'limit': 'red'}, {}, ["limit='red'", 'name=None']),
    (['blue'], {}, {'limit': 'green'}, {}, ["limit='blue'", 'name=None']),
    (['--name', 'alpha', 'green'], {}, {'name': 'alpha'}, {'limit': 'green'}, ["limit='green'", "name='alpha'"]),
    (['green'], {}, {}, {'name': 'alpha'}, ["limit='green'", "name='alpha'"]),
    (['blue'], {}, {'name': 'alpha'}, {}, ["limit='blue'", "name='alpha'"]),
    (['blue'], {}, {'limit': 'red'}, {'limit': 'red'}, ["limit='blue'", 'name=None']),
    (['--name', 'alpha', 'green'], {}, {}, {'name': 'alpha'}, ["limit='green'", "name='alpha'"]),
    (['green'], {}, {'name': 'alpha'}, {}, ["limit='green'", "name='alpha'"]),
    (['green'], {}, {'limit': 'blue', 'name': 'alpha'}, {}, ["limit='green'", "name='alpha'"]),
    (['--name', 'alpha', 'blue'], {}, {}, {'name': 'alpha'}, ["limit='blue'", "name='alpha'"]),
    (['--name', 'alpha', 'blue'], {}, {'name': 'alpha'}, {}, ["limit='blue'", "name='alpha'"]),
    (['green', '--name', 'alpha'], {}, {'name': 'alpha'}, {}, ["limit='green'", "name='alpha'"]),
    (['green', '--name', 'alpha'], {}, {'limit': 'blue'}, {}, ["limit='green'", "name='alpha'"]),
    (['green'], {}, {'name': 'alpha'}, {'name': 'alpha'}, ["limit='green'", "name='alpha'"]),
    (['--name', 'alpha', 'red'], {}, {'name': 'alpha'}, {}, ["limit='red'", "name='alpha'"]),
    (['red', '--name', 'alpha'], {}, {'limit': 'red'}, {}, ["limit='red'", "name='alpha'"]),
    (['red'], {}, {'limit': 'blue'}, {'limit': 'red'}, ["limit='red'", 'name=None']),
    (['red'], {}, {'limit': 'blue'}, {'name': 'alpha'}, ["limit='red'", "name='alpha'"]),
    (['--name', 'alpha', 'green'], {}, {}, {'limit': 'red'}, ["limit='green'", "name='alpha'"]),
    (['blue'], {}, {'limit': 'blue', 'name': 'alpha'}, {'limit': 'green', 'name': 'alpha'}, ["limit='blue'", "name='alpha'"]),
    (['green', '--name', 'alpha'], {}, {}, {}, ["limit='green'", "name='alpha'"]),
    (['green'], {}, {}, {'limit': 'red'}, ["limit='green'", 'name=None']),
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
