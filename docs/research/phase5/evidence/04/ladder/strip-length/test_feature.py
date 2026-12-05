"""Feature tests for strip-length, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ('APP_USER',)


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.option('-u', '--user', envvar='APP_USER', **_default(defaults, 'user', '  guest  '), **({} if plain else {'strip_whitespace': True, 'min_length': 3}))
    @click.option('--tag', **_default(defaults, 'tag', ' x '))
    def cli(user, tag):
        click.echo(f"user={user!r}")
        click.echo(f"tag={tag!r}")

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
    assert not any(out.startswith(('user=', 'tag=')) for out in result.output.splitlines())


@rule('u_src', 'single-source', 'c001')
def test_u_src_cli_only_c001():
    result = invoke(['--user', 'alpha'])
    expect_ok(result, ["user='alpha'", "tag=' x '"])


@rule('u_src', 'single-source', 'c002')
def test_u_src_env_only_c002():
    result = invoke([], env={'APP_USER': 'beta'})
    expect_ok(result, ["user='beta'", "tag=' x '"])


@rule('u_src', 'single-source', 'c003')
def test_u_src_config_only_c003():
    result = invoke([], default_map={'user': 'gamma'})
    expect_ok(result, ["user='gamma'", "tag=' x '"])


@rule('u_src', 'single-source', 'c004')
def test_u_src_default_only_c004():
    result = invoke([], defaults={'user': 'delta'})
    expect_ok(result, ["user='delta'", "tag=' x '"])


@rule('u_src', 'source-pair', 'c005')
def test_u_src_cli_and_env_c005():
    result = invoke(['--user', 'alpha'], env={'APP_USER': 'beta'})
    expect_ok(result, ["user='alpha'", "tag=' x '"])


@rule('u_src', 'source-pair', 'c006')
def test_u_src_cli_and_config_c006():
    result = invoke(['--user', 'alpha'], default_map={'user': 'gamma'})
    expect_ok(result, ["user='alpha'", "tag=' x '"])


@rule('u_src', 'source-pair', 'c007')
def test_u_src_cli_and_default_c007():
    result = invoke(['--user', 'alpha'], defaults={'user': 'delta'})
    expect_ok(result, ["user='alpha'", "tag=' x '"])


@rule('u_src', 'source-pair', 'c008')
def test_u_src_env_and_config_c008():
    result = invoke([], env={'APP_USER': 'beta'}, default_map={'user': 'gamma'})
    expect_ok(result, ["user='beta'", "tag=' x '"])


@rule('u_src', 'source-pair', 'c009')
def test_u_src_env_and_default_c009():
    result = invoke([], env={'APP_USER': 'beta'}, defaults={'user': 'delta'})
    expect_ok(result, ["user='beta'", "tag=' x '"])


@rule('u_src', 'source-pair', 'c010')
def test_u_src_config_and_default_c010():
    result = invoke([], default_map={'user': 'gamma'}, defaults={'user': 'delta'})
    expect_ok(result, ["user='gamma'", "tag=' x '"])


@rule('u_strip', 'padded', 'c011')
def test_u_strip_padded_c011():
    result = invoke(['--user', '  padded  '])
    expect_ok(result, ["user='padded'", "tag=' x '"])


@rule('u_len', 'min-n-1', 'c012')
def test_u_len_min_2_chars_c012():
    result = invoke(['--user', 'ab'])
    expect_error(result, "Error: Invalid value for '-u' / '--user': 'ab' is shorter than 3 characters.")


@rule('u_len', 'min-n', 'c013')
def test_u_len_min_3_chars_c013():
    result = invoke(['--user', 'abc'])
    expect_ok(result, ["user='abc'", "tag=' x '"])


@rule('u_len', 'min-n+1', 'c014')
def test_u_len_min_4_chars_c014():
    result = invoke(['--user', 'abcd'])
    expect_ok(result, ["user='abcd'", "tag=' x '"])


@rule('u_len', 'min-padded', 'c015')
def test_u_len_min_padded_2_chars_c015():
    result = invoke(['--user', '  qq  '])
    expect_error(result, "Error: Invalid value for '-u' / '--user': 'qq' is shorter than 3 characters.")


@rule('u_len', 'min-padded-env', 'c016')
def test_u_len_min_padded_env_c016():
    result = invoke([], env={'APP_USER': '  qq  '})
    expect_error(result, "Error: Invalid value for '-u' / '--user': 'qq' is shorter than 3 characters.")


@rule('u_len', 'guard', 'c017')
def test_guard_u_len_without_keyword_min_2_chars_c017():
    result = invoke(['--user', 'ab'], plain=True)
    expect_ok(result, ["user='ab'", "tag=' x '"])


@rule('u_len', 'guard', 'c018')
def test_guard_u_len_without_keyword_min_padded_2_chars_c018():
    result = invoke(['--user', '  qq  '], plain=True)
    expect_ok(result, ["user='  qq  '", "tag=' x '"])


@rule('u_len', 'guard', 'c019')
def test_guard_u_len_without_keyword_min_padded_env_c019():
    result = invoke([], env={'APP_USER': '  qq  '}, plain=True)
    expect_ok(result, ["user='  qq  '", "tag=' x '"])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {'APP_USER': 'alpha'}, {}, {'user': 'delta'}, ["user='alpha'", "tag=' x '"]),
    ([], {}, {'user': 'gamma', 'tag': 'gamma'}, {}, ["user='gamma'", "tag='gamma'"]),
    (['--tag', 'gamma'], {}, {}, {'tag': 'gamma', 'user': 'delta'}, ["user='delta'", "tag='gamma'"]),
    (['--user', 'beta', '--tag', 'alpha'], {}, {'user': 'beta'}, {}, ["user='beta'", "tag='alpha'"]),
    (['--tag', 'alpha'], {}, {}, {'user': 'gamma', 'tag': 'gamma'}, ["user='gamma'", "tag='alpha'"]),
    (['--user', 'delta'], {}, {'tag': 'beta'}, {'user': 'alpha'}, ["user='delta'", "tag='beta'"]),
    ([], {}, {'user': 'delta', 'tag': 'alpha'}, {}, ["user='delta'", "tag='alpha'"]),
    ([], {}, {'user': 'alpha', 'tag': 'gamma'}, {'tag': 'gamma'}, ["user='alpha'", "tag='gamma'"]),
    ([], {}, {'tag': 'beta', 'user': 'gamma'}, {}, ["user='gamma'", "tag='beta'"]),
    ([], {}, {'user': 'alpha'}, {}, ["user='alpha'", "tag=' x '"]),
    (['--tag', 'beta'], {}, {'user': 'delta'}, {}, ["user='delta'", "tag='beta'"]),
    (['--tag', 'beta'], {}, {}, {}, ["user='guest'", "tag='beta'"]),
    (['--tag', 'beta'], {}, {}, {'tag': 'beta'}, ["user='guest'", "tag='beta'"]),
    (['--tag', 'gamma', '--user', 'alpha'], {}, {}, {}, ["user='alpha'", "tag='gamma'"]),
    ([], {}, {'tag': 'delta'}, {'user': 'delta', 'tag': 'alpha'}, ["user='delta'", "tag='delta'"]),
    (['--user', 'beta'], {}, {'user': 'gamma'}, {}, ["user='beta'", "tag=' x '"]),
    ([], {}, {}, {}, ["user='guest'", "tag=' x '"]),
    ([], {'APP_USER': 'beta'}, {'user': 'beta', 'tag': 'gamma'}, {'tag': 'delta'}, ["user='beta'", "tag='gamma'"]),
    (['--tag', 'beta', '--user', 'alpha'], {}, {}, {}, ["user='alpha'", "tag='beta'"]),
    (['--user', 'gamma'], {}, {}, {}, ["user='gamma'", "tag=' x '"]),
    ([], {}, {}, {'user': 'delta'}, ["user='delta'", "tag=' x '"]),
    (['--user', 'delta'], {}, {}, {'tag': 'delta'}, ["user='delta'", "tag='delta'"]),
    (['--user', 'delta'], {}, {}, {}, ["user='delta'", "tag=' x '"]),
    (['--tag', 'gamma'], {}, {}, {}, ["user='guest'", "tag='gamma'"]),
    (['--tag', 'delta'], {}, {}, {}, ["user='guest'", "tag='delta'"]),
    (['--tag', 'gamma'], {}, {'user': 'beta'}, {'user': 'gamma'}, ["user='beta'", "tag='gamma'"]),
    ([], {}, {}, {'user': 'alpha', 'tag': 'delta'}, ["user='alpha'", "tag='delta'"]),
    (['--user', 'beta'], {}, {'tag': 'delta'}, {}, ["user='beta'", "tag='delta'"]),
    (['--user', 'alpha'], {}, {'tag': 'beta'}, {}, ["user='alpha'", "tag='beta'"]),
    (['--user', 'beta'], {'APP_USER': 'delta'}, {'tag': 'beta'}, {}, ["user='beta'", "tag='beta'"]),
    (['--tag', 'alpha'], {'APP_USER': 'gamma'}, {}, {'user': 'gamma'}, ["user='gamma'", "tag='alpha'"]),
    (['--user', 'beta'], {}, {}, {}, ["user='beta'", "tag=' x '"]),
    (['--tag', 'alpha'], {}, {}, {}, ["user='guest'", "tag='alpha'"]),
    (['--tag', 'beta'], {'APP_USER': 'beta'}, {'user': 'alpha'}, {}, ["user='beta'", "tag='beta'"]),
    (['--tag', 'alpha'], {}, {'tag': 'gamma'}, {}, ["user='guest'", "tag='alpha'"]),
    (['--user', 'delta', '--tag', 'gamma'], {}, {}, {}, ["user='delta'", "tag='gamma'"]),
    (['--tag', 'gamma'], {'APP_USER': 'gamma'}, {'tag': 'gamma'}, {'user': 'delta'}, ["user='gamma'", "tag='gamma'"]),
    ([], {}, {'user': 'gamma'}, {'user': 'beta'}, ["user='gamma'", "tag=' x '"]),
    (['--user', 'delta'], {}, {'tag': 'gamma'}, {'tag': 'alpha'}, ["user='delta'", "tag='gamma'"]),
    ([], {'APP_USER': 'delta'}, {'user': 'delta'}, {}, ["user='delta'", "tag=' x '"]),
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
