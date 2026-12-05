"""Feature tests for h-06847da9, generated from its IR by RepoForge (Phase 0).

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


_UNSET = object()


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is _UNSET else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.option('--upper', 'case', is_flag=True, flag_value='upper', **_default(defaults, 'case', True))
    @click.option('--no-cache', 'cache', is_flag=True, flag_value=False, **_default(defaults, 'cache', True))
    @click.option('--name', **_default(defaults, 'name', None))
    def cli(case, cache, name):
        click.echo(f"case={case!r}")
        click.echo(f"cache={cache!r}")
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
    assert not any(out.startswith(('case=', 'cache=', 'name=')) for out in result.output.splitlines())


@rule('case_src', 'single-source', 'c001')
@rule('case_act', 'activation', 'c001')
def test_case_src_cli_only_c001():
    result = invoke(['--upper'])
    expect_ok(result, ["case='upper'", 'cache=True', 'name=None'])


@rule('case_src', 'single-source', 'c002')
def test_case_src_config_only_c002():
    result = invoke([], default_map={'case': False})
    expect_ok(result, ["case='False'", 'cache=True', 'name=None'])


@rule('case_src', 'single-source', 'c003')
@rule('cache_src', 'single-source', 'c003')
@rule('case_act', 'activation', 'c003')
@rule('cache_act', 'activation', 'c003')
def test_case_src_default_only_c003():
    result = invoke([])
    expect_ok(result, ["case='upper'", 'cache=True', 'name=None'])


@rule('case_src', 'source-pair', 'c004')
def test_case_src_cli_and_config_c004():
    result = invoke(['--upper'], default_map={'case': False})
    expect_ok(result, ["case='upper'", 'cache=True', 'name=None'])


@rule('cache_src', 'single-source', 'c005')
@rule('cache_act', 'activation', 'c005')
def test_cache_src_cli_only_c005():
    result = invoke(['--no-cache'])
    expect_ok(result, ["case='upper'", 'cache=False', 'name=None'])


@rule('cache_src', 'single-source', 'c006')
def test_cache_src_config_only_c006():
    result = invoke([], default_map={'cache': False})
    expect_ok(result, ["case='upper'", 'cache=False', 'name=None'])


@rule('cache_src', 'source-pair', 'c007')
def test_cache_src_cli_and_config_c007():
    result = invoke(['--no-cache'], default_map={'cache': False})
    expect_ok(result, ["case='upper'", 'cache=False', 'name=None'])


@rule('name_src', 'single-source', 'c008')
def test_name_src_cli_only_c008():
    result = invoke(['--name', 'alpha'])
    expect_ok(result, ["case='upper'", 'cache=True', "name='alpha'"])


@rule('name_src', 'single-source', 'c009')
def test_name_src_config_only_c009():
    result = invoke([], default_map={'name': 'beta'})
    expect_ok(result, ["case='upper'", 'cache=True', "name='beta'"])


@rule('name_src', 'single-source', 'c010')
def test_name_src_default_only_c010():
    result = invoke([], defaults={'name': 'gamma'})
    expect_ok(result, ["case='upper'", 'cache=True', "name='gamma'"])


@rule('name_src', 'source-pair', 'c011')
def test_name_src_cli_and_config_c011():
    result = invoke(['--name', 'alpha'], default_map={'name': 'beta'})
    expect_ok(result, ["case='upper'", 'cache=True', "name='alpha'"])


@rule('name_src', 'source-pair', 'c012')
def test_name_src_cli_and_default_c012():
    result = invoke(['--name', 'alpha'], defaults={'name': 'gamma'})
    expect_ok(result, ["case='upper'", 'cache=True', "name='alpha'"])


@rule('name_src', 'source-pair', 'c013')
def test_name_src_config_and_default_c013():
    result = invoke([], default_map={'name': 'beta'}, defaults={'name': 'gamma'})
    expect_ok(result, ["case='upper'", 'cache=True', "name='beta'"])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {}, {}, {'case': False}, ["case='False'", 'cache=True', 'name=None']),
    (['--upper', '--name', 'gamma'], {}, {}, {'cache': True, 'name': 'gamma'}, ["case='upper'", 'cache=True', "name='gamma'"]),
    ([], {}, {'name': 'delta'}, {'case': False}, ["case='False'", 'cache=True', "name='delta'"]),
    (['--upper'], {}, {'case': False}, {'name': 'gamma', 'case': False}, ["case='upper'", 'cache=True', "name='gamma'"]),
    (['--upper', '--name', 'alpha'], {}, {'name': 'beta'}, {}, ["case='upper'", 'cache=True', "name='alpha'"]),
    (['--upper', '--no-cache'], {}, {'name': 'alpha'}, {'case': False}, ["case='upper'", 'cache=False', "name='alpha'"]),
    (['--no-cache'], {}, {}, {'case': False}, ["case='False'", 'cache=False', 'name=None']),
    ([], {}, {}, {'name': 'gamma'}, ["case='upper'", 'cache=True', "name='gamma'"]),
    (['--name', 'delta', '--no-cache'], {}, {}, {}, ["case='upper'", 'cache=False', "name='delta'"]),
    ([], {}, {}, {'name': 'beta'}, ["case='upper'", 'cache=True', "name='beta'"]),
    (['--no-cache'], {}, {'case': False, 'name': 'beta'}, {}, ["case='False'", 'cache=False', "name='beta'"]),
    (['--upper', '--name', 'gamma'], {}, {'cache': True}, {'case': True}, ["case='upper'", 'cache=True', "name='gamma'"]),
    (['--no-cache'], {}, {'cache': True}, {'cache': True}, ["case='upper'", 'cache=False', 'name=None']),
    (['--upper', '--name', 'delta'], {}, {}, {}, ["case='upper'", 'cache=True', "name='delta'"]),
    (['--name', 'delta'], {}, {'cache': False}, {'cache': False}, ["case='upper'", 'cache=False', "name='delta'"]),
    (['--no-cache'], {}, {'case': False}, {}, ["case='False'", 'cache=False', 'name=None']),
    (['--name', 'gamma', '--no-cache'], {}, {}, {'name': 'gamma'}, ["case='upper'", 'cache=False', "name='gamma'"]),
    (['--no-cache', '--upper'], {}, {'cache': False}, {'cache': True}, ["case='upper'", 'cache=False', 'name=None']),
    (['--name', 'delta'], {}, {}, {}, ["case='upper'", 'cache=True', "name='delta'"]),
    (['--no-cache', '--name', 'alpha'], {}, {'case': True, 'cache': False, 'name': 'alpha'}, {'case': False}, ["case='True'", 'cache=False', "name='alpha'"]),
    (['--upper', '--name', 'delta'], {}, {}, {'case': False, 'name': 'gamma'}, ["case='upper'", 'cache=True', "name='delta'"]),
    (['--upper', '--no-cache'], {}, {}, {'case': True}, ["case='upper'", 'cache=False', 'name=None']),
    (['--name', 'beta', '--no-cache', '--upper'], {}, {'cache': False}, {'name': 'delta', 'case': False}, ["case='upper'", 'cache=False', "name='beta'"]),
    (['--name', 'beta'], {}, {}, {'case': True}, ["case='upper'", 'cache=True', "name='beta'"]),
    ([], {}, {'name': 'alpha'}, {'cache': False}, ["case='upper'", 'cache=False', "name='alpha'"]),
    (['--upper'], {}, {'name': 'delta'}, {'case': False}, ["case='upper'", 'cache=True', "name='delta'"]),
    (['--name', 'alpha'], {}, {}, {'case': True, 'cache': False}, ["case='upper'", 'cache=False', "name='alpha'"]),
    (['--no-cache', '--upper'], {}, {'case': False}, {'cache': True}, ["case='upper'", 'cache=False', 'name=None']),
    (['--name', 'beta', '--no-cache'], {}, {'name': 'gamma'}, {}, ["case='upper'", 'cache=False', "name='beta'"]),
    (['--no-cache', '--name', 'beta'], {}, {}, {'case': False}, ["case='False'", 'cache=False', "name='beta'"]),
    (['--no-cache', '--name', 'beta'], {}, {}, {'case': False, 'cache': True}, ["case='False'", 'cache=False', "name='beta'"]),
    ([], {}, {}, {}, ["case='upper'", 'cache=True', 'name=None']),
    ([], {}, {'name': 'alpha', 'cache': False}, {}, ["case='upper'", 'cache=False', "name='alpha'"]),
    (['--no-cache', '--upper'], {}, {'case': True}, {}, ["case='upper'", 'cache=False', 'name=None']),
    (['--upper'], {}, {}, {}, ["case='upper'", 'cache=True', 'name=None']),
    (['--no-cache'], {}, {}, {}, ["case='upper'", 'cache=False', 'name=None']),
    (['--upper', '--name', 'delta'], {}, {'name': 'beta'}, {}, ["case='upper'", 'cache=True', "name='delta'"]),
    (['--no-cache', '--name', 'beta', '--upper'], {}, {'name': 'delta'}, {'name': 'beta', 'case': True}, ["case='upper'", 'cache=False', "name='beta'"]),
    ([], {}, {}, {'name': 'delta'}, ["case='upper'", 'cache=True', "name='delta'"]),
    (['--upper', '--no-cache'], {}, {'name': 'alpha'}, {'name': 'alpha'}, ["case='upper'", 'cache=False', "name='alpha'"]),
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
