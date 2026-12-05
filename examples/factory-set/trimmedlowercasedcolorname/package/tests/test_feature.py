"""Feature tests for trimmedlowercasedcolorname, generated from its IR by RepoForge (Phase 0).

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
    @click.argument('color', type=click.TrimmedLowercasedColorName(), **_default(defaults, 'color', None))
    @click.option('--name', **_default(defaults, 'name', None))
    def cli(color, name):
        click.echo(f"color={color!r}")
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
    assert not any(out.startswith(('color=', 'name=')) for out in result.output.splitlines())


@rule('color_src', 'single-source', 'c001')
@rule('color_one_of', 'member', 'c001')
def test_color_src_cli_only_c001():
    result = invoke(['red'])
    expect_ok(result, ["color='red'", 'name=None'])


@rule('color_src', 'source-pair', 'c002')
def test_color_src_cli_and_config_c002():
    result = invoke(['red'], default_map={'color': 'green'})
    expect_ok(result, ["color='red'", 'name=None'])


@rule('color_src', 'source-pair', 'c003')
def test_color_src_cli_and_default_c003():
    result = invoke(['red'], defaults={'color': 'blue'})
    expect_ok(result, ["color='red'", 'name=None'])


@rule('color_strip', 'padded', 'c004')
def test_color_strip_padded_c004():
    result = invoke(['  padded  '])
    expect_error(result, "Error: Invalid value for 'TRIMMEDLOWERCASEDCOLORNAME': '  padded  ' is not an allowed value.")


@rule('color_strip', 'padded-member', 'c005')
def test_color_strip_padded_red_c005():
    result = invoke(['  red  '])
    expect_ok(result, ["color='red'", 'name=None'])


@rule('color_lower', 'mixed-case', 'c006')
def test_color_lower_mixed_case_c006():
    result = invoke(['MiXeD'])
    expect_error(result, "Error: Invalid value for 'TRIMMEDLOWERCASEDCOLORNAME': 'MiXeD' is not an allowed value.")


@rule('color_lower', 'mixed-member', 'c007')
def test_color_lower_upper_red_c007():
    result = invoke(['RED'])
    expect_ok(result, ["color='red'", 'name=None'])


@rule('color_one_of', 'member', 'c008')
def test_color_one_of_member_green_c008():
    result = invoke(['green'])
    expect_ok(result, ["color='green'", 'name=None'])


@rule('color_one_of', 'member', 'c009')
def test_color_one_of_member_blue_c009():
    result = invoke(['blue'])
    expect_ok(result, ["color='blue'", 'name=None'])


@rule('color_one_of', 'outsider', 'c010')
def test_color_one_of_outsider_c010():
    result = invoke(['zz-outsider'])
    expect_error(result, "Error: Invalid value for 'TRIMMEDLOWERCASEDCOLORNAME': 'zz-outsider' is not an allowed value.")


@rule('color_one_of', 'boundary', 'x001')
def test_color_one_of_extra_1_x001():
    result = invoke(['redx'])
    expect_error(result, "Error: Invalid value for 'TRIMMEDLOWERCASEDCOLORNAME': 'redx' is not an allowed value.")


@rule('color_strip', 'boundary', 'x002')
def test_color_strip_extra_2_x002():
    result = invoke(['red '])
    expect_ok(result, ["color='red'", 'name=None'])


@rule('color_strip', 'boundary', 'x003')
def test_color_strip_extra_3_x003():
    result = invoke([' RED'])
    expect_ok(result, ["color='red'", 'name=None'])


@rule('color_strip', 'boundary', 'x004')
def test_color_strip_extra_4_x004():
    result = invoke(['  green  '])
    expect_ok(result, ["color='green'", 'name=None'])


@rule('color_lower', 'boundary', 'x005')
def test_color_lower_extra_5_x005():
    result = invoke(['Red'])
    expect_ok(result, ["color='red'", 'name=None'])


@rule('color_lower', 'boundary', 'x006')
def test_color_lower_extra_6_x006():
    result = invoke(['GREEN'])
    expect_ok(result, ["color='green'", 'name=None'])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    (['red', '--name', 'alpha'], {}, {'color': 'blue', 'name': 'alpha'}, {}, ["color='red'", "name='alpha'"]),
    (['green'], {}, {}, {'color': 'blue'}, ["color='green'", 'name=None']),
    (['blue'], {}, {}, {}, ["color='blue'", 'name=None']),
    (['blue'], {}, {}, {'name': 'alpha', 'color': 'green'}, ["color='blue'", "name='alpha'"]),
    (['--name', 'alpha', 'blue'], {}, {}, {}, ["color='blue'", "name='alpha'"]),
    (['red'], {}, {'color': 'green'}, {}, ["color='red'", 'name=None']),
    (['--name', 'alpha', 'blue'], {}, {'color': 'blue'}, {}, ["color='blue'", "name='alpha'"]),
    (['green'], {}, {}, {}, ["color='green'", 'name=None']),
    (['blue', '--name', 'alpha'], {}, {}, {}, ["color='blue'", "name='alpha'"]),
    (['--name', 'alpha', 'green'], {}, {'name': 'alpha'}, {}, ["color='green'", "name='alpha'"]),
    (['red'], {}, {}, {'name': 'alpha'}, ["color='red'", "name='alpha'"]),
    (['red'], {}, {}, {}, ["color='red'", 'name=None']),
    (['blue'], {}, {}, {'color': 'blue'}, ["color='blue'", 'name=None']),
    (['--name', 'alpha', 'blue'], {}, {}, {'color': 'red'}, ["color='blue'", "name='alpha'"]),
    (['blue', '--name', 'alpha'], {}, {}, {'name': 'alpha'}, ["color='blue'", "name='alpha'"]),
    (['red', '--name', 'alpha'], {}, {}, {'name': 'alpha'}, ["color='red'", "name='alpha'"]),
    (['--name', 'alpha', 'green'], {}, {'name': 'alpha'}, {'name': 'alpha'}, ["color='green'", "name='alpha'"]),
    (['blue'], {}, {}, {'color': 'red'}, ["color='blue'", 'name=None']),
    (['red'], {}, {'color': 'red'}, {}, ["color='red'", 'name=None']),
    (['blue'], {}, {'color': 'green'}, {}, ["color='blue'", 'name=None']),
    (['--name', 'alpha', 'green'], {}, {'name': 'alpha'}, {'color': 'green'}, ["color='green'", "name='alpha'"]),
    (['green'], {}, {}, {'name': 'alpha'}, ["color='green'", "name='alpha'"]),
    (['blue'], {}, {'name': 'alpha'}, {}, ["color='blue'", "name='alpha'"]),
    (['blue'], {}, {'color': 'red'}, {'color': 'red'}, ["color='blue'", 'name=None']),
    (['--name', 'alpha', 'green'], {}, {}, {'name': 'alpha'}, ["color='green'", "name='alpha'"]),
    (['green'], {}, {'name': 'alpha'}, {}, ["color='green'", "name='alpha'"]),
    (['green'], {}, {'color': 'blue', 'name': 'alpha'}, {}, ["color='green'", "name='alpha'"]),
    (['--name', 'alpha', 'blue'], {}, {}, {'name': 'alpha'}, ["color='blue'", "name='alpha'"]),
    (['--name', 'alpha', 'blue'], {}, {'name': 'alpha'}, {}, ["color='blue'", "name='alpha'"]),
    (['green', '--name', 'alpha'], {}, {'name': 'alpha'}, {}, ["color='green'", "name='alpha'"]),
    (['green', '--name', 'alpha'], {}, {'color': 'blue'}, {}, ["color='green'", "name='alpha'"]),
    (['green'], {}, {'name': 'alpha'}, {'name': 'alpha'}, ["color='green'", "name='alpha'"]),
    (['--name', 'alpha', 'red'], {}, {'name': 'alpha'}, {}, ["color='red'", "name='alpha'"]),
    (['red', '--name', 'alpha'], {}, {'color': 'red'}, {}, ["color='red'", "name='alpha'"]),
    (['red'], {}, {'color': 'blue'}, {'color': 'red'}, ["color='red'", 'name=None']),
    (['red'], {}, {'color': 'blue'}, {'name': 'alpha'}, ["color='red'", "name='alpha'"]),
    (['--name', 'alpha', 'green'], {}, {}, {'color': 'red'}, ["color='green'", "name='alpha'"]),
    (['blue'], {}, {'color': 'blue', 'name': 'alpha'}, {'color': 'green', 'name': 'alpha'}, ["color='blue'", "name='alpha'"]),
    (['green', '--name', 'alpha'], {}, {}, {}, ["color='green'", "name='alpha'"]),
    (['green'], {}, {}, {'color': 'red'}, ["color='green'", 'name=None']),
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
