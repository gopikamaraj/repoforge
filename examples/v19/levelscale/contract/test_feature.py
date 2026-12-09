"""Feature tests for levelscale, generated from its IR by RepoForge (Phase 0).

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
    @click.option('--text', type=click.LevelScale(), envvar='APP_TEXT', **_default(defaults, 'text', None))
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
    expect_ok(result, ['text=1', 'name=None'])


@rule('text_src', 'single-source', 'c002')
@rule('text_value_map', 'map-env', 'c002')
def test_text_src_env_only_c002():
    result = invoke([], env={'APP_TEXT': 'medium'})
    expect_ok(result, ['text=5', 'name=None'])


@rule('text_src', 'single-source', 'c003')
@rule('text_value_map', 'map-config', 'c003')
def test_text_src_config_only_c003():
    result = invoke([], default_map={'text': 'high'})
    expect_ok(result, ['text=10', 'name=None'])


@rule('text_src', 'single-source', 'c004')
@rule('text_value_map', 'map-default', 'c004')
def test_text_src_default_only_c004():
    result = invoke([], defaults={'text': 'low'})
    expect_ok(result, ['text=1', 'name=None'])


@rule('text_src', 'source-pair', 'c005')
def test_text_src_cli_and_env_c005():
    result = invoke(['--text', 'low'], env={'APP_TEXT': 'medium'})
    expect_ok(result, ['text=1', 'name=None'])


@rule('text_src', 'source-pair', 'c006')
def test_text_src_cli_and_config_c006():
    result = invoke(['--text', 'low'], default_map={'text': 'high'})
    expect_ok(result, ['text=1', 'name=None'])


@rule('text_src', 'source-pair', 'c007')
def test_text_src_cli_and_default_c007():
    result = invoke(['--text', 'low'], defaults={'text': 'low'})
    expect_ok(result, ['text=1', 'name=None'])


@rule('text_src', 'source-pair', 'c008')
def test_text_src_env_and_config_c008():
    result = invoke([], env={'APP_TEXT': 'medium'}, default_map={'text': 'high'})
    expect_ok(result, ['text=5', 'name=None'])


@rule('text_src', 'source-pair', 'c009')
def test_text_src_env_and_default_c009():
    result = invoke([], env={'APP_TEXT': 'medium'}, defaults={'text': 'low'})
    expect_ok(result, ['text=5', 'name=None'])


@rule('text_src', 'source-pair', 'c010')
def test_text_src_config_and_default_c010():
    result = invoke([], default_map={'text': 'high'}, defaults={'text': 'low'})
    expect_ok(result, ['text=10', 'name=None'])


@rule('name_src', 'single-source', 'c011')
def test_name_src_cli_only_c011():
    result = invoke(['--name', 'alpha'])
    expect_ok(result, ['text=None', "name='alpha'"])


@rule('name_src', 'single-source', 'c012')
def test_name_src_config_only_c012():
    result = invoke([], default_map={'name': 'beta'})
    expect_ok(result, ['text=None', "name='beta'"])


@rule('name_src', 'single-source', 'c013')
def test_name_src_default_only_c013():
    result = invoke([], defaults={'name': 'gamma'})
    expect_ok(result, ['text=None', "name='gamma'"])


@rule('name_src', 'source-pair', 'c014')
def test_name_src_cli_and_config_c014():
    result = invoke(['--name', 'alpha'], default_map={'name': 'beta'})
    expect_ok(result, ['text=None', "name='alpha'"])


@rule('name_src', 'source-pair', 'c015')
def test_name_src_cli_and_default_c015():
    result = invoke(['--name', 'alpha'], defaults={'name': 'gamma'})
    expect_ok(result, ['text=None', "name='alpha'"])


@rule('name_src', 'source-pair', 'c016')
def test_name_src_config_and_default_c016():
    result = invoke([], default_map={'name': 'beta'}, defaults={'name': 'gamma'})
    expect_ok(result, ['text=None', "name='beta'"])


@rule('text_value_map', 'map-name', 'c017')
def test_text_value_map_name_medium_c017():
    result = invoke(['--text', 'medium'])
    expect_ok(result, ['text=5', 'name=None'])


@rule('text_value_map', 'map-name', 'c018')
def test_text_value_map_name_high_c018():
    result = invoke(['--text', 'high'])
    expect_ok(result, ['text=10', 'name=None'])


@rule('text_value_map', 'map-case', 'c019')
def test_text_value_map_upper_case_name_c019():
    result = invoke(['--text', 'LOW'])
    expect_ok(result, ['text=1', 'name=None'])


@rule('text_value_map', 'map-case', 'c020')
def test_text_value_map_mixed_case_name_c020():
    result = invoke(['--text', 'High'])
    expect_ok(result, ['text=10', 'name=None'])


@rule('text_value_map', 'map-space', 'c021')
def test_text_value_map_padded_name_c021():
    result = invoke(['--text', '  low '])
    expect_error(result, "Error: Invalid value for '--text': '  low ' is not a known name.")


@rule('text_value_map', 'map-miss', 'c022')
def test_text_value_map_unknown_name_c022():
    result = invoke(['--text', 'zz-unknown'])
    expect_error(result, "Error: Invalid value for '--text': 'zz-unknown' is not a known name.")


@rule('text_value_map', 'map-miss', 'c023')
def test_text_value_map_name_prefix_c023():
    result = invoke(['--text', 'lo'])
    expect_error(result, "Error: Invalid value for '--text': 'lo' is not a known name.")


@rule('text_value_map', 'map-miss', 'c024')
def test_text_value_map_name_with_suffix_c024():
    result = invoke(['--text', 'lowx'])
    expect_error(result, "Error: Invalid value for '--text': 'lowx' is not a known name.")


@rule('text_value_map', 'map-miss', 'c025')
def test_text_value_map_empty_c025():
    result = invoke(['--text', ''])
    expect_error(result, "Error: Invalid value for '--text': '' is not a known name.")


@rule('text_value_map', 'map-miss', 'c026')
def test_text_value_map_number_text_c026():
    result = invoke(['--text', '1'])
    expect_error(result, "Error: Invalid value for '--text': '1' is not a known name.")


@rule('text_value_map', 'map-config', 'c027')
def test_text_value_map_number_from_config_c027():
    result = invoke([], default_map={'text': 5})
    expect_ok(result, ['text=5', 'name=None'])


@rule('text_value_map', 'map-config', 'c028')
def test_text_value_map_unmapped_number_from_config_c028():
    result = invoke([], default_map={'text': 11})
    expect_error(result, "Error: Invalid value for '--text': 11 is not a known name.")


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {'APP_TEXT': 'low'}, {}, {'text': 'medium'}, ['text=1', 'name=None']),
    ([], {}, {'text': 'high'}, {'name': 'delta'}, ['text=10', "name='delta'"]),
    (['--name', 'gamma'], {}, {}, {'name': 'gamma', 'text': 'medium'}, ['text=5', "name='gamma'"]),
    (['--text', 'low', '--name', 'delta'], {}, {'text': 'high', 'name': 'delta'}, {}, ['text=1', "name='delta'"]),
    ([], {}, {'name': 'alpha'}, {'text': 'high'}, ['text=10', "name='alpha'"]),
    ([], {}, {'name': 'delta'}, {}, ['text=None', "name='delta'"]),
    (['--name', 'gamma'], {}, {'text': 'high', 'name': 'delta'}, {'text': 'high'}, ['text=10', "name='gamma'"]),
    (['--text', 'medium'], {}, {}, {'text': 'high'}, ['text=5', 'name=None']),
    (['--text', 'high'], {}, {}, {}, ['text=10', 'name=None']),
    ([], {}, {'name': 'gamma'}, {}, ['text=None', "name='gamma'"]),
    (['--name', 'delta'], {}, {}, {}, ['text=None', "name='delta'"]),
    ([], {}, {'text': 'high', 'name': 'delta'}, {}, ['text=10', "name='delta'"]),
    (['--text', 'high'], {}, {}, {'name': 'gamma', 'text': 'medium'}, ['text=10', "name='gamma'"]),
    (['--name', 'beta'], {}, {}, {'name': 'beta'}, ['text=None', "name='beta'"]),
    (['--name', 'gamma', '--text', 'high'], {'APP_TEXT': 'high'}, {}, {}, ['text=10', "name='gamma'"]),
    ([], {}, {'name': 'delta'}, {'text': 'medium', 'name': 'alpha'}, ['text=5', "name='delta'"]),
    (['--text', 'low'], {}, {'text': 'medium'}, {}, ['text=1', 'name=None']),
    ([], {}, {}, {}, ['text=None', 'name=None']),
    (['--name', 'gamma'], {'APP_TEXT': 'high'}, {}, {'text': 'low'}, ['text=10', "name='gamma'"]),
    (['--name', 'beta', '--text', 'high'], {'APP_TEXT': 'low'}, {}, {}, ['text=10', "name='beta'"]),
    (['--text', 'medium'], {}, {}, {}, ['text=5', 'name=None']),
    ([], {}, {}, {'text': 'high'}, ['text=10', 'name=None']),
    (['--name', 'gamma'], {}, {}, {'name': 'gamma'}, ['text=None', "name='gamma'"]),
    (['--name', 'alpha'], {'APP_TEXT': 'high'}, {}, {}, ['text=10', "name='alpha'"]),
    (['--name', 'delta'], {'APP_TEXT': 'medium'}, {}, {}, ['text=5', "name='delta'"]),
    (['--text', 'low'], {}, {'name': 'beta'}, {'name': 'gamma'}, ['text=1', "name='beta'"]),
    (['--name', 'delta'], {'APP_TEXT': 'high'}, {}, {}, ['text=10', "name='delta'"]),
    (['--text', 'high'], {}, {}, {'name': 'beta'}, ['text=10', "name='beta'"]),
    (['--name', 'beta'], {}, {}, {'text': 'high'}, ['text=10', "name='beta'"]),
    (['--name', 'delta'], {}, {'text': 'low', 'name': 'gamma'}, {}, ['text=1', "name='delta'"]),
    ([], {}, {}, {'name': 'delta', 'text': 'high'}, ['text=10', "name='delta'"]),
    (['--name', 'gamma', '--text', 'low'], {}, {'text': 'low'}, {}, ['text=1', "name='gamma'"]),
    ([], {'APP_TEXT': 'low'}, {'name': 'delta'}, {'text': 'high'}, ['text=1', "name='delta'"]),
    (['--text', 'high'], {}, {'text': 'high'}, {'text': 'medium', 'name': 'alpha'}, ['text=10', "name='alpha'"]),
    (['--text', 'high'], {}, {}, {'text': 'high'}, ['text=10', 'name=None']),
    (['--text', 'high', '--name', 'beta'], {}, {}, {'text': 'high', 'name': 'delta'}, ['text=10', "name='beta'"]),
    (['--name', 'beta', '--text', 'high'], {'APP_TEXT': 'high'}, {'text': 'medium'}, {'text': 'medium'}, ['text=10', "name='beta'"]),
    ([], {}, {}, {'name': 'delta'}, ['text=None', "name='delta'"]),
    (['--text', 'high', '--name', 'alpha'], {}, {}, {'text': 'high', 'name': 'beta'}, ['text=10', "name='alpha'"]),
    (['--text', 'high'], {}, {}, {'text': 'low'}, ['text=10', 'name=None']),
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
