"""Feature tests for strip-value, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ('APP_TOKEN',)


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli', context_settings={**{}, **({} if plain else {'strip_value': True})})
    @click.option('--token', envvar='APP_TOKEN', **_default(defaults, 'token', None))
    @click.option('--count', type=int, **_default(defaults, 'count', None))
    def cli(token, count):
        click.echo(f"token={token!r}")
        click.echo(f"count={count!r}")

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
    assert not any(out.startswith(('token=', 'count=')) for out in result.output.splitlines())


@rule('token_src', 'single-source', 'c001')
def test_token_src_cli_only_c001():
    result = invoke(['--token', 'alpha'])
    expect_ok(result, ["token='alpha'", 'count=None'])


@rule('token_src', 'single-source', 'c002')
def test_token_src_env_only_c002():
    result = invoke([], env={'APP_TOKEN': 'beta'})
    expect_ok(result, ["token='beta'", 'count=None'])


@rule('token_src', 'single-source', 'c003')
def test_token_src_config_only_c003():
    result = invoke([], default_map={'token': 'gamma'})
    expect_ok(result, ["token='gamma'", 'count=None'])


@rule('token_src', 'single-source', 'c004')
def test_token_src_default_only_c004():
    result = invoke([], defaults={'token': 'delta'})
    expect_ok(result, ["token='delta'", 'count=None'])


@rule('token_src', 'source-pair', 'c005')
def test_token_src_cli_and_env_c005():
    result = invoke(['--token', 'alpha'], env={'APP_TOKEN': 'beta'})
    expect_ok(result, ["token='alpha'", 'count=None'])


@rule('token_src', 'source-pair', 'c006')
def test_token_src_cli_and_config_c006():
    result = invoke(['--token', 'alpha'], default_map={'token': 'gamma'})
    expect_ok(result, ["token='alpha'", 'count=None'])


@rule('token_src', 'source-pair', 'c007')
def test_token_src_cli_and_default_c007():
    result = invoke(['--token', 'alpha'], defaults={'token': 'delta'})
    expect_ok(result, ["token='alpha'", 'count=None'])


@rule('token_src', 'source-pair', 'c008')
def test_token_src_env_and_config_c008():
    result = invoke([], env={'APP_TOKEN': 'beta'}, default_map={'token': 'gamma'})
    expect_ok(result, ["token='beta'", 'count=None'])


@rule('token_src', 'source-pair', 'c009')
def test_token_src_env_and_default_c009():
    result = invoke([], env={'APP_TOKEN': 'beta'}, defaults={'token': 'delta'})
    expect_ok(result, ["token='beta'", 'count=None'])


@rule('token_src', 'source-pair', 'c010')
def test_token_src_config_and_default_c010():
    result = invoke([], default_map={'token': 'gamma'}, defaults={'token': 'delta'})
    expect_ok(result, ["token='gamma'", 'count=None'])


@rule('token_strip', 'padded', 'c011')
def test_token_strip_padded_c011():
    result = invoke(['--token', '  padded  '])
    expect_ok(result, ["token='padded'", 'count=None'])


@rule('token_strip', 'guard', 'c012')
def test_guard_token_strip_without_keyword_padded_c012():
    result = invoke(['--token', '  padded  '], plain=True)
    expect_ok(result, ["token='  padded  '", 'count=None'])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {'APP_TOKEN': 'alpha'}, {}, {'token': 'delta'}, ["token='alpha'", 'count=None']),
    ([], {}, {'token': 'gamma', 'count': '3'}, {}, ["token='gamma'", 'count=3']),
    (['--count', '3'], {}, {}, {'count': '3', 'token': 'delta'}, ["token='delta'", 'count=3']),
    (['--token', 'beta', '--count', '1'], {}, {'token': 'beta'}, {}, ["token='beta'", 'count=1']),
    (['--count', '1'], {}, {}, {'token': 'gamma', 'count': '3'}, ["token='gamma'", 'count=1']),
    (['--token', 'delta'], {}, {'count': '2'}, {'token': 'alpha'}, ["token='delta'", 'count=2']),
    ([], {}, {'token': 'delta', 'count': '1'}, {}, ["token='delta'", 'count=1']),
    ([], {}, {'token': 'alpha', 'count': '3'}, {'count': '3'}, ["token='alpha'", 'count=3']),
    ([], {}, {'count': '2', 'token': 'gamma'}, {}, ["token='gamma'", 'count=2']),
    ([], {}, {'token': 'alpha'}, {}, ["token='alpha'", 'count=None']),
    (['--count', '2'], {}, {'token': 'delta'}, {}, ["token='delta'", 'count=2']),
    (['--count', '2'], {}, {}, {}, ['token=None', 'count=2']),
    (['--count', '2'], {}, {}, {'count': '2'}, ['token=None', 'count=2']),
    (['--count', '3', '--token', 'alpha'], {}, {}, {}, ["token='alpha'", 'count=3']),
    ([], {}, {'count': '5'}, {'token': 'delta', 'count': '1'}, ["token='delta'", 'count=5']),
    (['--token', 'beta'], {}, {'token': 'gamma'}, {}, ["token='beta'", 'count=None']),
    ([], {}, {}, {}, ['token=None', 'count=None']),
    ([], {'APP_TOKEN': 'beta'}, {'token': 'beta', 'count': '3'}, {'count': '5'}, ["token='beta'", 'count=3']),
    (['--count', '2', '--token', 'alpha'], {}, {}, {}, ["token='alpha'", 'count=2']),
    (['--token', 'gamma'], {}, {}, {}, ["token='gamma'", 'count=None']),
    ([], {}, {}, {'token': 'delta'}, ["token='delta'", 'count=None']),
    (['--token', 'delta'], {}, {}, {'count': '5'}, ["token='delta'", 'count=5']),
    (['--token', 'delta'], {}, {}, {}, ["token='delta'", 'count=None']),
    (['--count', '3'], {}, {}, {}, ['token=None', 'count=3']),
    (['--count', '5'], {}, {}, {}, ['token=None', 'count=5']),
    (['--count', '3'], {}, {'token': 'beta'}, {'token': 'gamma'}, ["token='beta'", 'count=3']),
    ([], {}, {}, {'token': 'alpha', 'count': '5'}, ["token='alpha'", 'count=5']),
    (['--token', 'beta'], {}, {'count': '5'}, {}, ["token='beta'", 'count=5']),
    (['--token', 'alpha'], {}, {'count': '2'}, {}, ["token='alpha'", 'count=2']),
    (['--token', 'beta'], {'APP_TOKEN': 'delta'}, {'count': '2'}, {}, ["token='beta'", 'count=2']),
    (['--count', '1'], {'APP_TOKEN': 'gamma'}, {}, {'token': 'gamma'}, ["token='gamma'", 'count=1']),
    (['--token', 'beta'], {}, {}, {}, ["token='beta'", 'count=None']),
    (['--count', '1'], {}, {}, {}, ['token=None', 'count=1']),
    (['--count', '2'], {'APP_TOKEN': 'beta'}, {'token': 'alpha'}, {}, ["token='beta'", 'count=2']),
    (['--count', '1'], {}, {'count': '3'}, {}, ['token=None', 'count=1']),
    (['--token', 'delta', '--count', '3'], {}, {}, {}, ["token='delta'", 'count=3']),
    (['--count', '3'], {'APP_TOKEN': 'gamma'}, {'count': '3'}, {'token': 'delta'}, ["token='gamma'", 'count=3']),
    ([], {}, {'token': 'gamma'}, {'token': 'beta'}, ["token='gamma'", 'count=None']),
    (['--token', 'delta'], {}, {'count': '3'}, {'count': '1'}, ["token='delta'", 'count=3']),
    ([], {'APP_TOKEN': 'delta'}, {'token': 'delta'}, {}, ["token='delta'", 'count=None']),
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
