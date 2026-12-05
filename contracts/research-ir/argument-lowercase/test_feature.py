"""Feature tests for argument-lowercase, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ('APP_COLOR',)


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.argument('color', envvar='APP_COLOR', **_default(defaults, 'color', 'Blue'), **({} if plain else {'force_lower': True}))
    @click.argument('shape', **_default(defaults, 'shape', 'Square'))
    @click.option('--label', **_default(defaults, 'label', 'Big'))
    def cli(color, shape, label):
        click.echo(f"color={color!r}")
        click.echo(f"shape={shape!r}")
        click.echo(f"label={label!r}")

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
    assert not any(out.startswith(('color=', 'shape=', 'label=')) for out in result.output.splitlines())


@rule('c_src', 'single-source', 'c001')
def test_c_src_cli_only_c001():
    result = invoke(['alpha'])
    expect_ok(result, ["color='alpha'", "shape='Square'", "label='Big'"])


@rule('c_src', 'single-source', 'c002')
def test_c_src_env_only_c002():
    result = invoke([], env={'APP_COLOR': 'beta'})
    expect_ok(result, ["color='beta'", "shape='Square'", "label='Big'"])


@rule('c_src', 'single-source', 'c003')
def test_c_src_config_only_c003():
    result = invoke([], default_map={'color': 'gamma'})
    expect_ok(result, ["color='gamma'", "shape='Square'", "label='Big'"])


@rule('c_src', 'single-source', 'c004')
def test_c_src_default_only_c004():
    result = invoke([], defaults={'color': 'delta'})
    expect_ok(result, ["color='delta'", "shape='Square'", "label='Big'"])


@rule('c_src', 'source-pair', 'c005')
def test_c_src_cli_and_env_c005():
    result = invoke(['alpha'], env={'APP_COLOR': 'beta'})
    expect_ok(result, ["color='alpha'", "shape='Square'", "label='Big'"])


@rule('c_src', 'source-pair', 'c006')
def test_c_src_cli_and_config_c006():
    result = invoke(['alpha'], default_map={'color': 'gamma'})
    expect_ok(result, ["color='alpha'", "shape='Square'", "label='Big'"])


@rule('c_src', 'source-pair', 'c007')
def test_c_src_cli_and_default_c007():
    result = invoke(['alpha'], defaults={'color': 'delta'})
    expect_ok(result, ["color='alpha'", "shape='Square'", "label='Big'"])


@rule('c_src', 'source-pair', 'c008')
def test_c_src_env_and_config_c008():
    result = invoke([], env={'APP_COLOR': 'beta'}, default_map={'color': 'gamma'})
    expect_ok(result, ["color='beta'", "shape='Square'", "label='Big'"])


@rule('c_src', 'source-pair', 'c009')
def test_c_src_env_and_default_c009():
    result = invoke([], env={'APP_COLOR': 'beta'}, defaults={'color': 'delta'})
    expect_ok(result, ["color='beta'", "shape='Square'", "label='Big'"])


@rule('c_src', 'source-pair', 'c010')
def test_c_src_config_and_default_c010():
    result = invoke([], default_map={'color': 'gamma'}, defaults={'color': 'delta'})
    expect_ok(result, ["color='gamma'", "shape='Square'", "label='Big'"])


@rule('c_low', 'mixed-case', 'c011')
def test_c_low_mixed_case_c011():
    result = invoke(['MiXeD'])
    expect_ok(result, ["color='mixed'", "shape='Square'", "label='Big'"])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {}, {}, {'color': 'delta'}, ["color='delta'", "shape='Square'", "label='Big'"]),
    (['delta'], {}, {}, {'shape': 'alpha', 'color': 'gamma', 'label': 'gamma'}, ["color='delta'", "shape='alpha'", "label='gamma'"]),
    ([], {'APP_COLOR': 'delta'}, {'label': 'delta', 'color': 'alpha'}, {}, ["color='delta'", "shape='Square'", "label='delta'"]),
    (['alpha'], {'APP_COLOR': 'gamma'}, {'color': 'gamma'}, {'shape': 'gamma'}, ["color='alpha'", "shape='gamma'", "label='Big'"]),
    (['--label', 'alpha'], {}, {'label': 'beta'}, {}, ["color='blue'", "shape='Square'", "label='alpha'"]),
    (['alpha', '--label', 'alpha', 'gamma'], {}, {'color': 'delta'}, {}, ["color='alpha'", "shape='gamma'", "label='alpha'"]),
    ([], {'APP_COLOR': 'gamma'}, {}, {}, ["color='gamma'", "shape='Square'", "label='Big'"]),
    (['--label', 'gamma', 'gamma'], {}, {'color': 'delta'}, {}, ["color='gamma'", "shape='Square'", "label='gamma'"]),
    (['--label', 'delta'], {}, {}, {}, ["color='blue'", "shape='Square'", "label='delta'"]),
    (['--label', 'beta', 'alpha'], {'APP_COLOR': 'gamma'}, {}, {'label': 'beta'}, ["color='alpha'", "shape='Square'", "label='beta'"]),
    (['gamma', 'beta'], {}, {'color': 'delta'}, {}, ["color='gamma'", "shape='beta'", "label='Big'"]),
    (['gamma'], {'APP_COLOR': 'beta'}, {}, {}, ["color='gamma'", "shape='Square'", "label='Big'"]),
    (['gamma'], {}, {'label': 'beta'}, {'label': 'beta'}, ["color='gamma'", "shape='Square'", "label='beta'"]),
    (['gamma', 'beta', '--label', 'alpha'], {}, {}, {}, ["color='gamma'", "shape='beta'", "label='alpha'"]),
    ([], {}, {}, {'label': 'delta'}, ["color='blue'", "shape='Square'", "label='delta'"]),
    (['--label', 'alpha'], {}, {}, {'shape': 'delta'}, ["color='blue'", "shape='delta'", "label='alpha'"]),
    (['--label', 'gamma', 'delta'], {}, {}, {'label': 'gamma'}, ["color='delta'", "shape='Square'", "label='gamma'"]),
    (['delta', 'alpha'], {}, {'label': 'alpha'}, {}, ["color='delta'", "shape='alpha'", "label='alpha'"]),
    (['gamma'], {}, {}, {}, ["color='gamma'", "shape='Square'", "label='Big'"]),
    (['beta', 'gamma', '--label', 'beta'], {'APP_COLOR': 'gamma'}, {'color': 'beta'}, {'shape': 'alpha'}, ["color='beta'", "shape='gamma'", "label='beta'"]),
    ([], {}, {}, {}, ["color='blue'", "shape='Square'", "label='Big'"]),
    (['alpha', 'delta'], {'APP_COLOR': 'delta'}, {}, {'color': 'beta'}, ["color='alpha'", "shape='delta'", "label='Big'"]),
    (['delta', 'gamma'], {}, {'color': 'gamma'}, {}, ["color='delta'", "shape='gamma'", "label='Big'"]),
    (['alpha', 'alpha'], {}, {}, {'shape': 'delta'}, ["color='alpha'", "shape='alpha'", "label='Big'"]),
    (['--label', 'gamma', 'gamma'], {'APP_COLOR': 'beta'}, {}, {}, ["color='gamma'", "shape='Square'", "label='gamma'"]),
    ([], {'APP_COLOR': 'beta'}, {'label': 'beta', 'color': 'delta'}, {'color': 'alpha'}, ["color='beta'", "shape='Square'", "label='beta'"]),
    (['alpha', 'gamma'], {}, {'shape': 'gamma'}, {'shape': 'alpha'}, ["color='alpha'", "shape='gamma'", "label='Big'"]),
    (['gamma', 'beta'], {}, {'color': 'gamma', 'label': 'delta'}, {'label': 'gamma'}, ["color='gamma'", "shape='beta'", "label='delta'"]),
    (['delta'], {}, {'color': 'gamma', 'label': 'beta'}, {'color': 'alpha', 'label': 'beta'}, ["color='delta'", "shape='Square'", "label='beta'"]),
    (['--label', 'alpha'], {'APP_COLOR': 'gamma'}, {}, {}, ["color='gamma'", "shape='Square'", "label='alpha'"]),
    ([], {}, {}, {'shape': 'gamma', 'label': 'delta'}, ["color='blue'", "shape='gamma'", "label='delta'"]),
    ([], {'APP_COLOR': 'beta'}, {'color': 'gamma'}, {'color': 'gamma', 'label': 'alpha'}, ["color='beta'", "shape='Square'", "label='alpha'"]),
    ([], {'APP_COLOR': 'alpha'}, {}, {}, ["color='alpha'", "shape='Square'", "label='Big'"]),
    ([], {}, {}, {'label': 'beta'}, ["color='blue'", "shape='Square'", "label='beta'"]),
    (['--label', 'beta', 'alpha'], {'APP_COLOR': 'delta'}, {'color': 'beta'}, {'label': 'delta', 'color': 'gamma'}, ["color='alpha'", "shape='Square'", "label='beta'"]),
    (['beta', '--label', 'delta', 'gamma'], {}, {'shape': 'gamma'}, {'shape': 'beta'}, ["color='beta'", "shape='gamma'", "label='delta'"]),
    (['gamma', 'gamma'], {'APP_COLOR': 'beta'}, {'label': 'alpha'}, {'label': 'alpha'}, ["color='gamma'", "shape='gamma'", "label='alpha'"]),
    (['--label', 'gamma'], {}, {'shape': 'alpha'}, {}, ["color='blue'", "shape='alpha'", "label='gamma'"]),
    ([], {'APP_COLOR': 'delta'}, {'label': 'delta'}, {'color': 'alpha'}, ["color='delta'", "shape='Square'", "label='delta'"]),
    (['alpha'], {}, {}, {}, ["color='alpha'", "shape='Square'", "label='Big'"]),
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
