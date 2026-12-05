"""Feature tests for semanticversion, generated from its IR by RepoForge (Phase 0).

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
    @click.argument('spec', type=click.SemanticVersion(), **_default(defaults, 'spec', None))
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
@rule('spec_one_of', 'member', 'c001')
def test_spec_src_cli_only_c001():
    result = invoke(['red'])
    expect_ok(result, ["spec='red'", 'name=None'])


@rule('spec_src', 'source-pair', 'c002')
def test_spec_src_cli_and_config_c002():
    result = invoke(['red'], default_map={'spec': 'green'})
    expect_ok(result, ["spec='red'", 'name=None'])


@rule('spec_src', 'source-pair', 'c003')
def test_spec_src_cli_and_default_c003():
    result = invoke(['red'], defaults={'spec': 'blue'})
    expect_ok(result, ["spec='red'", 'name=None'])


@rule('spec_one_of', 'member', 'c004')
def test_spec_one_of_member_green_c004():
    result = invoke(['green'])
    expect_ok(result, ["spec='green'", 'name=None'])


@rule('spec_one_of', 'member', 'c005')
def test_spec_one_of_member_blue_c005():
    result = invoke(['blue'])
    expect_ok(result, ["spec='blue'", 'name=None'])


@rule('spec_one_of', 'outsider', 'c006')
def test_spec_one_of_outsider_c006():
    result = invoke(['zz-outsider'])
    expect_error(result, "Error: Invalid value for 'SPEC': 'zz-outsider' is not an allowed value.")


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    (['red', '--name', 'alpha'], {}, {'spec': 'blue', 'name': 'alpha'}, {}, ["spec='red'", "name='alpha'"]),
    (['green'], {}, {}, {'spec': 'blue'}, ["spec='green'", 'name=None']),
    (['blue'], {}, {}, {}, ["spec='blue'", 'name=None']),
    (['blue'], {}, {}, {'name': 'alpha', 'spec': 'green'}, ["spec='blue'", "name='alpha'"]),
    (['--name', 'alpha', 'blue'], {}, {}, {}, ["spec='blue'", "name='alpha'"]),
    (['red'], {}, {'spec': 'green'}, {}, ["spec='red'", 'name=None']),
    (['--name', 'alpha', 'blue'], {}, {'spec': 'blue'}, {}, ["spec='blue'", "name='alpha'"]),
    (['green'], {}, {}, {}, ["spec='green'", 'name=None']),
    (['blue', '--name', 'alpha'], {}, {}, {}, ["spec='blue'", "name='alpha'"]),
    (['--name', 'alpha', 'green'], {}, {'name': 'alpha'}, {}, ["spec='green'", "name='alpha'"]),
    (['red'], {}, {}, {'name': 'alpha'}, ["spec='red'", "name='alpha'"]),
    (['red'], {}, {}, {}, ["spec='red'", 'name=None']),
    (['blue'], {}, {}, {'spec': 'blue'}, ["spec='blue'", 'name=None']),
    (['--name', 'alpha', 'blue'], {}, {}, {'spec': 'red'}, ["spec='blue'", "name='alpha'"]),
    (['blue', '--name', 'alpha'], {}, {}, {'name': 'alpha'}, ["spec='blue'", "name='alpha'"]),
    (['red', '--name', 'alpha'], {}, {}, {'name': 'alpha'}, ["spec='red'", "name='alpha'"]),
    (['--name', 'alpha', 'green'], {}, {'name': 'alpha'}, {'name': 'alpha'}, ["spec='green'", "name='alpha'"]),
    (['blue'], {}, {}, {'spec': 'red'}, ["spec='blue'", 'name=None']),
    (['red'], {}, {'spec': 'red'}, {}, ["spec='red'", 'name=None']),
    (['blue'], {}, {'spec': 'green'}, {}, ["spec='blue'", 'name=None']),
    (['--name', 'alpha', 'green'], {}, {'name': 'alpha'}, {'spec': 'green'}, ["spec='green'", "name='alpha'"]),
    (['green'], {}, {}, {'name': 'alpha'}, ["spec='green'", "name='alpha'"]),
    (['blue'], {}, {'name': 'alpha'}, {}, ["spec='blue'", "name='alpha'"]),
    (['blue'], {}, {'spec': 'red'}, {'spec': 'red'}, ["spec='blue'", 'name=None']),
    (['--name', 'alpha', 'green'], {}, {}, {'name': 'alpha'}, ["spec='green'", "name='alpha'"]),
    (['green'], {}, {'name': 'alpha'}, {}, ["spec='green'", "name='alpha'"]),
    (['green'], {}, {'spec': 'blue', 'name': 'alpha'}, {}, ["spec='green'", "name='alpha'"]),
    (['--name', 'alpha', 'blue'], {}, {}, {'name': 'alpha'}, ["spec='blue'", "name='alpha'"]),
    (['--name', 'alpha', 'blue'], {}, {'name': 'alpha'}, {}, ["spec='blue'", "name='alpha'"]),
    (['green', '--name', 'alpha'], {}, {'name': 'alpha'}, {}, ["spec='green'", "name='alpha'"]),
    (['green', '--name', 'alpha'], {}, {'spec': 'blue'}, {}, ["spec='green'", "name='alpha'"]),
    (['green'], {}, {'name': 'alpha'}, {'name': 'alpha'}, ["spec='green'", "name='alpha'"]),
    (['--name', 'alpha', 'red'], {}, {'name': 'alpha'}, {}, ["spec='red'", "name='alpha'"]),
    (['red', '--name', 'alpha'], {}, {'spec': 'red'}, {}, ["spec='red'", "name='alpha'"]),
    (['red'], {}, {'spec': 'blue'}, {'spec': 'red'}, ["spec='red'", 'name=None']),
    (['red'], {}, {'spec': 'blue'}, {'name': 'alpha'}, ["spec='red'", "name='alpha'"]),
    (['--name', 'alpha', 'green'], {}, {}, {'spec': 'red'}, ["spec='green'", "name='alpha'"]),
    (['blue'], {}, {'spec': 'blue', 'name': 'alpha'}, {'spec': 'green', 'name': 'alpha'}, ["spec='blue'", "name='alpha'"]),
    (['green', '--name', 'alpha'], {}, {}, {}, ["spec='green'", "name='alpha'"]),
    (['green'], {}, {}, {'spec': 'red'}, ["spec='green'", 'name=None']),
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
