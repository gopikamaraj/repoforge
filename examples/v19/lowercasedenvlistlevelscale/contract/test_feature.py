"""Feature tests for lowercasedenvlistlevelscale, generated from its IR by RepoForge (Phase 0).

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
    @click.option('--text', type=click.LowercasedEnvListLevelScale(), multiple=True, envvar='APP_TEXT', **_default(defaults, 'text', None))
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
    result = invoke(['--text', 'low'])
    expect_ok(result, ['text=(1,)', 'name=None'])


@rule('text_src', 'single-source', 'c002')
@rule('text_value_map', 'map-env', 'c002')
def test_text_src_env_only_c002():
    result = invoke([], env={'APP_TEXT': 'medium'})
    expect_ok(result, ['text=(5,)', 'name=None'])


@rule('text_src', 'single-source', 'c003')
def test_text_src_config_only_c003():
    result = invoke([], default_map={'text': ('high',)})
    expect_ok(result, ['text=(10,)', 'name=None'])


@rule('text_src', 'source-pair', 'c004')
def test_text_src_cli_and_env_c004():
    result = invoke(['--text', 'low'], env={'APP_TEXT': 'medium'})
    expect_ok(result, ['text=(1,)', 'name=None'])


@rule('text_src', 'source-pair', 'c005')
def test_text_src_cli_and_config_c005():
    result = invoke(['--text', 'low'], default_map={'text': ('high',)})
    expect_ok(result, ['text=(1,)', 'name=None'])


@rule('text_src', 'source-pair', 'c006')
def test_text_src_cli_and_default_c006():
    result = invoke(['--text', 'low'], defaults={'text': ('low',)})
    expect_ok(result, ['text=(1,)', 'name=None'])


@rule('text_src', 'source-pair', 'c007')
def test_text_src_env_and_config_c007():
    result = invoke([], env={'APP_TEXT': 'medium'}, default_map={'text': ('high',)})
    expect_ok(result, ['text=(5,)', 'name=None'])


@rule('text_src', 'source-pair', 'c008')
def test_text_src_env_and_default_c008():
    result = invoke([], env={'APP_TEXT': 'medium'}, defaults={'text': ('low',)})
    expect_ok(result, ['text=(5,)', 'name=None'])


@rule('text_src', 'source-pair', 'c009')
def test_text_src_config_and_default_c009():
    result = invoke([], default_map={'text': ('high',)}, defaults={'text': ('low',)})
    expect_ok(result, ['text=(10,)', 'name=None'])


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


@rule('text_split_env', 'env-list', 'c016')
def test_text_split_env_two_items_c016():
    result = invoke([], env={'APP_TEXT': 'low,medium'})
    expect_ok(result, ['text=(1, 5)', 'name=None'])


@rule('text_split_env', 'env-list', 'c017')
def test_text_split_env_spaces_c017():
    result = invoke([], env={'APP_TEXT': ' low , medium '})
    expect_ok(result, ['text=(1, 5)', 'name=None'])


@rule('text_split_env', 'env-list', 'c018')
def test_text_split_env_empty_item_c018():
    result = invoke([], env={'APP_TEXT': 'low,,medium'})
    expect_ok(result, ['text=(1, 5)', 'name=None'])


@rule('text_split_env', 'env-list', 'c019')
def test_text_split_env_one_item_c019():
    result = invoke([], env={'APP_TEXT': 'low'})
    expect_ok(result, ['text=(1,)', 'name=None'])


@rule('text_split_env', 'env-list', 'c020')
def test_text_split_env_trailing_c020():
    result = invoke([], env={'APP_TEXT': 'low,'})
    expect_ok(result, ['text=(1,)', 'name=None'])


@rule('text_lower', 'mixed-case', 'c021')
def test_text_lower_mixed_case_c021():
    result = invoke(['--text', 'MiXeD'])
    expect_error(result, "Error: Invalid value for '--text': 'mixed' is not a known name.")


@rule('text_value_map', 'map-name', 'c022')
def test_text_value_map_name_medium_c022():
    result = invoke(['--text', 'medium'])
    expect_ok(result, ['text=(5,)', 'name=None'])


@rule('text_value_map', 'map-name', 'c023')
def test_text_value_map_name_high_c023():
    result = invoke(['--text', 'high'])
    expect_ok(result, ['text=(10,)', 'name=None'])


@rule('text_value_map', 'map-case', 'c024')
def test_text_value_map_upper_case_name_c024():
    result = invoke(['--text', 'LOW'])
    expect_ok(result, ['text=(1,)', 'name=None'])


@rule('text_value_map', 'map-case', 'c025')
def test_text_value_map_mixed_case_name_c025():
    result = invoke(['--text', 'High'])
    expect_ok(result, ['text=(10,)', 'name=None'])


@rule('text_value_map', 'map-space', 'c026')
def test_text_value_map_padded_name_c026():
    result = invoke(['--text', '  low '])
    expect_error(result, "Error: Invalid value for '--text': '  low ' is not a known name.")


@rule('text_value_map', 'map-miss', 'c027')
def test_text_value_map_unknown_name_c027():
    result = invoke(['--text', 'zz-unknown'])
    expect_error(result, "Error: Invalid value for '--text': 'zz-unknown' is not a known name.")


@rule('text_value_map', 'map-miss', 'c028')
def test_text_value_map_name_prefix_c028():
    result = invoke(['--text', 'lo'])
    expect_error(result, "Error: Invalid value for '--text': 'lo' is not a known name.")


@rule('text_value_map', 'map-miss', 'c029')
def test_text_value_map_name_with_suffix_c029():
    result = invoke(['--text', 'lowx'])
    expect_error(result, "Error: Invalid value for '--text': 'lowx' is not a known name.")


@rule('text_value_map', 'map-miss', 'c030')
def test_text_value_map_empty_c030():
    result = invoke(['--text', ''])
    expect_error(result, "Error: Invalid value for '--text': '' is not a known name.")


@rule('text_value_map', 'map-miss', 'c031')
def test_text_value_map_number_text_c031():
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


@rule('text_split_env', 'boundary', 'x004')
def test_text_split_env_extra_4_x004():
    result = invoke([], env={'APP_TEXT': '  padded  '})
    expect_error(result, "Error: Invalid value for '--text': 'padded' is not a known name.")


@rule('text_split_env', 'boundary', 'x005')
def test_text_split_env_extra_5_x005():
    result = invoke([], env={'APP_TEXT': '\tbeta '})
    expect_error(result, "Error: Invalid value for '--text': 'beta' is not a known name.")


@rule('text_split_env', 'boundary', 'x006')
def test_text_split_env_extra_6_x006():
    result = invoke([], env={'APP_TEXT': ' gamma'})
    expect_error(result, "Error: Invalid value for '--text': 'gamma' is not a known name.")


@rule('text_split_env', 'boundary', 'x007')
def test_text_split_env_extra_7_x007():
    result = invoke([], env={'APP_TEXT': '   '})
    expect_ok(result, ['text=()', 'name=None'])


@rule('text_split_env', 'boundary', 'x008')
def test_text_split_env_extra_8_x008():
    result = invoke([], env={'APP_TEXT': ','})
    expect_ok(result, ['text=()', 'name=None'])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {'APP_TEXT': 'high'}, {}, {}, ['text=(10,)', 'name=None']),
    ([], {}, {'text': ('medium', 'high', 'high')}, {}, ['text=(5, 10, 10)', 'name=None']),
    (['--text', 'high', '--text', 'medium', '--name', 'delta'], {'APP_TEXT': 'high,high'}, {}, {'name': 'delta'}, ['text=(10, 5)', "name='delta'"]),
    (['--text', 'low', '--name', 'gamma'], {'APP_TEXT': 'medium,high,high'}, {'text': ('high', 'high'), 'name': 'alpha'}, {}, ['text=(1,)', "name='gamma'"]),
    ([], {}, {'name': 'delta'}, {}, ['text=()', "name='delta'"]),
    ([], {}, {'text': ('low', 'high', 'low')}, {}, ['text=(1, 10, 1)', 'name=None']),
    (['--text', 'high', '--text', 'low'], {}, {'text': ('medium', 'medium', 'high')}, {'text': ('high',)}, ['text=(10, 1)', 'name=None']),
    ([], {}, {'name': 'alpha'}, {}, ['text=()', "name='alpha'"]),
    (['--name', 'delta'], {}, {}, {}, ['text=()', "name='delta'"]),
    (['--text', 'high', '--text', 'high'], {}, {'text': ('high', 'low')}, {}, ['text=(10, 10)', 'name=None']),
    (['--name', 'delta'], {'APP_TEXT': 'low,medium,medium'}, {}, {}, ['text=(1, 5, 5)', "name='delta'"]),
    ([], {}, {}, {}, ['text=()', 'name=None']),
    (['--text', 'low', '--text', 'low'], {}, {}, {}, ['text=(1, 1)', 'name=None']),
    (['--text', 'medium', '--text', 'high'], {}, {}, {'text': ('low', 'medium', 'high'), 'name': 'delta'}, ['text=(5, 10)', "name='delta'"]),
    (['--text', 'high'], {}, {}, {'text': ('high', 'high')}, ['text=(10,)', 'name=None']),
    (['--text', 'low'], {'APP_TEXT': 'medium,medium'}, {}, {}, ['text=(1,)', 'name=None']),
    (['--text', 'high', '--text', 'medium'], {}, {}, {}, ['text=(10, 5)', 'name=None']),
    (['--text', 'low', '--text', 'low', '--text', 'low', '--name', 'gamma'], {}, {}, {}, ['text=(1, 1, 1)', "name='gamma'"]),
    (['--text', 'medium', '--text', 'low', '--name', 'delta'], {}, {}, {}, ['text=(5, 1)', "name='delta'"]),
    (['--text', 'low', '--text', 'medium', '--text', 'medium'], {}, {'name': 'beta'}, {'text': ('medium', 'low', 'high'), 'name': 'delta'}, ['text=(1, 5, 5)', "name='beta'"]),
    (['--name', 'gamma', '--text', 'medium', '--text', 'high', '--text', 'high'], {}, {}, {'name': 'gamma'}, ['text=(5, 10, 10)', "name='gamma'"]),
    ([], {'APP_TEXT': 'medium,low,medium'}, {}, {}, ['text=(5, 1, 5)', 'name=None']),
    ([], {'APP_TEXT': 'medium,low,low'}, {}, {'text': ('medium', 'medium', 'medium')}, ['text=(5, 1, 1)', 'name=None']),
    ([], {'APP_TEXT': 'high,medium'}, {}, {'name': 'beta'}, ['text=(10, 5)', "name='beta'"]),
    (['--text', 'high', '--name', 'alpha'], {}, {}, {}, ['text=(10,)', "name='alpha'"]),
    (['--text', 'low', '--text', 'low', '--text', 'medium'], {}, {}, {}, ['text=(1, 1, 5)', 'name=None']),
    (['--text', 'low'], {'APP_TEXT': 'low'}, {}, {'name': 'beta'}, ['text=(1,)', "name='beta'"]),
    ([], {}, {'name': 'delta', 'text': ('medium', 'medium', 'low')}, {}, ['text=(5, 5, 1)', "name='delta'"]),
    (['--text', 'high'], {}, {}, {'name': 'alpha'}, ['text=(10,)', "name='alpha'"]),
    (['--text', 'medium', '--name', 'gamma'], {}, {'name': 'gamma'}, {}, ['text=(5,)', "name='gamma'"]),
    (['--text', 'high', '--text', 'high', '--text', 'low'], {}, {'name': 'beta'}, {}, ['text=(10, 10, 1)', "name='beta'"]),
    ([], {}, {'text': ('low', 'low', 'low')}, {}, ['text=(1, 1, 1)', 'name=None']),
    (['--text', 'medium', '--text', 'high', '--text', 'low'], {}, {'name': 'alpha'}, {'name': 'alpha', 'text': ('medium', 'medium', 'high')}, ['text=(5, 10, 1)', "name='alpha'"]),
    (['--name', 'gamma', '--text', 'low', '--text', 'medium', '--text', 'high'], {}, {}, {'text': ('medium', 'high')}, ['text=(1, 5, 10)', "name='gamma'"]),
    (['--name', 'beta', '--text', 'medium', '--text', 'medium', '--text', 'low'], {}, {'name': 'gamma'}, {'text': ('high', 'high', 'medium')}, ['text=(5, 5, 1)', "name='beta'"]),
    (['--text', 'high'], {}, {'name': 'delta'}, {'name': 'gamma'}, ['text=(10,)', "name='delta'"]),
    (['--text', 'low', '--text', 'medium'], {}, {}, {}, ['text=(1, 5)', 'name=None']),
    (['--text', 'low'], {}, {'text': ('low', 'medium')}, {}, ['text=(1,)', 'name=None']),
    (['--name', 'alpha'], {'APP_TEXT': 'high,high,high'}, {}, {}, ['text=(10, 10, 10)', "name='alpha'"]),
    (['--name', 'alpha', '--text', 'high', '--text', 'low'], {}, {}, {}, ['text=(10, 1)', "name='alpha'"]),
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
