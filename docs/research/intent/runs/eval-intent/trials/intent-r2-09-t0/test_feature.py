"""Feature tests for port, generated from its IR by RepoForge (Phase 0).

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
    @click.argument('spec', type=click.Port(), **_default(defaults, 'spec', None))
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
    result = invoke(['alpha'])
    expect_ok(result, ["spec='alpha'", 'name=None'])


@rule('spec_src', 'source-pair', 'c002')
def test_spec_src_cli_and_config_c002():
    result = invoke(['alpha'], default_map={'spec': 'beta'})
    expect_ok(result, ["spec='alpha'", 'name=None'])


@rule('spec_src', 'source-pair', 'c003')
def test_spec_src_cli_and_default_c003():
    result = invoke(['alpha'], defaults={'spec': 'gamma'})
    expect_ok(result, ["spec='alpha'", 'name=None'])


@rule('spec_lower', 'mixed-case', 'c004')
def test_spec_lower_mixed_case_c004():
    result = invoke(['MiXeD'])
    expect_ok(result, ["spec='mixed'", 'name=None'])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    (['beta', '--name', 'alpha'], {}, {'spec': 'beta'}, {}, ["spec='beta'", "name='alpha'"]),
    (['delta'], {}, {'name': 'alpha'}, {'spec': 'alpha'}, ["spec='delta'", "name='alpha'"]),
    (['--name', 'alpha', 'alpha'], {}, {}, {}, ["spec='alpha'", "name='alpha'"]),
    (['beta'], {}, {'spec': 'gamma'}, {}, ["spec='beta'", 'name=None']),
    (['gamma'], {}, {}, {}, ["spec='gamma'", 'name=None']),
    (['delta'], {}, {}, {'name': 'alpha'}, ["spec='delta'", "name='alpha'"]),
    (['delta'], {}, {}, {}, ["spec='delta'", 'name=None']),
    (['beta'], {}, {'name': 'alpha'}, {}, ["spec='beta'", "name='alpha'"]),
    (['alpha'], {}, {'name': 'alpha'}, {}, ["spec='alpha'", "name='alpha'"]),
    (['beta'], {}, {}, {'name': 'alpha'}, ["spec='beta'", "name='alpha'"]),
    (['gamma'], {}, {'spec': 'alpha'}, {'spec': 'delta'}, ["spec='gamma'", 'name=None']),
    (['--name', 'alpha', 'gamma'], {}, {'name': 'alpha'}, {'name': 'alpha'}, ["spec='gamma'", "name='alpha'"]),
    (['alpha', '--name', 'alpha'], {}, {}, {}, ["spec='alpha'", "name='alpha'"]),
    (['beta'], {}, {'name': 'alpha'}, {'name': 'alpha'}, ["spec='beta'", "name='alpha'"]),
    (['delta'], {}, {'name': 'alpha', 'spec': 'gamma'}, {'spec': 'alpha'}, ["spec='delta'", "name='alpha'"]),
    (['beta', '--name', 'alpha'], {}, {'name': 'alpha'}, {'name': 'alpha'}, ["spec='beta'", "name='alpha'"]),
    (['alpha'], {}, {'name': 'alpha'}, {'name': 'alpha'}, ["spec='alpha'", "name='alpha'"]),
    (['alpha'], {}, {'spec': 'alpha'}, {}, ["spec='alpha'", 'name=None']),
    (['--name', 'alpha', 'gamma'], {}, {'spec': 'alpha'}, {}, ["spec='gamma'", "name='alpha'"]),
    (['beta'], {}, {'spec': 'alpha'}, {}, ["spec='beta'", 'name=None']),
    (['beta'], {}, {}, {}, ["spec='beta'", 'name=None']),
    (['delta', '--name', 'alpha'], {}, {}, {'spec': 'alpha', 'name': 'alpha'}, ["spec='delta'", "name='alpha'"]),
    (['delta', '--name', 'alpha'], {}, {}, {'spec': 'beta'}, ["spec='delta'", "name='alpha'"]),
    (['alpha'], {}, {}, {'name': 'alpha'}, ["spec='alpha'", "name='alpha'"]),
    (['alpha', '--name', 'alpha'], {}, {'name': 'alpha'}, {'spec': 'alpha'}, ["spec='alpha'", "name='alpha'"]),
    (['beta'], {}, {'name': 'alpha'}, {'spec': 'gamma', 'name': 'alpha'}, ["spec='beta'", "name='alpha'"]),
    (['delta', '--name', 'alpha'], {}, {}, {}, ["spec='delta'", "name='alpha'"]),
    (['gamma'], {}, {'spec': 'gamma'}, {'name': 'alpha'}, ["spec='gamma'", "name='alpha'"]),
    (['gamma'], {}, {'name': 'alpha'}, {}, ["spec='gamma'", "name='alpha'"]),
    (['--name', 'alpha', 'alpha'], {}, {'name': 'alpha'}, {'spec': 'alpha'}, ["spec='alpha'", "name='alpha'"]),
    (['alpha'], {}, {}, {}, ["spec='alpha'", 'name=None']),
    (['gamma'], {}, {}, {'name': 'alpha'}, ["spec='gamma'", "name='alpha'"]),
    (['--name', 'alpha', 'alpha'], {}, {'name': 'alpha'}, {'spec': 'gamma'}, ["spec='alpha'", "name='alpha'"]),
    (['--name', 'alpha', 'delta'], {}, {}, {'name': 'alpha'}, ["spec='delta'", "name='alpha'"]),
    (['gamma'], {}, {'name': 'alpha'}, {'name': 'alpha'}, ["spec='gamma'", "name='alpha'"]),
    (['--name', 'alpha', 'delta'], {}, {'name': 'alpha', 'spec': 'alpha'}, {}, ["spec='delta'", "name='alpha'"]),
    (['--name', 'alpha', 'alpha'], {}, {'name': 'alpha'}, {}, ["spec='alpha'", "name='alpha'"]),
    (['alpha', '--name', 'alpha'], {}, {'spec': 'alpha'}, {}, ["spec='alpha'", "name='alpha'"]),
    (['--name', 'alpha', 'delta'], {}, {'name': 'alpha'}, {}, ["spec='delta'", "name='alpha'"]),
    (['alpha', '--name', 'alpha'], {}, {}, {'name': 'alpha'}, ["spec='alpha'", "name='alpha'"]),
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
