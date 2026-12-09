"""Feature tests for lowercasedsizescale, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ('APP_TEXT',)


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.option('--text', type=click.LowercasedSizeScale(), multiple=True, envvar='APP_TEXT', **_default(defaults, 'text', None))
    @click.option('--name', **_default(defaults, 'name', None))
    def cli(text, name):
        click.echo(f"text={text!r}")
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
    assert not any(out.startswith(('text=', 'name=')) for out in result.output.splitlines())


@rule('text_src', 'single-source', 'c001')
@rule('text_value_map', 'map-name', 'c001')
def test_text_src_cli_only_c001():
    result = invoke(['--text', 'small'])
    expect_ok(result, ['text=(1,)', 'name=None'])


@rule('text_src', 'single-source', 'c002')
@rule('text_value_map', 'map-env', 'c002')
def test_text_src_env_only_c002():
    result = invoke([], env={'APP_TEXT': 'large'})
    expect_ok(result, ['text=(3,)', 'name=None'])


@rule('text_src', 'single-source', 'c003')
def test_text_src_config_only_c003():
    result = invoke([], default_map={'text': ('small',)})
    expect_ok(result, ['text=(1,)', 'name=None'])


@rule('text_src', 'source-pair', 'c004')
def test_text_src_cli_and_env_c004():
    result = invoke(['--text', 'small'], env={'APP_TEXT': 'large'})
    expect_ok(result, ['text=(1,)', 'name=None'])


@rule('text_src', 'source-pair', 'c005')
def test_text_src_cli_and_config_c005():
    result = invoke(['--text', 'small'], default_map={'text': ('small',)})
    expect_ok(result, ['text=(1,)', 'name=None'])


@rule('text_src', 'source-pair', 'c006')
def test_text_src_cli_and_default_c006():
    result = invoke(['--text', 'small'], defaults={'text': ('large',)})
    expect_ok(result, ['text=(1,)', 'name=None'])


@rule('text_src', 'source-pair', 'c007')
def test_text_src_env_and_config_c007():
    result = invoke([], env={'APP_TEXT': 'large'}, default_map={'text': ('small',)})
    expect_ok(result, ['text=(3,)', 'name=None'])


@rule('text_src', 'source-pair', 'c008')
def test_text_src_env_and_default_c008():
    result = invoke([], env={'APP_TEXT': 'large'}, defaults={'text': ('large',)})
    expect_ok(result, ['text=(3,)', 'name=None'])


@rule('text_src', 'source-pair', 'c009')
def test_text_src_config_and_default_c009():
    result = invoke([], default_map={'text': ('small',)}, defaults={'text': ('large',)})
    expect_ok(result, ['text=(1,)', 'name=None'])


@rule('name_src', 'single-source', 'c010')
def test_name_src_cli_only_c010():
    result = invoke(['--name', 'alpha'])
    expect_ok(result, ['text=()', "name='alpha'"])


@rule('name_src', 'single-source', 'c011')
def test_name_src_config_only_c011():
    result = invoke([], default_map={'name': 'beta'})
    expect_ok(result, ['text=()', "name='beta'"])


@rule('name_src', 'single-source', 'c012')
def test_name_src_default_only_c012():
    result = invoke([], defaults={'name': 'gamma'})
    expect_ok(result, ['text=()', "name='gamma'"])


@rule('name_src', 'source-pair', 'c013')
def test_name_src_cli_and_config_c013():
    result = invoke(['--name', 'alpha'], default_map={'name': 'beta'})
    expect_ok(result, ['text=()', "name='alpha'"])


@rule('name_src', 'source-pair', 'c014')
def test_name_src_cli_and_default_c014():
    result = invoke(['--name', 'alpha'], defaults={'name': 'gamma'})
    expect_ok(result, ['text=()', "name='alpha'"])


@rule('name_src', 'source-pair', 'c015')
def test_name_src_config_and_default_c015():
    result = invoke([], default_map={'name': 'beta'}, defaults={'name': 'gamma'})
    expect_ok(result, ['text=()', "name='beta'"])


@rule('text_lower', 'mixed-case', 'c016')
def test_text_lower_mixed_case_c016():
    result = invoke(['--text', 'MiXeD'])
    expect_error(result, "Error: Invalid value for '--text': 'mixed' is not a known name.")


@rule('text_value_map', 'map-name', 'c017')
def test_text_value_map_name_large_c017():
    result = invoke(['--text', 'large'])
    expect_ok(result, ['text=(3,)', 'name=None'])


@rule('text_value_map', 'map-case', 'c018')
def test_text_value_map_upper_case_name_c018():
    result = invoke(['--text', 'SMALL'])
    expect_ok(result, ['text=(1,)', 'name=None'])


@rule('text_value_map', 'map-case', 'c019')
def test_text_value_map_mixed_case_name_c019():
    result = invoke(['--text', 'Large'])
    expect_ok(result, ['text=(3,)', 'name=None'])


@rule('text_value_map', 'map-space', 'c020')
def test_text_value_map_padded_name_c020():
    result = invoke(['--text', '  small '])
    expect_error(result, "Error: Invalid value for '--text': '  small ' is not a known name.")


@rule('text_value_map', 'map-miss', 'c021')
def test_text_value_map_unknown_name_c021():
    result = invoke(['--text', 'zz-unknown'])
    expect_error(result, "Error: Invalid value for '--text': 'zz-unknown' is not a known name.")


@rule('text_value_map', 'map-miss', 'c022')
def test_text_value_map_name_prefix_c022():
    result = invoke(['--text', 'smal'])
    expect_error(result, "Error: Invalid value for '--text': 'smal' is not a known name.")


@rule('text_value_map', 'map-miss', 'c023')
def test_text_value_map_name_with_suffix_c023():
    result = invoke(['--text', 'smallx'])
    expect_error(result, "Error: Invalid value for '--text': 'smallx' is not a known name.")


@rule('text_value_map', 'map-miss', 'c024')
def test_text_value_map_empty_c024():
    result = invoke(['--text', ''])
    expect_error(result, "Error: Invalid value for '--text': '' is not a known name.")


@rule('text_value_map', 'map-miss', 'c025')
def test_text_value_map_number_text_c025():
    result = invoke(['--text', '1'])
    expect_error(result, "Error: Invalid value for '--text': '1' is not a known name.")


@rule('text_lower', 'boundary', 'x001')
def test_text_lower_extra_1_x001():
    result = invoke(['--text', 'ALPHA'])
    expect_error(result, "Error: Invalid value for '--text': 'alpha' is not a known name.")


@rule('text_lower', 'boundary', 'x002')
def test_text_lower_extra_2_x002():
    result = invoke([], env={'APP_TEXT': 'ALPHA'})
    expect_error(result, "Error: Invalid value for '--text': 'alpha' is not a known name.")


@rule('text_lower', 'boundary', 'x003')
def test_text_lower_extra_3_x003():
    result = invoke([], env={'APP_TEXT': 'MiXeD'})
    expect_error(result, "Error: Invalid value for '--text': 'mixed' is not a known name.")


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {'APP_TEXT': 'large'}, {'text': ('small', 'large')}, {}, ['text=(3,)', 'name=None']),
    (['--name', 'gamma', '--text', 'large', '--text', 'small'], {}, {}, {'name': 'alpha'}, ['text=(3, 1)', "name='gamma'"]),
    (['--text', 'large'], {'APP_TEXT': 'large small'}, {}, {'text': ('small', 'large', 'large')}, ['text=(3,)', 'name=None']),
    (['--text', 'large', '--text', 'small', '--text', 'large', '--name', 'gamma'], {}, {'name': 'alpha'}, {}, ['text=(3, 1, 3)', "name='gamma'"]),
    ([], {}, {'name': 'delta'}, {}, ['text=()', "name='delta'"]),
    (['--name', 'alpha'], {}, {'text': ('small', 'small', 'large')}, {'name': 'beta'}, ['text=(1, 1, 3)', "name='alpha'"]),
    ([], {}, {'text': ('large', 'large', 'small')}, {'name': 'gamma'}, ['text=(3, 3, 1)', "name='gamma'"]),
    (['--name', 'alpha'], {}, {}, {}, ['text=()', "name='alpha'"]),
    ([], {}, {}, {}, ['text=()', 'name=None']),
    ([], {}, {'text': ('large', 'small', 'large')}, {'text': ('large', 'large'), 'name': 'gamma'}, ['text=(3, 1, 3)', "name='gamma'"]),
    (['--name', 'gamma'], {}, {'name': 'beta'}, {}, ['text=()', "name='gamma'"]),
    (['--text', 'large', '--text', 'large'], {}, {'text': ('small', 'large', 'large'), 'name': 'beta'}, {}, ['text=(3, 3)', "name='beta'"]),
    ([], {}, {'text': ('large', 'small', 'large'), 'name': 'beta'}, {}, ['text=(3, 1, 3)', "name='beta'"]),
    (['--text', 'large', '--text', 'small', '--name', 'beta'], {}, {}, {}, ['text=(3, 1)', "name='beta'"]),
    (['--name', 'alpha', '--text', 'large', '--text', 'small', '--text', 'large'], {'APP_TEXT': 'large large'}, {'name': 'beta', 'text': ('small',)}, {'name': 'beta'}, ['text=(3, 1, 3)', "name='alpha'"]),
    (['--text', 'large', '--text', 'small'], {}, {}, {'name': 'delta'}, ['text=(3, 1)', "name='delta'"]),
    (['--name', 'delta'], {}, {}, {'name': 'gamma'}, ['text=()', "name='delta'"]),
    (['--name', 'delta'], {}, {}, {'text': ('large', 'small', 'small')}, ['text=(3, 1, 1)', "name='delta'"]),
    (['--text', 'large', '--text', 'small', '--text', 'small'], {}, {'text': ('large', 'large', 'large')}, {}, ['text=(3, 1, 1)', 'name=None']),
    (['--text', 'large', '--text', 'small'], {'APP_TEXT': 'large'}, {'name': 'alpha'}, {}, ['text=(3, 1)', "name='alpha'"]),
    ([], {'APP_TEXT': 'large small'}, {}, {'name': 'delta'}, ['text=(3, 1)', "name='delta'"]),
    (['--text', 'small', '--text', 'small', '--name', 'beta'], {}, {}, {}, ['text=(1, 1)', "name='beta'"]),
    ([], {'APP_TEXT': 'small large large'}, {'text': ('small', 'large')}, {'text': ('small', 'large', 'large')}, ['text=(1, 3, 3)', 'name=None']),
    (['--text', 'small', '--text', 'small', '--text', 'large'], {}, {}, {}, ['text=(1, 1, 3)', 'name=None']),
    (['--text', 'small'], {'APP_TEXT': 'small'}, {}, {'name': 'beta'}, ['text=(1,)', "name='beta'"]),
    ([], {}, {'name': 'delta', 'text': ('large', 'large', 'small')}, {}, ['text=(3, 3, 1)', "name='delta'"]),
    (['--text', 'large'], {}, {}, {'name': 'alpha'}, ['text=(3,)', "name='alpha'"]),
    (['--text', 'large', '--name', 'gamma'], {}, {'name': 'gamma'}, {}, ['text=(3,)', "name='gamma'"]),
    (['--text', 'small', '--text', 'large', '--text', 'large'], {}, {'name': 'beta'}, {'text': ('large',)}, ['text=(1, 3, 3)', "name='beta'"]),
    ([], {'APP_TEXT': 'small large large'}, {'name': 'beta'}, {}, ['text=(1, 3, 3)', "name='beta'"]),
    (['--text', 'large', '--name', 'alpha'], {}, {}, {}, ['text=(3,)', "name='alpha'"]),
    (['--name', 'gamma', '--text', 'small', '--text', 'large', '--text', 'large'], {'APP_TEXT': 'small'}, {}, {}, ['text=(1, 3, 3)', "name='gamma'"]),
    (['--name', 'beta', '--text', 'large', '--text', 'large', '--text', 'small'], {}, {'name': 'gamma'}, {'text': ('large', 'large', 'large')}, ['text=(3, 3, 1)', "name='beta'"]),
    ([], {}, {'text': ('small', 'small')}, {}, ['text=(1, 1)', 'name=None']),
    (['--text', 'small', '--text', 'large'], {}, {}, {}, ['text=(1, 3)', 'name=None']),
    (['--text', 'small'], {}, {'text': ('small', 'large')}, {}, ['text=(1,)', 'name=None']),
    (['--name', 'alpha'], {'APP_TEXT': 'large large large'}, {}, {'text': ('small',)}, ['text=(3, 3, 3)', "name='alpha'"]),
    (['--name', 'beta'], {}, {}, {'text': ('small', 'large')}, ['text=(1, 3)', "name='beta'"]),
    (['--text', 'small', '--name', 'delta'], {}, {}, {}, ['text=(1,)', "name='delta'"]),
    ([], {}, {}, {'text': ('small', 'large', 'large')}, ['text=(1, 3, 3)', 'name=None']),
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
