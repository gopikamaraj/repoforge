"""Feature tests for endpoint, generated from its IR by RepoForge (Phase 0).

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
    @click.argument('spec', type=click.Endpoint(), **_default(defaults, 'spec', None))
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
    result = invoke(['alpha=1'])
    expect_ok(result, ["spec=('alpha', '1')", 'name=None'])


@rule('spec_src', 'source-pair', 'c002')
def test_spec_src_cli_and_config_c002():
    result = invoke(['alpha=1'], default_map={'spec': 'beta=two'})
    expect_ok(result, ["spec=('alpha', '1')", 'name=None'])


@rule('spec_src', 'source-pair', 'c003')
def test_spec_src_cli_and_default_c003():
    result = invoke(['alpha=1'], defaults={'spec': 'gamma=3'})
    expect_ok(result, ["spec=('alpha', '1')", 'name=None'])


@rule('spec_key_value', 'valid', 'c004')
def test_spec_key_value_pair_c004():
    result = invoke(['name=value'])
    expect_ok(result, ["spec=('name', 'value')", 'name=None'])


@rule('spec_key_value', 'valid', 'c005')
def test_spec_key_value_empty_value_c005():
    result = invoke(['name='])
    expect_ok(result, ["spec=('name', '')", 'name=None'])


@rule('spec_key_value', 'valid', 'c006')
def test_spec_key_value_separator_in_value_c006():
    result = invoke(['name=a=b'])
    expect_ok(result, ["spec=('name', 'a=b')", 'name=None'])


@rule('spec_key_value', 'valid', 'c007')
def test_spec_key_value_padded_c007():
    result = invoke(['  name=value '])
    expect_ok(result, ["spec=('name', 'value')", 'name=None'])


@rule('spec_key_value', 'invalid', 'c008')
def test_spec_key_value_no_separator_c008():
    result = invoke(['novalue'])
    expect_error(result, "Error: Invalid value for 'SPEC': 'novalue' is not a valid NAME=VALUE pair.")


@rule('spec_key_value', 'invalid', 'c009')
def test_spec_key_value_empty_key_c009():
    result = invoke(['=value'])
    expect_error(result, "Error: Invalid value for 'SPEC': '=value' is not a valid NAME=VALUE pair.")


@rule('spec_key_value', 'invalid', 'c010')
def test_spec_key_value_bad_key_c010():
    result = invoke(['1name=value'])
    expect_error(result, "Error: Invalid value for 'SPEC': '1name=value' is not a valid NAME=VALUE pair.")


@rule('spec_key_value', 'invalid', 'c011')
def test_spec_key_value_empty_c011():
    result = invoke([''])
    expect_error(result, "Error: Invalid value for 'SPEC': '' is not a valid NAME=VALUE pair.")


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    (['alpha=1', '--name', 'alpha'], {}, {'spec': 'gamma=3', 'name': 'alpha'}, {}, ["spec=('alpha', '1')", "name='alpha'"]),
    (['beta=two'], {}, {}, {'spec': 'gamma=3'}, ["spec=('beta', 'two')", 'name=None']),
    (['gamma=3'], {}, {}, {}, ["spec=('gamma', '3')", 'name=None']),
    (['gamma=3'], {}, {}, {'name': 'alpha', 'spec': 'beta=two'}, ["spec=('gamma', '3')", "name='alpha'"]),
    (['--name', 'alpha', 'gamma=3'], {}, {}, {}, ["spec=('gamma', '3')", "name='alpha'"]),
    (['alpha=1'], {}, {'spec': 'beta=two'}, {}, ["spec=('alpha', '1')", 'name=None']),
    (['--name', 'alpha', 'gamma=3'], {}, {'spec': 'gamma=3'}, {}, ["spec=('gamma', '3')", "name='alpha'"]),
    (['beta=two'], {}, {}, {}, ["spec=('beta', 'two')", 'name=None']),
    (['gamma=3', '--name', 'alpha'], {}, {}, {}, ["spec=('gamma', '3')", "name='alpha'"]),
    (['--name', 'alpha', 'beta=two'], {}, {'name': 'alpha'}, {}, ["spec=('beta', 'two')", "name='alpha'"]),
    (['alpha=1'], {}, {}, {'name': 'alpha'}, ["spec=('alpha', '1')", "name='alpha'"]),
    (['alpha=1'], {}, {}, {}, ["spec=('alpha', '1')", 'name=None']),
    (['gamma=3'], {}, {}, {'spec': 'gamma=3'}, ["spec=('gamma', '3')", 'name=None']),
    (['--name', 'alpha', 'gamma=3'], {}, {}, {'spec': 'alpha=1'}, ["spec=('gamma', '3')", "name='alpha'"]),
    (['gamma=3', '--name', 'alpha'], {}, {}, {'name': 'alpha'}, ["spec=('gamma', '3')", "name='alpha'"]),
    (['alpha=1', '--name', 'alpha'], {}, {}, {'name': 'alpha'}, ["spec=('alpha', '1')", "name='alpha'"]),
    (['--name', 'alpha', 'beta=two'], {}, {'name': 'alpha'}, {'name': 'alpha'}, ["spec=('beta', 'two')", "name='alpha'"]),
    (['gamma=3'], {}, {}, {'spec': 'alpha=1'}, ["spec=('gamma', '3')", 'name=None']),
    (['alpha=1'], {}, {'spec': 'alpha=1'}, {}, ["spec=('alpha', '1')", 'name=None']),
    (['gamma=3'], {}, {'spec': 'beta=two'}, {}, ["spec=('gamma', '3')", 'name=None']),
    (['--name', 'alpha', 'beta=two'], {}, {'name': 'alpha'}, {'spec': 'beta=two'}, ["spec=('beta', 'two')", "name='alpha'"]),
    (['beta=two'], {}, {}, {'name': 'alpha'}, ["spec=('beta', 'two')", "name='alpha'"]),
    (['gamma=3'], {}, {'name': 'alpha'}, {}, ["spec=('gamma', '3')", "name='alpha'"]),
    (['gamma=3'], {}, {'spec': 'alpha=1'}, {'spec': 'alpha=1'}, ["spec=('gamma', '3')", 'name=None']),
    (['--name', 'alpha', 'beta=two'], {}, {}, {'name': 'alpha'}, ["spec=('beta', 'two')", "name='alpha'"]),
    (['beta=two'], {}, {'name': 'alpha'}, {}, ["spec=('beta', 'two')", "name='alpha'"]),
    (['beta=two'], {}, {'spec': 'gamma=3', 'name': 'alpha'}, {}, ["spec=('beta', 'two')", "name='alpha'"]),
    (['--name', 'alpha', 'gamma=3'], {}, {}, {'name': 'alpha'}, ["spec=('gamma', '3')", "name='alpha'"]),
    (['--name', 'alpha', 'gamma=3'], {}, {'name': 'alpha'}, {}, ["spec=('gamma', '3')", "name='alpha'"]),
    (['beta=two', '--name', 'alpha'], {}, {'name': 'alpha'}, {}, ["spec=('beta', 'two')", "name='alpha'"]),
    (['beta=two', '--name', 'alpha'], {}, {'spec': 'gamma=3'}, {}, ["spec=('beta', 'two')", "name='alpha'"]),
    (['beta=two'], {}, {'name': 'alpha'}, {'name': 'alpha'}, ["spec=('beta', 'two')", "name='alpha'"]),
    (['--name', 'alpha', 'alpha=1'], {}, {'name': 'alpha'}, {}, ["spec=('alpha', '1')", "name='alpha'"]),
    (['alpha=1', '--name', 'alpha'], {}, {'spec': 'alpha=1'}, {}, ["spec=('alpha', '1')", "name='alpha'"]),
    (['alpha=1'], {}, {'spec': 'gamma=3'}, {'spec': 'alpha=1'}, ["spec=('alpha', '1')", 'name=None']),
    (['alpha=1'], {}, {'spec': 'gamma=3'}, {'name': 'alpha'}, ["spec=('alpha', '1')", "name='alpha'"]),
    (['--name', 'alpha', 'beta=two'], {}, {}, {'spec': 'alpha=1'}, ["spec=('beta', 'two')", "name='alpha'"]),
    (['gamma=3'], {}, {'spec': 'gamma=3', 'name': 'alpha'}, {'spec': 'beta=two', 'name': 'alpha'}, ["spec=('gamma', '3')", "name='alpha'"]),
    (['beta=two', '--name', 'alpha'], {}, {}, {}, ["spec=('beta', 'two')", "name='alpha'"]),
    (['beta=two'], {}, {}, {'spec': 'alpha=1'}, ["spec=('beta', 'two')", 'name=None']),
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
