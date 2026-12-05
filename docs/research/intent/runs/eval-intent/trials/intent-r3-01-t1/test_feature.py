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


ENVVARS = ('APP_LIMIT',)


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.option('--limit', type=click.Percentage(), envvar='APP_LIMIT', **_default(defaults, 'limit', None))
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
    result = invoke(['--limit', 'red'])
    expect_ok(result, ["limit='red'", 'name=None'])


@rule('limit_src', 'single-source', 'c002')
def test_limit_src_env_only_c002():
    result = invoke([], env={'APP_LIMIT': 'green'})
    expect_ok(result, ["limit='green'", 'name=None'])


@rule('limit_src', 'single-source', 'c003')
def test_limit_src_config_only_c003():
    result = invoke([], default_map={'limit': 'blue'})
    expect_ok(result, ["limit='blue'", 'name=None'])


@rule('limit_src', 'single-source', 'c004')
def test_limit_src_default_only_c004():
    result = invoke([], defaults={'limit': 'red'})
    expect_ok(result, ["limit='red'", 'name=None'])


@rule('limit_src', 'source-pair', 'c005')
def test_limit_src_cli_and_env_c005():
    result = invoke(['--limit', 'red'], env={'APP_LIMIT': 'green'})
    expect_ok(result, ["limit='red'", 'name=None'])


@rule('limit_src', 'source-pair', 'c006')
def test_limit_src_cli_and_config_c006():
    result = invoke(['--limit', 'red'], default_map={'limit': 'blue'})
    expect_ok(result, ["limit='red'", 'name=None'])


@rule('limit_src', 'source-pair', 'c007')
def test_limit_src_cli_and_default_c007():
    result = invoke(['--limit', 'red'], defaults={'limit': 'red'})
    expect_ok(result, ["limit='red'", 'name=None'])


@rule('limit_src', 'source-pair', 'c008')
def test_limit_src_env_and_config_c008():
    result = invoke([], env={'APP_LIMIT': 'green'}, default_map={'limit': 'blue'})
    expect_ok(result, ["limit='green'", 'name=None'])


@rule('limit_src', 'source-pair', 'c009')
def test_limit_src_env_and_default_c009():
    result = invoke([], env={'APP_LIMIT': 'green'}, defaults={'limit': 'red'})
    expect_ok(result, ["limit='green'", 'name=None'])


@rule('limit_src', 'source-pair', 'c010')
def test_limit_src_config_and_default_c010():
    result = invoke([], default_map={'limit': 'blue'}, defaults={'limit': 'red'})
    expect_ok(result, ["limit='blue'", 'name=None'])


@rule('name_src', 'single-source', 'c011')
def test_name_src_cli_only_c011():
    result = invoke(['--name', 'alpha'])
    expect_ok(result, ['limit=None', "name='alpha'"])


@rule('name_src', 'single-source', 'c012')
def test_name_src_config_only_c012():
    result = invoke([], default_map={'name': 'beta'})
    expect_ok(result, ['limit=None', "name='beta'"])


@rule('name_src', 'single-source', 'c013')
def test_name_src_default_only_c013():
    result = invoke([], defaults={'name': 'gamma'})
    expect_ok(result, ['limit=None', "name='gamma'"])


@rule('name_src', 'source-pair', 'c014')
def test_name_src_cli_and_config_c014():
    result = invoke(['--name', 'alpha'], default_map={'name': 'beta'})
    expect_ok(result, ['limit=None', "name='alpha'"])


@rule('name_src', 'source-pair', 'c015')
def test_name_src_cli_and_default_c015():
    result = invoke(['--name', 'alpha'], defaults={'name': 'gamma'})
    expect_ok(result, ['limit=None', "name='alpha'"])


@rule('name_src', 'source-pair', 'c016')
def test_name_src_config_and_default_c016():
    result = invoke([], default_map={'name': 'beta'}, defaults={'name': 'gamma'})
    expect_ok(result, ['limit=None', "name='beta'"])


@rule('limit_one_of', 'member', 'c017')
def test_limit_one_of_member_green_c017():
    result = invoke(['--limit', 'green'])
    expect_ok(result, ["limit='green'", 'name=None'])


@rule('limit_one_of', 'member', 'c018')
def test_limit_one_of_member_blue_c018():
    result = invoke(['--limit', 'blue'])
    expect_ok(result, ["limit='blue'", 'name=None'])


@rule('limit_one_of', 'outsider', 'c019')
def test_limit_one_of_outsider_c019():
    result = invoke(['--limit', 'zz-outsider'])
    expect_error(result, "Error: Invalid value for '--limit': 'zz-outsider' is not an allowed value.")


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {'APP_LIMIT': 'red'}, {}, {'limit': 'green'}, ["limit='red'", 'name=None']),
    ([], {}, {'limit': 'blue'}, {'name': 'delta'}, ["limit='blue'", "name='delta'"]),
    (['--name', 'gamma'], {}, {}, {'name': 'gamma', 'limit': 'green'}, ["limit='green'", "name='gamma'"]),
    (['--limit', 'red', '--name', 'delta'], {}, {'limit': 'blue', 'name': 'delta'}, {}, ["limit='red'", "name='delta'"]),
    ([], {}, {'name': 'alpha'}, {'limit': 'blue'}, ["limit='blue'", "name='alpha'"]),
    ([], {}, {'name': 'delta'}, {}, ['limit=None', "name='delta'"]),
    (['--name', 'gamma'], {}, {'limit': 'blue', 'name': 'delta'}, {'limit': 'blue'}, ["limit='blue'", "name='gamma'"]),
    (['--limit', 'green'], {}, {}, {'limit': 'blue'}, ["limit='green'", 'name=None']),
    (['--limit', 'blue'], {}, {}, {}, ["limit='blue'", 'name=None']),
    ([], {}, {'name': 'gamma'}, {}, ['limit=None', "name='gamma'"]),
    (['--name', 'delta'], {}, {}, {}, ['limit=None', "name='delta'"]),
    ([], {}, {'limit': 'blue', 'name': 'delta'}, {}, ["limit='blue'", "name='delta'"]),
    (['--limit', 'blue'], {}, {}, {'name': 'gamma', 'limit': 'green'}, ["limit='blue'", "name='gamma'"]),
    (['--name', 'beta'], {}, {}, {'name': 'beta'}, ['limit=None', "name='beta'"]),
    (['--name', 'gamma', '--limit', 'blue'], {'APP_LIMIT': 'blue'}, {}, {}, ["limit='blue'", "name='gamma'"]),
    ([], {}, {'name': 'delta'}, {'limit': 'green', 'name': 'alpha'}, ["limit='green'", "name='delta'"]),
    (['--limit', 'red'], {}, {'limit': 'green'}, {}, ["limit='red'", 'name=None']),
    ([], {}, {}, {}, ['limit=None', 'name=None']),
    (['--name', 'gamma'], {'APP_LIMIT': 'blue'}, {}, {'limit': 'red'}, ["limit='blue'", "name='gamma'"]),
    (['--name', 'beta', '--limit', 'blue'], {'APP_LIMIT': 'red'}, {}, {}, ["limit='blue'", "name='beta'"]),
    (['--limit', 'green'], {}, {}, {}, ["limit='green'", 'name=None']),
    ([], {}, {}, {'limit': 'blue'}, ["limit='blue'", 'name=None']),
    (['--name', 'gamma'], {}, {}, {'name': 'gamma'}, ['limit=None', "name='gamma'"]),
    (['--name', 'alpha'], {'APP_LIMIT': 'blue'}, {}, {}, ["limit='blue'", "name='alpha'"]),
    (['--name', 'delta'], {'APP_LIMIT': 'green'}, {}, {}, ["limit='green'", "name='delta'"]),
    (['--limit', 'red'], {}, {'name': 'beta'}, {'name': 'gamma'}, ["limit='red'", "name='beta'"]),
    (['--name', 'delta'], {'APP_LIMIT': 'blue'}, {}, {}, ["limit='blue'", "name='delta'"]),
    (['--limit', 'blue'], {}, {}, {'name': 'beta'}, ["limit='blue'", "name='beta'"]),
    (['--name', 'beta'], {}, {}, {'limit': 'blue'}, ["limit='blue'", "name='beta'"]),
    (['--name', 'delta'], {}, {'limit': 'red', 'name': 'gamma'}, {}, ["limit='red'", "name='delta'"]),
    ([], {}, {}, {'name': 'delta', 'limit': 'blue'}, ["limit='blue'", "name='delta'"]),
    (['--name', 'gamma', '--limit', 'red'], {}, {'limit': 'red'}, {}, ["limit='red'", "name='gamma'"]),
    ([], {'APP_LIMIT': 'red'}, {'name': 'delta'}, {'limit': 'blue'}, ["limit='red'", "name='delta'"]),
    (['--limit', 'blue'], {}, {'limit': 'blue'}, {'limit': 'green', 'name': 'alpha'}, ["limit='blue'", "name='alpha'"]),
    (['--limit', 'blue'], {}, {}, {'limit': 'blue'}, ["limit='blue'", 'name=None']),
    (['--limit', 'blue', '--name', 'beta'], {}, {}, {'limit': 'blue', 'name': 'delta'}, ["limit='blue'", "name='beta'"]),
    (['--name', 'beta', '--limit', 'blue'], {'APP_LIMIT': 'blue'}, {'limit': 'green'}, {'limit': 'green'}, ["limit='blue'", "name='beta'"]),
    ([], {}, {}, {'name': 'delta'}, ['limit=None', "name='delta'"]),
    (['--limit', 'blue', '--name', 'alpha'], {}, {}, {'limit': 'blue', 'name': 'beta'}, ["limit='blue'", "name='alpha'"]),
    (['--limit', 'blue'], {}, {}, {'limit': 'red'}, ["limit='blue'", 'name=None']),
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
