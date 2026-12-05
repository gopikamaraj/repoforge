"""Feature tests for lowercasedcolorenvlistname, generated from its IR by RepoForge (Phase 0).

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
    @click.option('--color', type=click.LowercasedColorEnvListName(), multiple=True, envvar='APP_COLOR', **_default(defaults, 'color', None))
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
    expect_ok(result, ["color=('red',)", 'name=None'])


@rule('color_src', 'single-source', 'c002')
def test_color_src_env_only_c002():
    result = invoke([], env={'APP_COLOR': 'green'})
    expect_ok(result, ["color=('green',)", 'name=None'])


@rule('color_src', 'single-source', 'c003')
def test_color_src_config_only_c003():
    result = invoke([], default_map={'color': ('blue',)})
    expect_ok(result, ["color=('blue',)", 'name=None'])


@rule('color_src', 'source-pair', 'c004')
def test_color_src_cli_and_env_c004():
    result = invoke(['--color', 'red'], env={'APP_COLOR': 'green'})
    expect_ok(result, ["color=('red',)", 'name=None'])


@rule('color_src', 'source-pair', 'c005')
def test_color_src_cli_and_config_c005():
    result = invoke(['--color', 'red'], default_map={'color': ('blue',)})
    expect_ok(result, ["color=('red',)", 'name=None'])


@rule('color_src', 'source-pair', 'c006')
def test_color_src_cli_and_default_c006():
    result = invoke(['--color', 'red'], defaults={'color': ('red',)})
    expect_ok(result, ["color=('red',)", 'name=None'])


@rule('color_src', 'source-pair', 'c007')
def test_color_src_env_and_config_c007():
    result = invoke([], env={'APP_COLOR': 'green'}, default_map={'color': ('blue',)})
    expect_ok(result, ["color=('green',)", 'name=None'])


@rule('color_src', 'source-pair', 'c008')
def test_color_src_env_and_default_c008():
    result = invoke([], env={'APP_COLOR': 'green'}, defaults={'color': ('red',)})
    expect_ok(result, ["color=('green',)", 'name=None'])


@rule('color_src', 'source-pair', 'c009')
def test_color_src_config_and_default_c009():
    result = invoke([], default_map={'color': ('blue',)}, defaults={'color': ('red',)})
    expect_ok(result, ["color=('blue',)", 'name=None'])


@rule('name_src', 'single-source', 'c010')
def test_name_src_cli_only_c010():
    result = invoke(['--name', 'alpha'])
    expect_ok(result, ['color=()', "name='alpha'"])


@rule('name_src', 'single-source', 'c011')
def test_name_src_config_only_c011():
    result = invoke([], default_map={'name': 'beta'})
    expect_ok(result, ['color=()', "name='beta'"])


@rule('name_src', 'single-source', 'c012')
def test_name_src_default_only_c012():
    result = invoke([], defaults={'name': 'gamma'})
    expect_ok(result, ['color=()', "name='gamma'"])


@rule('name_src', 'source-pair', 'c013')
def test_name_src_cli_and_config_c013():
    result = invoke(['--name', 'alpha'], default_map={'name': 'beta'})
    expect_ok(result, ['color=()', "name='alpha'"])


@rule('name_src', 'source-pair', 'c014')
def test_name_src_cli_and_default_c014():
    result = invoke(['--name', 'alpha'], defaults={'name': 'gamma'})
    expect_ok(result, ['color=()', "name='alpha'"])


@rule('name_src', 'source-pair', 'c015')
def test_name_src_config_and_default_c015():
    result = invoke([], default_map={'name': 'beta'}, defaults={'name': 'gamma'})
    expect_ok(result, ['color=()', "name='beta'"])


@rule('color_split_env', 'env-list', 'c016')
def test_color_split_env_two_items_c016():
    result = invoke([], env={'APP_COLOR': 'red,green'})
    expect_ok(result, ["color=('red', 'green')", 'name=None'])


@rule('color_split_env', 'env-list', 'c017')
def test_color_split_env_spaces_c017():
    result = invoke([], env={'APP_COLOR': ' red , green '})
    expect_ok(result, ["color=('red', 'green')", 'name=None'])


@rule('color_split_env', 'env-list', 'c018')
def test_color_split_env_empty_item_c018():
    result = invoke([], env={'APP_COLOR': 'red,,green'})
    expect_ok(result, ["color=('red', 'green')", 'name=None'])


@rule('color_split_env', 'env-list', 'c019')
def test_color_split_env_one_item_c019():
    result = invoke([], env={'APP_COLOR': 'red'})
    expect_ok(result, ["color=('red',)", 'name=None'])


@rule('color_split_env', 'env-list', 'c020')
def test_color_split_env_trailing_c020():
    result = invoke([], env={'APP_COLOR': 'red,'})
    expect_ok(result, ["color=('red',)", 'name=None'])


@rule('color_lower', 'mixed-case', 'c021')
def test_color_lower_mixed_case_c021():
    result = invoke(['--color', 'MiXeD'])
    expect_error(result, "Error: Invalid value for '--color': 'MiXeD' is not an allowed value.")


@rule('color_lower', 'mixed-member', 'c022')
def test_color_lower_upper_red_c022():
    result = invoke(['--color', 'RED'])
    expect_ok(result, ["color=('red',)", 'name=None'])


@rule('color_one_of', 'member', 'c023')
def test_color_one_of_member_green_c023():
    result = invoke(['--color', 'green'])
    expect_ok(result, ["color=('green',)", 'name=None'])


@rule('color_one_of', 'member', 'c024')
def test_color_one_of_member_blue_c024():
    result = invoke(['--color', 'blue'])
    expect_ok(result, ["color=('blue',)", 'name=None'])


@rule('color_one_of', 'outsider', 'c025')
def test_color_one_of_outsider_c025():
    result = invoke(['--color', 'zz-outsider'])
    expect_error(result, "Error: Invalid value for '--color': 'zz-outsider' is not an allowed value.")


@rule('color_one_of', 'boundary', 'x001')
def test_color_one_of_extra_1_x001():
    result = invoke(['--color', '  red  '])
    expect_error(result, "Error: Invalid value for '--color': '  red  ' is not an allowed value.")


@rule('color_one_of', 'boundary', 'x002')
def test_color_one_of_extra_2_x002():
    result = invoke(['--color', 'red '])
    expect_error(result, "Error: Invalid value for '--color': 'red ' is not an allowed value.")


@rule('color_lower', 'boundary', 'x003')
def test_color_lower_extra_3_x003():
    result = invoke([], env={'APP_COLOR': 'RED'})
    expect_ok(result, ["color=('red',)", 'name=None'])


@rule('color_lower', 'boundary', 'x004')
def test_color_lower_extra_4_x004():
    result = invoke(['--color', 'Red'])
    expect_ok(result, ["color=('red',)", 'name=None'])


@rule('color_lower', 'boundary', 'x005')
def test_color_lower_extra_5_x005():
    result = invoke([], env={'APP_COLOR': 'Red'})
    expect_ok(result, ["color=('red',)", 'name=None'])


@rule('color_split_env', 'boundary', 'x006')
def test_color_split_env_extra_6_x006():
    result = invoke([], env={'APP_COLOR': '  red  '})
    expect_ok(result, ["color=('red',)", 'name=None'])


@rule('color_split_env', 'boundary', 'x007')
def test_color_split_env_extra_7_x007():
    result = invoke([], env={'APP_COLOR': 'red '})
    expect_ok(result, ["color=('red',)", 'name=None'])


@rule('color_split_env', 'boundary', 'x008')
def test_color_split_env_extra_8_x008():
    result = invoke([], env={'APP_COLOR': ' RED'})
    expect_ok(result, ["color=('red',)", 'name=None'])


@rule('color_split_env', 'boundary', 'x009')
def test_color_split_env_extra_9_x009():
    result = invoke([], env={'APP_COLOR': '   '})
    expect_ok(result, ['color=()', 'name=None'])


@rule('color_split_env', 'boundary', 'x010')
def test_color_split_env_extra_10_x010():
    result = invoke([], env={'APP_COLOR': 'red,,RED'})
    expect_ok(result, ["color=('red', 'red')", 'name=None'])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {'APP_COLOR': 'blue'}, {}, {}, ["color=('blue',)", 'name=None']),
    ([], {}, {'color': ('green', 'blue', 'blue')}, {}, ["color=('green', 'blue', 'blue')", 'name=None']),
    (['--color', 'blue', '--color', 'green', '--name', 'delta'], {'APP_COLOR': 'blue,blue'}, {}, {'name': 'delta'}, ["color=('blue', 'green')", "name='delta'"]),
    (['--color', 'red', '--name', 'gamma'], {'APP_COLOR': 'green,blue,blue'}, {'color': ('blue', 'blue'), 'name': 'alpha'}, {}, ["color=('red',)", "name='gamma'"]),
    ([], {}, {'name': 'delta'}, {}, ['color=()', "name='delta'"]),
    ([], {}, {'color': ('red', 'blue', 'red')}, {}, ["color=('red', 'blue', 'red')", 'name=None']),
    (['--color', 'blue', '--color', 'red'], {}, {'color': ('green', 'green', 'blue')}, {'color': ('blue',)}, ["color=('blue', 'red')", 'name=None']),
    ([], {}, {'name': 'alpha'}, {}, ['color=()', "name='alpha'"]),
    (['--name', 'delta'], {}, {}, {}, ['color=()', "name='delta'"]),
    (['--color', 'blue', '--color', 'blue'], {}, {'color': ('blue', 'red')}, {}, ["color=('blue', 'blue')", 'name=None']),
    (['--name', 'delta'], {'APP_COLOR': 'red,green,green'}, {}, {}, ["color=('red', 'green', 'green')", "name='delta'"]),
    ([], {}, {}, {}, ['color=()', 'name=None']),
    (['--color', 'red', '--color', 'red'], {}, {}, {}, ["color=('red', 'red')", 'name=None']),
    (['--color', 'green', '--color', 'blue'], {}, {}, {'color': ('red', 'green', 'blue'), 'name': 'delta'}, ["color=('green', 'blue')", "name='delta'"]),
    (['--color', 'blue'], {}, {}, {'color': ('blue', 'blue')}, ["color=('blue',)", 'name=None']),
    (['--color', 'red'], {'APP_COLOR': 'green,green'}, {}, {}, ["color=('red',)", 'name=None']),
    (['--color', 'blue', '--color', 'green'], {}, {}, {}, ["color=('blue', 'green')", 'name=None']),
    (['--color', 'red', '--color', 'red', '--color', 'red', '--name', 'gamma'], {}, {}, {}, ["color=('red', 'red', 'red')", "name='gamma'"]),
    (['--color', 'green', '--color', 'red', '--name', 'delta'], {}, {}, {}, ["color=('green', 'red')", "name='delta'"]),
    (['--color', 'red', '--color', 'green', '--color', 'green'], {}, {'name': 'beta'}, {'color': ('green', 'red', 'blue'), 'name': 'delta'}, ["color=('red', 'green', 'green')", "name='beta'"]),
    (['--name', 'gamma', '--color', 'green', '--color', 'blue', '--color', 'blue'], {}, {}, {'name': 'gamma'}, ["color=('green', 'blue', 'blue')", "name='gamma'"]),
    ([], {'APP_COLOR': 'green,red,green'}, {}, {}, ["color=('green', 'red', 'green')", 'name=None']),
    ([], {'APP_COLOR': 'green,red,red'}, {}, {'color': ('green', 'green', 'green')}, ["color=('green', 'red', 'red')", 'name=None']),
    ([], {'APP_COLOR': 'blue,green'}, {}, {'name': 'beta'}, ["color=('blue', 'green')", "name='beta'"]),
    (['--color', 'blue', '--name', 'alpha'], {}, {}, {}, ["color=('blue',)", "name='alpha'"]),
    (['--color', 'red', '--color', 'red', '--color', 'green'], {}, {}, {}, ["color=('red', 'red', 'green')", 'name=None']),
    (['--color', 'red'], {'APP_COLOR': 'red'}, {}, {'name': 'beta'}, ["color=('red',)", "name='beta'"]),
    ([], {}, {'name': 'delta', 'color': ('green', 'green', 'red')}, {}, ["color=('green', 'green', 'red')", "name='delta'"]),
    (['--color', 'blue'], {}, {}, {'name': 'alpha'}, ["color=('blue',)", "name='alpha'"]),
    (['--color', 'green', '--name', 'gamma'], {}, {'name': 'gamma'}, {}, ["color=('green',)", "name='gamma'"]),
    (['--color', 'blue', '--color', 'blue', '--color', 'red'], {}, {'name': 'beta'}, {}, ["color=('blue', 'blue', 'red')", "name='beta'"]),
    ([], {}, {'color': ('red', 'red', 'red')}, {}, ["color=('red', 'red', 'red')", 'name=None']),
    (['--color', 'green', '--color', 'blue', '--color', 'red'], {}, {'name': 'alpha'}, {'name': 'alpha', 'color': ('green', 'green', 'blue')}, ["color=('green', 'blue', 'red')", "name='alpha'"]),
    (['--name', 'gamma', '--color', 'red', '--color', 'green', '--color', 'blue'], {}, {}, {'color': ('green', 'blue')}, ["color=('red', 'green', 'blue')", "name='gamma'"]),
    (['--name', 'beta', '--color', 'green', '--color', 'green', '--color', 'red'], {}, {'name': 'gamma'}, {'color': ('blue', 'blue', 'green')}, ["color=('green', 'green', 'red')", "name='beta'"]),
    (['--color', 'blue'], {}, {'name': 'delta'}, {'name': 'gamma'}, ["color=('blue',)", "name='delta'"]),
    (['--color', 'red', '--color', 'green'], {}, {}, {}, ["color=('red', 'green')", 'name=None']),
    (['--color', 'red'], {}, {'color': ('red', 'green')}, {}, ["color=('red',)", 'name=None']),
    (['--name', 'alpha'], {'APP_COLOR': 'blue,blue,blue'}, {}, {}, ["color=('blue', 'blue', 'blue')", "name='alpha'"]),
    (['--name', 'alpha', '--color', 'blue', '--color', 'red'], {}, {}, {}, ["color=('blue', 'red')", "name='alpha'"]),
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
