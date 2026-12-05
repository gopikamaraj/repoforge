"""Feature tests for lowercasedletterscolorname, generated from its IR by RepoForge (Phase 0).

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
    @click.option('--color', type=click.LowercasedLettersColorName(), envvar='APP_COLOR', **_default(defaults, 'color', None))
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
    result = invoke(['--color', 'red'])
    expect_ok(result, ["color='red'", 'name=None'])


@rule('color_src', 'single-source', 'c002')
def test_color_src_env_only_c002():
    result = invoke([], env={'APP_COLOR': 'green'})
    expect_ok(result, ["color='green'", 'name=None'])


@rule('color_src', 'single-source', 'c003')
def test_color_src_config_only_c003():
    result = invoke([], default_map={'color': 'blue'})
    expect_ok(result, ["color='blue'", 'name=None'])


@rule('color_src', 'single-source', 'c004')
def test_color_src_default_only_c004():
    result = invoke([], defaults={'color': 'red'})
    expect_ok(result, ["color='red'", 'name=None'])


@rule('color_src', 'source-pair', 'c005')
def test_color_src_cli_and_env_c005():
    result = invoke(['--color', 'red'], env={'APP_COLOR': 'green'})
    expect_ok(result, ["color='red'", 'name=None'])


@rule('color_src', 'source-pair', 'c006')
def test_color_src_cli_and_config_c006():
    result = invoke(['--color', 'red'], default_map={'color': 'blue'})
    expect_ok(result, ["color='red'", 'name=None'])


@rule('color_src', 'source-pair', 'c007')
def test_color_src_cli_and_default_c007():
    result = invoke(['--color', 'red'], defaults={'color': 'red'})
    expect_ok(result, ["color='red'", 'name=None'])


@rule('color_src', 'source-pair', 'c008')
def test_color_src_env_and_config_c008():
    result = invoke([], env={'APP_COLOR': 'green'}, default_map={'color': 'blue'})
    expect_ok(result, ["color='green'", 'name=None'])


@rule('color_src', 'source-pair', 'c009')
def test_color_src_env_and_default_c009():
    result = invoke([], env={'APP_COLOR': 'green'}, defaults={'color': 'red'})
    expect_ok(result, ["color='green'", 'name=None'])


@rule('color_src', 'source-pair', 'c010')
def test_color_src_config_and_default_c010():
    result = invoke([], default_map={'color': 'blue'}, defaults={'color': 'red'})
    expect_ok(result, ["color='blue'", 'name=None'])


@rule('name_src', 'single-source', 'c011')
def test_name_src_cli_only_c011():
    result = invoke(['--name', 'alpha'])
    expect_ok(result, ['color=None', "name='alpha'"])


@rule('name_src', 'single-source', 'c012')
def test_name_src_config_only_c012():
    result = invoke([], default_map={'name': 'beta'})
    expect_ok(result, ['color=None', "name='beta'"])


@rule('name_src', 'single-source', 'c013')
def test_name_src_default_only_c013():
    result = invoke([], defaults={'name': 'gamma'})
    expect_ok(result, ['color=None', "name='gamma'"])


@rule('name_src', 'source-pair', 'c014')
def test_name_src_cli_and_config_c014():
    result = invoke(['--name', 'alpha'], default_map={'name': 'beta'})
    expect_ok(result, ['color=None', "name='alpha'"])


@rule('name_src', 'source-pair', 'c015')
def test_name_src_cli_and_default_c015():
    result = invoke(['--name', 'alpha'], defaults={'name': 'gamma'})
    expect_ok(result, ['color=None', "name='alpha'"])


@rule('name_src', 'source-pair', 'c016')
def test_name_src_config_and_default_c016():
    result = invoke([], default_map={'name': 'beta'}, defaults={'name': 'gamma'})
    expect_ok(result, ['color=None', "name='beta'"])


@rule('color_lower', 'mixed-case', 'c017')
def test_color_lower_mixed_case_c017():
    result = invoke(['--color', 'MiXeD'])
    expect_error(result, "Error: Invalid value for '--color': 'MiXeD' is not an allowed value.")


@rule('color_lower', 'mixed-member', 'c018')
def test_color_lower_upper_red_c018():
    result = invoke(['--color', 'RED'])
    expect_ok(result, ["color='red'", 'name=None'])


@rule('color_pattern', 'mismatch', 'c019')
def test_color_pattern_mismatch_c019():
    result = invoke(['--color', '!!'])
    expect_error(result, "Error: Invalid value for '--color': '!!' does not match the required pattern.")


@rule('color_one_of', 'member', 'c020')
def test_color_one_of_member_green_c020():
    result = invoke(['--color', 'green'])
    expect_ok(result, ["color='green'", 'name=None'])


@rule('color_one_of', 'member', 'c021')
def test_color_one_of_member_blue_c021():
    result = invoke(['--color', 'blue'])
    expect_ok(result, ["color='blue'", 'name=None'])


@rule('color_one_of', 'outsider', 'c022')
def test_color_one_of_outsider_c022():
    result = invoke(['--color', 'zz-outsider'])
    expect_error(result, "Error: Invalid value for '--color': 'zz-outsider' does not match the required pattern.")


@rule('color_pattern', 'boundary', 'x001')
def test_color_pattern_extra_1_x001():
    result = invoke(['--color', '  red  '])
    expect_error(result, "Error: Invalid value for '--color': '  red  ' does not match the required pattern.")


@rule('color_pattern', 'boundary', 'x002')
def test_color_pattern_extra_2_x002():
    result = invoke([], env={'APP_COLOR': '  red  '})
    expect_error(result, "Error: Invalid value for '--color': '  red  ' does not match the required pattern.")


@rule('color_one_of', 'boundary', 'x003')
def test_color_one_of_extra_3_x003():
    result = invoke(['--color', 'redx'])
    expect_error(result, "Error: Invalid value for '--color': 'redx' is not an allowed value.")


@rule('color_one_of', 'boundary', 'x004')
def test_color_one_of_extra_4_x004():
    result = invoke([], env={'APP_COLOR': 'redx'})
    expect_error(result, "Error: Invalid value for '--color': 'redx' is not an allowed value.")


@rule('color_one_of', 'boundary', 'x005')
def test_color_one_of_extra_5_x005():
    result = invoke(['--color', 'greenx'])
    expect_error(result, "Error: Invalid value for '--color': 'greenx' is not an allowed value.")


@rule('color_lower', 'boundary', 'x006')
def test_color_lower_extra_6_x006():
    result = invoke([], env={'APP_COLOR': 'RED'})
    expect_ok(result, ["color='red'", 'name=None'])


@rule('color_lower', 'boundary', 'x007')
def test_color_lower_extra_7_x007():
    result = invoke(['--color', 'Red'])
    expect_ok(result, ["color='red'", 'name=None'])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {'APP_COLOR': 'red'}, {}, {'color': 'green'}, ["color='red'", 'name=None']),
    ([], {}, {'color': 'blue'}, {'name': 'delta'}, ["color='blue'", "name='delta'"]),
    (['--name', 'gamma'], {}, {}, {'name': 'gamma', 'color': 'green'}, ["color='green'", "name='gamma'"]),
    (['--color', 'red', '--name', 'delta'], {}, {'color': 'blue', 'name': 'delta'}, {}, ["color='red'", "name='delta'"]),
    ([], {}, {'name': 'alpha'}, {'color': 'blue'}, ["color='blue'", "name='alpha'"]),
    ([], {}, {'name': 'delta'}, {}, ['color=None', "name='delta'"]),
    (['--name', 'gamma'], {}, {'color': 'blue', 'name': 'delta'}, {'color': 'blue'}, ["color='blue'", "name='gamma'"]),
    (['--color', 'green'], {}, {}, {'color': 'blue'}, ["color='green'", 'name=None']),
    (['--color', 'blue'], {}, {}, {}, ["color='blue'", 'name=None']),
    ([], {}, {'name': 'gamma'}, {}, ['color=None', "name='gamma'"]),
    (['--name', 'delta'], {}, {}, {}, ['color=None', "name='delta'"]),
    ([], {}, {'color': 'blue', 'name': 'delta'}, {}, ["color='blue'", "name='delta'"]),
    (['--color', 'blue'], {}, {}, {'name': 'gamma', 'color': 'green'}, ["color='blue'", "name='gamma'"]),
    (['--name', 'beta'], {}, {}, {'name': 'beta'}, ['color=None', "name='beta'"]),
    (['--name', 'gamma', '--color', 'blue'], {'APP_COLOR': 'blue'}, {}, {}, ["color='blue'", "name='gamma'"]),
    ([], {}, {'name': 'delta'}, {'color': 'green', 'name': 'alpha'}, ["color='green'", "name='delta'"]),
    (['--color', 'red'], {}, {'color': 'green'}, {}, ["color='red'", 'name=None']),
    ([], {}, {}, {}, ['color=None', 'name=None']),
    (['--name', 'gamma'], {'APP_COLOR': 'blue'}, {}, {'color': 'red'}, ["color='blue'", "name='gamma'"]),
    (['--name', 'beta', '--color', 'blue'], {'APP_COLOR': 'red'}, {}, {}, ["color='blue'", "name='beta'"]),
    (['--color', 'green'], {}, {}, {}, ["color='green'", 'name=None']),
    ([], {}, {}, {'color': 'blue'}, ["color='blue'", 'name=None']),
    (['--name', 'gamma'], {}, {}, {'name': 'gamma'}, ['color=None', "name='gamma'"]),
    (['--name', 'alpha'], {'APP_COLOR': 'blue'}, {}, {}, ["color='blue'", "name='alpha'"]),
    (['--name', 'delta'], {'APP_COLOR': 'green'}, {}, {}, ["color='green'", "name='delta'"]),
    (['--color', 'red'], {}, {'name': 'beta'}, {'name': 'gamma'}, ["color='red'", "name='beta'"]),
    (['--name', 'delta'], {'APP_COLOR': 'blue'}, {}, {}, ["color='blue'", "name='delta'"]),
    (['--color', 'blue'], {}, {}, {'name': 'beta'}, ["color='blue'", "name='beta'"]),
    (['--name', 'beta'], {}, {}, {'color': 'blue'}, ["color='blue'", "name='beta'"]),
    (['--name', 'delta'], {}, {'color': 'red', 'name': 'gamma'}, {}, ["color='red'", "name='delta'"]),
    ([], {}, {}, {'name': 'delta', 'color': 'blue'}, ["color='blue'", "name='delta'"]),
    (['--name', 'gamma', '--color', 'red'], {}, {'color': 'red'}, {}, ["color='red'", "name='gamma'"]),
    ([], {'APP_COLOR': 'red'}, {'name': 'delta'}, {'color': 'blue'}, ["color='red'", "name='delta'"]),
    (['--color', 'blue'], {}, {'color': 'blue'}, {'color': 'green', 'name': 'alpha'}, ["color='blue'", "name='alpha'"]),
    (['--color', 'blue'], {}, {}, {'color': 'blue'}, ["color='blue'", 'name=None']),
    (['--color', 'blue', '--name', 'beta'], {}, {}, {'color': 'blue', 'name': 'delta'}, ["color='blue'", "name='beta'"]),
    (['--name', 'beta', '--color', 'blue'], {'APP_COLOR': 'blue'}, {'color': 'green'}, {'color': 'green'}, ["color='blue'", "name='beta'"]),
    ([], {}, {}, {'name': 'delta'}, ['color=None', "name='delta'"]),
    (['--color', 'blue', '--name', 'alpha'], {}, {}, {'color': 'blue', 'name': 'beta'}, ["color='blue'", "name='alpha'"]),
    (['--color', 'blue'], {}, {}, {'color': 'red'}, ["color='blue'", 'name=None']),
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
