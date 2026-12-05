"""Feature tests for trim-value-min-size-value-regex, generated from its IR by RepoForge (Phase 0).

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

    @click.command(name='cli')
    @click.option('--token', type=click.Path(**({} if plain else {'trim_value': True, 'min_size': 3, 'value_regex': '[a-z0-9]+'})), envvar='APP_TOKEN', **_default(defaults, 'token', None))
    @click.option('--name', **_default(defaults, 'name', None))
    def cli(token, name):
        click.echo(f"token={token!r}")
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
    assert not any(out.startswith(('token=', 'name=')) for out in result.output.splitlines())


@rule('token_src', 'single-source', 'c001')
def test_token_src_cli_only_c001():
    result = invoke(['--token', 'alpha'])
    expect_ok(result, ["token='alpha'", 'name=None'])


@rule('token_src', 'single-source', 'c002')
def test_token_src_env_only_c002():
    result = invoke([], env={'APP_TOKEN': 'beta'})
    expect_ok(result, ["token='beta'", 'name=None'])


@rule('token_src', 'single-source', 'c003')
def test_token_src_config_only_c003():
    result = invoke([], default_map={'token': 'gamma'})
    expect_ok(result, ["token='gamma'", 'name=None'])


@rule('token_src', 'single-source', 'c004')
def test_token_src_default_only_c004():
    result = invoke([], defaults={'token': 'delta'})
    expect_ok(result, ["token='delta'", 'name=None'])


@rule('token_src', 'source-pair', 'c005')
def test_token_src_cli_and_env_c005():
    result = invoke(['--token', 'alpha'], env={'APP_TOKEN': 'beta'})
    expect_ok(result, ["token='alpha'", 'name=None'])


@rule('token_src', 'source-pair', 'c006')
def test_token_src_cli_and_config_c006():
    result = invoke(['--token', 'alpha'], default_map={'token': 'gamma'})
    expect_ok(result, ["token='alpha'", 'name=None'])


@rule('token_src', 'source-pair', 'c007')
def test_token_src_cli_and_default_c007():
    result = invoke(['--token', 'alpha'], defaults={'token': 'delta'})
    expect_ok(result, ["token='alpha'", 'name=None'])


@rule('token_src', 'source-pair', 'c008')
def test_token_src_env_and_config_c008():
    result = invoke([], env={'APP_TOKEN': 'beta'}, default_map={'token': 'gamma'})
    expect_ok(result, ["token='beta'", 'name=None'])


@rule('token_src', 'source-pair', 'c009')
def test_token_src_env_and_default_c009():
    result = invoke([], env={'APP_TOKEN': 'beta'}, defaults={'token': 'delta'})
    expect_ok(result, ["token='beta'", 'name=None'])


@rule('token_src', 'source-pair', 'c010')
def test_token_src_config_and_default_c010():
    result = invoke([], default_map={'token': 'gamma'}, defaults={'token': 'delta'})
    expect_ok(result, ["token='gamma'", 'name=None'])


@rule('token_strip', 'padded', 'c011')
def test_token_strip_padded_c011():
    result = invoke(['--token', '  padded  '])
    expect_ok(result, ["token='padded'", 'name=None'])


@rule('token_length_min', 'min-n-1', 'c012')
def test_token_length_min_min_2_chars_c012():
    result = invoke(['--token', 'ab'])
    expect_error(result, "Error: Invalid value for '--token': got 2 characters or items, but at least 3 are required.")


@rule('token_length_min', 'min-n', 'c013')
def test_token_length_min_min_3_chars_c013():
    result = invoke(['--token', 'abc'])
    expect_ok(result, ["token='abc'", 'name=None'])


@rule('token_length_min', 'min-n+1', 'c014')
def test_token_length_min_min_4_chars_c014():
    result = invoke(['--token', 'abcd'])
    expect_ok(result, ["token='abcd'", 'name=None'])


@rule('token_length_min', 'min-padded', 'c015')
def test_token_length_min_min_padded_2_chars_c015():
    result = invoke(['--token', '  qq  '])
    expect_error(result, "Error: Invalid value for '--token': got 2 characters or items, but at least 3 are required.")


@rule('token_length_min', 'min-padded-env', 'c016')
def test_token_length_min_min_padded_env_c016():
    result = invoke([], env={'APP_TOKEN': '  qq  '})
    expect_error(result, "Error: Invalid value for '--token': got 2 characters or items, but at least 3 are required.")


@rule('token_pattern', 'mismatch', 'c017')
def test_token_pattern_mismatch_c017():
    result = invoke(['--token', '!!!'])
    expect_error(result, "Error: Invalid value for '--token': the value does not match the required pattern.")


@rule('token_length_min', 'guard', 'c018')
def test_guard_token_length_min_without_keyword_min_2_chars_c018():
    result = invoke(['--token', 'ab'], plain=True)
    expect_ok(result, ["token='ab'", 'name=None'])


@rule('token_length_min', 'guard', 'c019')
def test_guard_token_length_min_without_keyword_min_padded_2_chars_c019():
    result = invoke(['--token', '  qq  '], plain=True)
    expect_ok(result, ["token='  qq  '", 'name=None'])


@rule('token_length_min', 'guard', 'c020')
def test_guard_token_length_min_without_keyword_min_padded_env_c020():
    result = invoke([], env={'APP_TOKEN': '  qq  '}, plain=True)
    expect_ok(result, ["token='  qq  '", 'name=None'])


@rule('token_strip', 'guard', 'c021')
def test_guard_token_strip_without_keyword_padded_c021():
    result = invoke(['--token', '  padded  '], plain=True)
    expect_ok(result, ["token='  padded  '", 'name=None'])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {'APP_TOKEN': 'alpha'}, {}, {'token': 'delta'}, ["token='alpha'", 'name=None']),
    ([], {}, {'token': 'gamma', 'name': 'gamma'}, {}, ["token='gamma'", "name='gamma'"]),
    (['--name', 'gamma'], {}, {}, {'name': 'gamma', 'token': 'delta'}, ["token='delta'", "name='gamma'"]),
    (['--token', 'beta', '--name', 'alpha'], {}, {'token': 'beta'}, {}, ["token='beta'", "name='alpha'"]),
    (['--name', 'alpha'], {}, {}, {'token': 'gamma', 'name': 'gamma'}, ["token='gamma'", "name='alpha'"]),
    (['--token', 'delta'], {}, {'name': 'beta'}, {'token': 'alpha'}, ["token='delta'", "name='beta'"]),
    ([], {}, {'token': 'delta', 'name': 'alpha'}, {}, ["token='delta'", "name='alpha'"]),
    ([], {}, {'token': 'alpha', 'name': 'gamma'}, {'name': 'gamma'}, ["token='alpha'", "name='gamma'"]),
    ([], {}, {'name': 'beta', 'token': 'gamma'}, {}, ["token='gamma'", "name='beta'"]),
    ([], {}, {'token': 'alpha'}, {}, ["token='alpha'", 'name=None']),
    (['--name', 'beta'], {}, {'token': 'delta'}, {}, ["token='delta'", "name='beta'"]),
    (['--name', 'beta'], {}, {}, {}, ['token=None', "name='beta'"]),
    (['--name', 'beta'], {}, {}, {'name': 'beta'}, ['token=None', "name='beta'"]),
    (['--name', 'gamma', '--token', 'alpha'], {}, {}, {}, ["token='alpha'", "name='gamma'"]),
    ([], {}, {'name': 'delta'}, {'token': 'delta', 'name': 'alpha'}, ["token='delta'", "name='delta'"]),
    (['--token', 'beta'], {}, {'token': 'gamma'}, {}, ["token='beta'", 'name=None']),
    ([], {}, {}, {}, ['token=None', 'name=None']),
    ([], {'APP_TOKEN': 'beta'}, {'token': 'beta', 'name': 'gamma'}, {'name': 'delta'}, ["token='beta'", "name='gamma'"]),
    (['--name', 'beta', '--token', 'alpha'], {}, {}, {}, ["token='alpha'", "name='beta'"]),
    (['--token', 'gamma'], {}, {}, {}, ["token='gamma'", 'name=None']),
    ([], {}, {}, {'token': 'delta'}, ["token='delta'", 'name=None']),
    (['--token', 'delta'], {}, {}, {'name': 'delta'}, ["token='delta'", "name='delta'"]),
    (['--token', 'delta'], {}, {}, {}, ["token='delta'", 'name=None']),
    (['--name', 'gamma'], {}, {}, {}, ['token=None', "name='gamma'"]),
    (['--name', 'delta'], {}, {}, {}, ['token=None', "name='delta'"]),
    (['--name', 'gamma'], {}, {'token': 'beta'}, {'token': 'gamma'}, ["token='beta'", "name='gamma'"]),
    ([], {}, {}, {'token': 'alpha', 'name': 'delta'}, ["token='alpha'", "name='delta'"]),
    (['--token', 'beta'], {}, {'name': 'delta'}, {}, ["token='beta'", "name='delta'"]),
    (['--token', 'alpha'], {}, {'name': 'beta'}, {}, ["token='alpha'", "name='beta'"]),
    (['--token', 'beta'], {'APP_TOKEN': 'delta'}, {'name': 'beta'}, {}, ["token='beta'", "name='beta'"]),
    (['--name', 'alpha'], {'APP_TOKEN': 'gamma'}, {}, {'token': 'gamma'}, ["token='gamma'", "name='alpha'"]),
    (['--token', 'beta'], {}, {}, {}, ["token='beta'", 'name=None']),
    (['--name', 'alpha'], {}, {}, {}, ['token=None', "name='alpha'"]),
    (['--name', 'beta'], {'APP_TOKEN': 'beta'}, {'token': 'alpha'}, {}, ["token='beta'", "name='beta'"]),
    (['--name', 'alpha'], {}, {'name': 'gamma'}, {}, ['token=None', "name='alpha'"]),
    (['--token', 'delta', '--name', 'gamma'], {}, {}, {}, ["token='delta'", "name='gamma'"]),
    (['--name', 'gamma'], {'APP_TOKEN': 'gamma'}, {'name': 'gamma'}, {'token': 'delta'}, ["token='gamma'", "name='gamma'"]),
    ([], {}, {'token': 'gamma'}, {'token': 'beta'}, ["token='gamma'", 'name=None']),
    (['--token', 'delta'], {}, {'name': 'gamma'}, {'name': 'alpha'}, ["token='delta'", "name='gamma'"]),
    ([], {'APP_TOKEN': 'delta'}, {'token': 'delta'}, {}, ["token='delta'", 'name=None']),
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
