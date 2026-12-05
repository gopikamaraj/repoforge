"""Feature tests for commalist, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ('APP_SPEC',)


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.option('--spec', type=click.CommaList(), multiple=True, envvar='APP_SPEC', **_default(defaults, 'spec', None))
    @click.option('--name', **_default(defaults, 'name', None))
    def cli(spec, name):
        click.echo(f"spec={spec!r}")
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
    assert not any(out.startswith(('spec=', 'name=')) for out in result.output.splitlines())


@rule('spec_src', 'single-source', 'c001')
def test_spec_src_cli_only_c001():
    result = invoke(['--spec', 'alpha'])
    expect_ok(result, ["spec=('alpha',)", 'name=None'])


@rule('spec_src', 'single-source', 'c002')
def test_spec_src_env_only_c002():
    result = invoke([], env={'APP_SPEC': 'beta'})
    expect_ok(result, ["spec=('beta',)", 'name=None'])


@rule('spec_src', 'single-source', 'c003')
def test_spec_src_config_only_c003():
    result = invoke([], default_map={'spec': ('gamma',)})
    expect_ok(result, ["spec=('gamma',)", 'name=None'])


@rule('spec_src', 'source-pair', 'c004')
def test_spec_src_cli_and_env_c004():
    result = invoke(['--spec', 'alpha'], env={'APP_SPEC': 'beta'})
    expect_ok(result, ["spec=('alpha',)", 'name=None'])


@rule('spec_src', 'source-pair', 'c005')
def test_spec_src_cli_and_config_c005():
    result = invoke(['--spec', 'alpha'], default_map={'spec': ('gamma',)})
    expect_ok(result, ["spec=('alpha',)", 'name=None'])


@rule('spec_src', 'source-pair', 'c006')
def test_spec_src_cli_and_default_c006():
    result = invoke(['--spec', 'alpha'], defaults={'spec': ('delta',)})
    expect_ok(result, ["spec=('alpha',)", 'name=None'])


@rule('spec_src', 'source-pair', 'c007')
def test_spec_src_env_and_config_c007():
    result = invoke([], env={'APP_SPEC': 'beta'}, default_map={'spec': ('gamma',)})
    expect_ok(result, ["spec=('beta',)", 'name=None'])


@rule('spec_src', 'source-pair', 'c008')
def test_spec_src_env_and_default_c008():
    result = invoke([], env={'APP_SPEC': 'beta'}, defaults={'spec': ('delta',)})
    expect_ok(result, ["spec=('beta',)", 'name=None'])


@rule('spec_src', 'source-pair', 'c009')
def test_spec_src_config_and_default_c009():
    result = invoke([], default_map={'spec': ('gamma',)}, defaults={'spec': ('delta',)})
    expect_ok(result, ["spec=('gamma',)", 'name=None'])


@rule('name_src', 'single-source', 'c010')
def test_name_src_cli_only_c010():
    result = invoke(['--name', 'alpha'])
    expect_ok(result, ['spec=()', "name='alpha'"])


@rule('name_src', 'single-source', 'c011')
def test_name_src_config_only_c011():
    result = invoke([], default_map={'name': 'beta'})
    expect_ok(result, ['spec=()', "name='beta'"])


@rule('name_src', 'single-source', 'c012')
def test_name_src_default_only_c012():
    result = invoke([], defaults={'name': 'gamma'})
    expect_ok(result, ['spec=()', "name='gamma'"])


@rule('name_src', 'source-pair', 'c013')
def test_name_src_cli_and_config_c013():
    result = invoke(['--name', 'alpha'], default_map={'name': 'beta'})
    expect_ok(result, ['spec=()', "name='alpha'"])


@rule('name_src', 'source-pair', 'c014')
def test_name_src_cli_and_default_c014():
    result = invoke(['--name', 'alpha'], defaults={'name': 'gamma'})
    expect_ok(result, ['spec=()', "name='alpha'"])


@rule('name_src', 'source-pair', 'c015')
def test_name_src_config_and_default_c015():
    result = invoke([], default_map={'name': 'beta'}, defaults={'name': 'gamma'})
    expect_ok(result, ['spec=()', "name='beta'"])


@rule('spec_split_env', 'env-list', 'c016')
def test_spec_split_env_two_items_c016():
    result = invoke([], env={'APP_SPEC': 'alpha,beta'})
    expect_ok(result, ["spec=('alpha', 'beta')", 'name=None'])


@rule('spec_split_env', 'env-list', 'c017')
def test_spec_split_env_spaces_c017():
    result = invoke([], env={'APP_SPEC': ' alpha , beta '})
    expect_ok(result, ["spec=('alpha', 'beta')", 'name=None'])


@rule('spec_split_env', 'env-list', 'c018')
def test_spec_split_env_empty_item_c018():
    result = invoke([], env={'APP_SPEC': 'alpha,,beta'})
    expect_ok(result, ["spec=('alpha', 'beta')", 'name=None'])


@rule('spec_split_env', 'env-list', 'c019')
def test_spec_split_env_one_item_c019():
    result = invoke([], env={'APP_SPEC': 'alpha'})
    expect_ok(result, ["spec=('alpha',)", 'name=None'])


@rule('spec_split_env', 'env-list', 'c020')
def test_spec_split_env_trailing_c020():
    result = invoke([], env={'APP_SPEC': 'alpha,'})
    expect_ok(result, ["spec=('alpha',)", 'name=None'])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {'APP_SPEC': 'delta'}, {'spec': ('alpha', 'gamma')}, {}, ["spec=('delta',)", 'name=None']),
    (['--name', 'gamma', '--spec', 'gamma', '--spec', 'beta'], {}, {}, {'name': 'alpha'}, ["spec=('gamma', 'beta')", "name='gamma'"]),
    (['--spec', 'delta'], {'APP_SPEC': 'delta,beta'}, {}, {'spec': ('beta', 'gamma', 'delta')}, ["spec=('delta',)", 'name=None']),
    (['--spec', 'delta', '--spec', 'beta', '--spec', 'gamma', '--name', 'gamma'], {}, {'name': 'alpha'}, {}, ["spec=('delta', 'beta', 'gamma')", "name='gamma'"]),
    ([], {}, {'name': 'delta'}, {}, ['spec=()', "name='delta'"]),
    (['--name', 'alpha'], {}, {'spec': ('beta', 'beta', 'delta')}, {'name': 'beta'}, ["spec=('beta', 'beta', 'delta')", "name='alpha'"]),
    ([], {}, {'spec': ('delta', 'delta', 'alpha')}, {'name': 'gamma'}, ["spec=('delta', 'delta', 'alpha')", "name='gamma'"]),
    (['--name', 'alpha'], {}, {}, {}, ['spec=()', "name='alpha'"]),
    ([], {}, {}, {}, ['spec=()', 'name=None']),
    ([], {}, {'spec': ('delta', 'beta', 'delta')}, {'spec': ('gamma', 'gamma'), 'name': 'gamma'}, ["spec=('delta', 'beta', 'delta')", "name='gamma'"]),
    (['--name', 'gamma'], {}, {'name': 'beta'}, {}, ['spec=()', "name='gamma'"]),
    (['--spec', 'delta', '--spec', 'gamma'], {}, {'spec': ('alpha', 'gamma', 'gamma'), 'name': 'beta'}, {}, ["spec=('delta', 'gamma')", "name='beta'"]),
    ([], {}, {'spec': ('delta', 'beta', 'delta'), 'name': 'beta'}, {}, ["spec=('delta', 'beta', 'delta')", "name='beta'"]),
    (['--spec', 'gamma', '--spec', 'alpha', '--name', 'beta'], {}, {}, {}, ["spec=('gamma', 'alpha')", "name='beta'"]),
    (['--name', 'alpha', '--spec', 'gamma', '--spec', 'alpha', '--spec', 'gamma'], {'APP_SPEC': 'delta,gamma'}, {'name': 'beta', 'spec': ('alpha',)}, {'name': 'beta'}, ["spec=('gamma', 'alpha', 'gamma')", "name='alpha'"]),
    (['--spec', 'delta', '--spec', 'beta'], {}, {}, {'name': 'delta'}, ["spec=('delta', 'beta')", "name='delta'"]),
    (['--name', 'delta'], {}, {}, {'name': 'gamma'}, ['spec=()', "name='delta'"]),
    (['--name', 'delta'], {}, {}, {'spec': ('delta', 'beta', 'beta')}, ["spec=('delta', 'beta', 'beta')", "name='delta'"]),
    (['--spec', 'delta', '--spec', 'alpha', '--spec', 'alpha'], {}, {'spec': ('delta', 'gamma', 'delta')}, {}, ["spec=('delta', 'alpha', 'alpha')", 'name=None']),
    (['--spec', 'gamma', '--spec', 'beta'], {'APP_SPEC': 'delta'}, {'name': 'alpha'}, {}, ["spec=('gamma', 'beta')", "name='alpha'"]),
    ([], {'APP_SPEC': 'gamma,alpha'}, {}, {'name': 'delta'}, ["spec=('gamma', 'alpha')", "name='delta'"]),
    (['--spec', 'beta', '--spec', 'alpha', '--name', 'beta'], {}, {}, {}, ["spec=('beta', 'alpha')", "name='beta'"]),
    ([], {'APP_SPEC': 'alpha,gamma,gamma'}, {'spec': ('beta', 'gamma')}, {'spec': ('beta', 'gamma', 'delta')}, ["spec=('alpha', 'gamma', 'gamma')", 'name=None']),
    (['--spec', 'alpha', '--spec', 'alpha', '--spec', 'gamma'], {}, {}, {}, ["spec=('alpha', 'alpha', 'gamma')", 'name=None']),
    (['--spec', 'alpha'], {'APP_SPEC': 'beta'}, {}, {'name': 'beta'}, ["spec=('alpha',)", "name='beta'"]),
    ([], {}, {'name': 'delta', 'spec': ('gamma', 'delta', 'alpha')}, {}, ["spec=('gamma', 'delta', 'alpha')", "name='delta'"]),
    (['--spec', 'delta'], {}, {}, {'name': 'alpha'}, ["spec=('delta',)", "name='alpha'"]),
    (['--spec', 'delta', '--name', 'gamma'], {}, {'name': 'gamma'}, {}, ["spec=('delta',)", "name='gamma'"]),
    (['--spec', 'alpha', '--spec', 'gamma', '--spec', 'delta'], {}, {'name': 'beta'}, {'spec': ('delta',)}, ["spec=('alpha', 'gamma', 'delta')", "name='beta'"]),
    ([], {'APP_SPEC': 'alpha,gamma,delta'}, {'name': 'beta'}, {}, ["spec=('alpha', 'gamma', 'delta')", "name='beta'"]),
    (['--spec', 'delta', '--name', 'alpha'], {}, {}, {}, ["spec=('delta',)", "name='alpha'"]),
    (['--name', 'gamma', '--spec', 'alpha', '--spec', 'delta', '--spec', 'gamma'], {'APP_SPEC': 'beta'}, {}, {}, ["spec=('alpha', 'delta', 'gamma')", "name='gamma'"]),
    (['--name', 'beta', '--spec', 'delta', '--spec', 'delta', '--spec', 'alpha'], {}, {'name': 'gamma'}, {'spec': ('gamma', 'delta', 'delta')}, ["spec=('delta', 'delta', 'alpha')", "name='beta'"]),
    ([], {}, {'spec': ('beta', 'beta')}, {}, ["spec=('beta', 'beta')", 'name=None']),
    (['--spec', 'alpha', '--spec', 'gamma'], {}, {}, {}, ["spec=('alpha', 'gamma')", 'name=None']),
    (['--spec', 'alpha'], {}, {'spec': ('beta', 'gamma')}, {}, ["spec=('alpha',)", 'name=None']),
    (['--name', 'alpha'], {'APP_SPEC': 'gamma,delta,gamma'}, {}, {'spec': ('alpha',)}, ["spec=('gamma', 'delta', 'gamma')", "name='alpha'"]),
    (['--name', 'beta'], {}, {}, {'spec': ('alpha', 'gamma')}, ["spec=('alpha', 'gamma')", "name='beta'"]),
    (['--spec', 'beta', '--name', 'delta'], {}, {}, {}, ["spec=('beta',)", "name='delta'"]),
    ([], {}, {}, {'spec': ('beta', 'gamma', 'gamma')}, ["spec=('beta', 'gamma', 'gamma')", 'name=None']),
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
