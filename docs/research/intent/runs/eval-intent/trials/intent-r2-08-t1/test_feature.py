"""Feature tests for bytesize, generated from its IR by RepoForge (Phase 0).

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
    @click.option('--limit', type=click.ByteSize(), multiple=True, envvar='APP_LIMIT', **_default(defaults, 'limit', None))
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
def test_limit_src_cli_only_c001():
    result = invoke(['--limit', 'alpha'])
    expect_ok(result, ["limit=('alpha',)", 'name=None'])


@rule('limit_src', 'single-source', 'c002')
def test_limit_src_env_only_c002():
    result = invoke([], env={'APP_LIMIT': 'beta'})
    expect_ok(result, ["limit=('beta',)", 'name=None'])


@rule('limit_src', 'single-source', 'c003')
def test_limit_src_config_only_c003():
    result = invoke([], default_map={'limit': ('gamma',)})
    expect_ok(result, ["limit=('gamma',)", 'name=None'])


@rule('limit_src', 'source-pair', 'c004')
def test_limit_src_cli_and_env_c004():
    result = invoke(['--limit', 'alpha'], env={'APP_LIMIT': 'beta'})
    expect_ok(result, ["limit=('alpha',)", 'name=None'])


@rule('limit_src', 'source-pair', 'c005')
def test_limit_src_cli_and_config_c005():
    result = invoke(['--limit', 'alpha'], default_map={'limit': ('gamma',)})
    expect_ok(result, ["limit=('alpha',)", 'name=None'])


@rule('limit_src', 'source-pair', 'c006')
def test_limit_src_cli_and_default_c006():
    result = invoke(['--limit', 'alpha'], defaults={'limit': ('delta',)})
    expect_ok(result, ["limit=('alpha',)", 'name=None'])


@rule('limit_src', 'source-pair', 'c007')
def test_limit_src_env_and_config_c007():
    result = invoke([], env={'APP_LIMIT': 'beta'}, default_map={'limit': ('gamma',)})
    expect_ok(result, ["limit=('beta',)", 'name=None'])


@rule('limit_src', 'source-pair', 'c008')
def test_limit_src_env_and_default_c008():
    result = invoke([], env={'APP_LIMIT': 'beta'}, defaults={'limit': ('delta',)})
    expect_ok(result, ["limit=('beta',)", 'name=None'])


@rule('limit_src', 'source-pair', 'c009')
def test_limit_src_config_and_default_c009():
    result = invoke([], default_map={'limit': ('gamma',)}, defaults={'limit': ('delta',)})
    expect_ok(result, ["limit=('gamma',)", 'name=None'])


@rule('name_src', 'single-source', 'c010')
def test_name_src_cli_only_c010():
    result = invoke(['--name', 'alpha'])
    expect_ok(result, ['limit=()', "name='alpha'"])


@rule('name_src', 'single-source', 'c011')
def test_name_src_config_only_c011():
    result = invoke([], default_map={'name': 'beta'})
    expect_ok(result, ['limit=()', "name='beta'"])


@rule('name_src', 'single-source', 'c012')
def test_name_src_default_only_c012():
    result = invoke([], defaults={'name': 'gamma'})
    expect_ok(result, ['limit=()', "name='gamma'"])


@rule('name_src', 'source-pair', 'c013')
def test_name_src_cli_and_config_c013():
    result = invoke(['--name', 'alpha'], default_map={'name': 'beta'})
    expect_ok(result, ['limit=()', "name='alpha'"])


@rule('name_src', 'source-pair', 'c014')
def test_name_src_cli_and_default_c014():
    result = invoke(['--name', 'alpha'], defaults={'name': 'gamma'})
    expect_ok(result, ['limit=()', "name='alpha'"])


@rule('name_src', 'source-pair', 'c015')
def test_name_src_config_and_default_c015():
    result = invoke([], default_map={'name': 'beta'}, defaults={'name': 'gamma'})
    expect_ok(result, ['limit=()', "name='beta'"])


@rule('limit_split_env', 'env-list', 'c016')
def test_limit_split_env_two_items_c016():
    result = invoke([], env={'APP_LIMIT': 'alpha,beta'})
    expect_ok(result, ["limit=('alpha', 'beta')", 'name=None'])


@rule('limit_split_env', 'env-list', 'c017')
def test_limit_split_env_spaces_c017():
    result = invoke([], env={'APP_LIMIT': ' alpha , beta '})
    expect_ok(result, ["limit=('alpha', 'beta')", 'name=None'])


@rule('limit_split_env', 'env-list', 'c018')
def test_limit_split_env_empty_item_c018():
    result = invoke([], env={'APP_LIMIT': 'alpha,,beta'})
    expect_ok(result, ["limit=('alpha', 'beta')", 'name=None'])


@rule('limit_split_env', 'env-list', 'c019')
def test_limit_split_env_one_item_c019():
    result = invoke([], env={'APP_LIMIT': 'alpha'})
    expect_ok(result, ["limit=('alpha',)", 'name=None'])


@rule('limit_split_env', 'env-list', 'c020')
def test_limit_split_env_trailing_c020():
    result = invoke([], env={'APP_LIMIT': 'alpha,'})
    expect_ok(result, ["limit=('alpha',)", 'name=None'])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {'APP_LIMIT': 'delta'}, {'limit': ('alpha', 'gamma')}, {}, ["limit=('delta',)", 'name=None']),
    (['--name', 'gamma', '--limit', 'gamma', '--limit', 'beta'], {}, {}, {'name': 'alpha'}, ["limit=('gamma', 'beta')", "name='gamma'"]),
    (['--limit', 'delta'], {'APP_LIMIT': 'delta,beta'}, {}, {'limit': ('beta', 'gamma', 'delta')}, ["limit=('delta',)", 'name=None']),
    (['--limit', 'delta', '--limit', 'beta', '--limit', 'gamma', '--name', 'gamma'], {}, {'name': 'alpha'}, {}, ["limit=('delta', 'beta', 'gamma')", "name='gamma'"]),
    ([], {}, {'name': 'delta'}, {}, ['limit=()', "name='delta'"]),
    (['--name', 'alpha'], {}, {'limit': ('beta', 'beta', 'delta')}, {'name': 'beta'}, ["limit=('beta', 'beta', 'delta')", "name='alpha'"]),
    ([], {}, {'limit': ('delta', 'delta', 'alpha')}, {'name': 'gamma'}, ["limit=('delta', 'delta', 'alpha')", "name='gamma'"]),
    (['--name', 'alpha'], {}, {}, {}, ['limit=()', "name='alpha'"]),
    ([], {}, {}, {}, ['limit=()', 'name=None']),
    ([], {}, {'limit': ('delta', 'beta', 'delta')}, {'limit': ('gamma', 'gamma'), 'name': 'gamma'}, ["limit=('delta', 'beta', 'delta')", "name='gamma'"]),
    (['--name', 'gamma'], {}, {'name': 'beta'}, {}, ['limit=()', "name='gamma'"]),
    (['--limit', 'delta', '--limit', 'gamma'], {}, {'limit': ('alpha', 'gamma', 'gamma'), 'name': 'beta'}, {}, ["limit=('delta', 'gamma')", "name='beta'"]),
    ([], {}, {'limit': ('delta', 'beta', 'delta'), 'name': 'beta'}, {}, ["limit=('delta', 'beta', 'delta')", "name='beta'"]),
    (['--limit', 'gamma', '--limit', 'alpha', '--name', 'beta'], {}, {}, {}, ["limit=('gamma', 'alpha')", "name='beta'"]),
    (['--name', 'alpha', '--limit', 'gamma', '--limit', 'alpha', '--limit', 'gamma'], {'APP_LIMIT': 'delta,gamma'}, {'name': 'beta', 'limit': ('alpha',)}, {'name': 'beta'}, ["limit=('gamma', 'alpha', 'gamma')", "name='alpha'"]),
    (['--limit', 'delta', '--limit', 'beta'], {}, {}, {'name': 'delta'}, ["limit=('delta', 'beta')", "name='delta'"]),
    (['--name', 'delta'], {}, {}, {'name': 'gamma'}, ['limit=()', "name='delta'"]),
    (['--name', 'delta'], {}, {}, {'limit': ('delta', 'beta', 'beta')}, ["limit=('delta', 'beta', 'beta')", "name='delta'"]),
    (['--limit', 'delta', '--limit', 'alpha', '--limit', 'alpha'], {}, {'limit': ('delta', 'gamma', 'delta')}, {}, ["limit=('delta', 'alpha', 'alpha')", 'name=None']),
    (['--limit', 'gamma', '--limit', 'beta'], {'APP_LIMIT': 'delta'}, {'name': 'alpha'}, {}, ["limit=('gamma', 'beta')", "name='alpha'"]),
    ([], {'APP_LIMIT': 'gamma,alpha'}, {}, {'name': 'delta'}, ["limit=('gamma', 'alpha')", "name='delta'"]),
    (['--limit', 'beta', '--limit', 'alpha', '--name', 'beta'], {}, {}, {}, ["limit=('beta', 'alpha')", "name='beta'"]),
    ([], {'APP_LIMIT': 'alpha,gamma,gamma'}, {'limit': ('beta', 'gamma')}, {'limit': ('beta', 'gamma', 'delta')}, ["limit=('alpha', 'gamma', 'gamma')", 'name=None']),
    (['--limit', 'alpha', '--limit', 'alpha', '--limit', 'gamma'], {}, {}, {}, ["limit=('alpha', 'alpha', 'gamma')", 'name=None']),
    (['--limit', 'alpha'], {'APP_LIMIT': 'beta'}, {}, {'name': 'beta'}, ["limit=('alpha',)", "name='beta'"]),
    ([], {}, {'name': 'delta', 'limit': ('gamma', 'delta', 'alpha')}, {}, ["limit=('gamma', 'delta', 'alpha')", "name='delta'"]),
    (['--limit', 'delta'], {}, {}, {'name': 'alpha'}, ["limit=('delta',)", "name='alpha'"]),
    (['--limit', 'delta', '--name', 'gamma'], {}, {'name': 'gamma'}, {}, ["limit=('delta',)", "name='gamma'"]),
    (['--limit', 'alpha', '--limit', 'gamma', '--limit', 'delta'], {}, {'name': 'beta'}, {'limit': ('delta',)}, ["limit=('alpha', 'gamma', 'delta')", "name='beta'"]),
    ([], {'APP_LIMIT': 'alpha,gamma,delta'}, {'name': 'beta'}, {}, ["limit=('alpha', 'gamma', 'delta')", "name='beta'"]),
    (['--limit', 'delta', '--name', 'alpha'], {}, {}, {}, ["limit=('delta',)", "name='alpha'"]),
    (['--name', 'gamma', '--limit', 'alpha', '--limit', 'delta', '--limit', 'gamma'], {'APP_LIMIT': 'beta'}, {}, {}, ["limit=('alpha', 'delta', 'gamma')", "name='gamma'"]),
    (['--name', 'beta', '--limit', 'delta', '--limit', 'delta', '--limit', 'alpha'], {}, {'name': 'gamma'}, {'limit': ('gamma', 'delta', 'delta')}, ["limit=('delta', 'delta', 'alpha')", "name='beta'"]),
    ([], {}, {'limit': ('beta', 'beta')}, {}, ["limit=('beta', 'beta')", 'name=None']),
    (['--limit', 'alpha', '--limit', 'gamma'], {}, {}, {}, ["limit=('alpha', 'gamma')", 'name=None']),
    (['--limit', 'alpha'], {}, {'limit': ('beta', 'gamma')}, {}, ["limit=('alpha',)", 'name=None']),
    (['--name', 'alpha'], {'APP_LIMIT': 'gamma,delta,gamma'}, {}, {'limit': ('alpha',)}, ["limit=('gamma', 'delta', 'gamma')", "name='alpha'"]),
    (['--name', 'beta'], {}, {}, {'limit': ('alpha', 'gamma')}, ["limit=('alpha', 'gamma')", "name='beta'"]),
    (['--limit', 'beta', '--name', 'delta'], {}, {}, {}, ["limit=('beta',)", "name='delta'"]),
    ([], {}, {}, {'limit': ('beta', 'gamma', 'gamma')}, ["limit=('beta', 'gamma', 'gamma')", 'name=None']),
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
