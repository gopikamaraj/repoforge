"""Feature tests for value-pattern, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ('APP_CODE',)


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.option('--code', envvar='APP_CODE', **_default(defaults, 'code', 'abc'), **({} if plain else {'value_pattern': '[a-z]+'}))
    @click.argument('ref', **_default(defaults, 'ref', 'main'))
    @click.option('--note', **_default(defaults, 'note', 'x!'))
    def cli(code, ref, note):
        click.echo(f"code={code!r}")
        click.echo(f"ref={ref!r}")
        click.echo(f"note={note!r}")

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
    assert not any(out.startswith(('code=', 'ref=', 'note=')) for out in result.output.splitlines())


@rule('c_src', 'single-source', 'c001')
def test_c_src_cli_only_c001():
    result = invoke(['--code', 'alpha'])
    expect_ok(result, ["code='alpha'", "ref='main'", "note='x!'"])


@rule('c_src', 'single-source', 'c002')
def test_c_src_env_only_c002():
    result = invoke([], env={'APP_CODE': 'beta'})
    expect_ok(result, ["code='beta'", "ref='main'", "note='x!'"])


@rule('c_src', 'single-source', 'c003')
def test_c_src_config_only_c003():
    result = invoke([], default_map={'code': 'gamma'})
    expect_ok(result, ["code='gamma'", "ref='main'", "note='x!'"])


@rule('c_src', 'single-source', 'c004')
def test_c_src_default_only_c004():
    result = invoke([], defaults={'code': 'delta'})
    expect_ok(result, ["code='delta'", "ref='main'", "note='x!'"])


@rule('c_src', 'source-pair', 'c005')
def test_c_src_cli_and_env_c005():
    result = invoke(['--code', 'alpha'], env={'APP_CODE': 'beta'})
    expect_ok(result, ["code='alpha'", "ref='main'", "note='x!'"])


@rule('c_src', 'source-pair', 'c006')
def test_c_src_cli_and_config_c006():
    result = invoke(['--code', 'alpha'], default_map={'code': 'gamma'})
    expect_ok(result, ["code='alpha'", "ref='main'", "note='x!'"])


@rule('c_src', 'source-pair', 'c007')
def test_c_src_cli_and_default_c007():
    result = invoke(['--code', 'alpha'], defaults={'code': 'delta'})
    expect_ok(result, ["code='alpha'", "ref='main'", "note='x!'"])


@rule('c_src', 'source-pair', 'c008')
def test_c_src_env_and_config_c008():
    result = invoke([], env={'APP_CODE': 'beta'}, default_map={'code': 'gamma'})
    expect_ok(result, ["code='beta'", "ref='main'", "note='x!'"])


@rule('c_src', 'source-pair', 'c009')
def test_c_src_env_and_default_c009():
    result = invoke([], env={'APP_CODE': 'beta'}, defaults={'code': 'delta'})
    expect_ok(result, ["code='beta'", "ref='main'", "note='x!'"])


@rule('c_src', 'source-pair', 'c010')
def test_c_src_config_and_default_c010():
    result = invoke([], default_map={'code': 'gamma'}, defaults={'code': 'delta'})
    expect_ok(result, ["code='gamma'", "ref='main'", "note='x!'"])


@rule('c_pat', 'mismatch', 'c011')
def test_c_pat_mismatch_c011():
    result = invoke(['--code', '!!'])
    expect_error(result, "Error: Invalid value for '--code': '!!' does not match the required pattern.")


@rule('c_pat', 'guard', 'c012')
def test_guard_c_pat_without_keyword_mismatch_c012():
    result = invoke(['--code', '!!'], plain=True)
    expect_ok(result, ["code='!!'", "ref='main'", "note='x!'"])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {}, {}, {'code': 'delta'}, ["code='delta'", "ref='main'", "note='x!'"]),
    (['--code', 'delta'], {}, {}, {'ref': 'alpha', 'code': 'gamma', 'note': 'gamma'}, ["code='delta'", "ref='alpha'", "note='gamma'"]),
    ([], {'APP_CODE': 'delta'}, {'note': 'delta', 'code': 'alpha'}, {}, ["code='delta'", "ref='main'", "note='delta'"]),
    (['--code', 'alpha'], {'APP_CODE': 'gamma'}, {'code': 'gamma'}, {'ref': 'gamma'}, ["code='alpha'", "ref='gamma'", "note='x!'"]),
    (['--note', 'alpha'], {}, {'note': 'beta'}, {}, ["code='abc'", "ref='main'", "note='alpha'"]),
    (['--code', 'alpha', '--note', 'alpha', 'gamma'], {}, {'code': 'delta'}, {}, ["code='alpha'", "ref='gamma'", "note='alpha'"]),
    ([], {'APP_CODE': 'gamma'}, {}, {}, ["code='gamma'", "ref='main'", "note='x!'"]),
    (['--note', 'gamma', '--code', 'gamma'], {}, {'code': 'delta'}, {}, ["code='gamma'", "ref='main'", "note='gamma'"]),
    (['--note', 'delta'], {}, {}, {}, ["code='abc'", "ref='main'", "note='delta'"]),
    (['--note', 'beta', '--code', 'alpha'], {'APP_CODE': 'gamma'}, {}, {'note': 'beta'}, ["code='alpha'", "ref='main'", "note='beta'"]),
    (['gamma', '--code', 'beta'], {}, {'code': 'delta'}, {}, ["code='beta'", "ref='gamma'", "note='x!'"]),
    (['gamma'], {'APP_CODE': 'beta'}, {}, {}, ["code='beta'", "ref='gamma'", "note='x!'"]),
    (['gamma'], {}, {'note': 'beta'}, {'note': 'beta'}, ["code='abc'", "ref='gamma'", "note='beta'"]),
    (['gamma', '--code', 'beta', '--note', 'alpha'], {}, {}, {}, ["code='beta'", "ref='gamma'", "note='alpha'"]),
    ([], {}, {}, {'note': 'delta'}, ["code='abc'", "ref='main'", "note='delta'"]),
    (['--note', 'alpha'], {}, {}, {'ref': 'delta'}, ["code='abc'", "ref='delta'", "note='alpha'"]),
    (['--note', 'gamma', 'delta'], {}, {}, {'note': 'gamma'}, ["code='abc'", "ref='delta'", "note='gamma'"]),
    (['--code', 'delta', 'alpha'], {}, {'note': 'alpha'}, {}, ["code='delta'", "ref='alpha'", "note='alpha'"]),
    (['--code', 'gamma'], {}, {}, {}, ["code='gamma'", "ref='main'", "note='x!'"]),
    (['--code', 'beta', 'gamma', '--note', 'beta'], {'APP_CODE': 'gamma'}, {'code': 'beta'}, {'ref': 'alpha'}, ["code='beta'", "ref='gamma'", "note='beta'"]),
    ([], {}, {}, {}, ["code='abc'", "ref='main'", "note='x!'"]),
    (['--code', 'alpha', 'delta'], {'APP_CODE': 'delta'}, {}, {'code': 'beta'}, ["code='alpha'", "ref='delta'", "note='x!'"]),
    (['delta', '--code', 'gamma'], {}, {'code': 'gamma'}, {}, ["code='gamma'", "ref='delta'", "note='x!'"]),
    (['--code', 'alpha', 'alpha'], {}, {}, {'ref': 'delta'}, ["code='alpha'", "ref='alpha'", "note='x!'"]),
    (['--note', 'gamma', 'gamma'], {'APP_CODE': 'beta'}, {}, {}, ["code='beta'", "ref='gamma'", "note='gamma'"]),
    ([], {'APP_CODE': 'beta'}, {'note': 'beta', 'code': 'delta'}, {'code': 'alpha'}, ["code='beta'", "ref='main'", "note='beta'"]),
    (['alpha', '--code', 'gamma'], {}, {'ref': 'gamma'}, {'ref': 'alpha'}, ["code='gamma'", "ref='alpha'", "note='x!'"]),
    (['--code', 'gamma', 'beta'], {}, {'code': 'gamma', 'note': 'delta'}, {'note': 'gamma'}, ["code='gamma'", "ref='beta'", "note='delta'"]),
    (['delta'], {}, {'code': 'gamma', 'note': 'beta'}, {'code': 'alpha', 'note': 'beta'}, ["code='gamma'", "ref='delta'", "note='beta'"]),
    (['--note', 'alpha'], {'APP_CODE': 'gamma'}, {}, {}, ["code='gamma'", "ref='main'", "note='alpha'"]),
    ([], {}, {}, {'ref': 'gamma', 'note': 'delta'}, ["code='abc'", "ref='gamma'", "note='delta'"]),
    ([], {'APP_CODE': 'beta'}, {'code': 'gamma'}, {'code': 'gamma', 'note': 'alpha'}, ["code='beta'", "ref='main'", "note='alpha'"]),
    ([], {'APP_CODE': 'alpha'}, {}, {}, ["code='alpha'", "ref='main'", "note='x!'"]),
    ([], {}, {}, {'note': 'beta'}, ["code='abc'", "ref='main'", "note='beta'"]),
    (['--note', 'beta', '--code', 'alpha'], {'APP_CODE': 'delta'}, {'code': 'beta'}, {'note': 'delta', 'code': 'gamma'}, ["code='alpha'", "ref='main'", "note='beta'"]),
    (['beta', '--note', 'delta', '--code', 'gamma'], {}, {'ref': 'gamma'}, {'ref': 'beta'}, ["code='gamma'", "ref='beta'", "note='delta'"]),
    (['--code', 'gamma', 'gamma'], {'APP_CODE': 'beta'}, {'note': 'alpha'}, {'note': 'alpha'}, ["code='gamma'", "ref='gamma'", "note='alpha'"]),
    (['--note', 'gamma'], {}, {'ref': 'alpha'}, {}, ["code='abc'", "ref='alpha'", "note='gamma'"]),
    ([], {'APP_CODE': 'delta'}, {'note': 'delta'}, {'code': 'alpha'}, ["code='delta'", "ref='main'", "note='delta'"]),
    (['alpha'], {}, {}, {}, ["code='abc'", "ref='alpha'", "note='x!'"]),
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
