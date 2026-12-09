"""Feature tests for trimmedlowercasedlevelscale, generated from its IR by RepoForge (Phase 0).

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
    @click.argument('text', type=click.TrimmedLowercasedLevelScale(), **_default(defaults, 'text', None))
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
    result = invoke(['low'])
    expect_ok(result, ['text=1', 'name=None'])


@rule('text_src', 'source-pair', 'c002')
def test_text_src_cli_and_config_c002():
    result = invoke(['low'], default_map={'text': 'medium'})
    expect_ok(result, ['text=1', 'name=None'])


@rule('text_src', 'source-pair', 'c003')
def test_text_src_cli_and_default_c003():
    result = invoke(['low'], defaults={'text': 'high'})
    expect_ok(result, ['text=1', 'name=None'])


@rule('text_strip', 'padded', 'c004')
def test_text_strip_padded_c004():
    result = invoke(['  padded  '])
    expect_error(result, "Error: Invalid value for 'TRIMMEDLOWERCASEDLEVELSCALE': 'padded' is not a known name.")


@rule('text_lower', 'mixed-case', 'c005')
def test_text_lower_mixed_case_c005():
    result = invoke(['MiXeD'])
    expect_error(result, "Error: Invalid value for 'TRIMMEDLOWERCASEDLEVELSCALE': 'mixed' is not a known name.")


@rule('text_value_map', 'map-name', 'c006')
def test_text_value_map_name_medium_c006():
    result = invoke(['medium'])
    expect_ok(result, ['text=5', 'name=None'])


@rule('text_value_map', 'map-name', 'c007')
def test_text_value_map_name_high_c007():
    result = invoke(['high'])
    expect_ok(result, ['text=10', 'name=None'])


@rule('text_value_map', 'map-case', 'c008')
def test_text_value_map_upper_case_name_c008():
    result = invoke(['LOW'])
    expect_ok(result, ['text=1', 'name=None'])


@rule('text_value_map', 'map-case', 'c009')
def test_text_value_map_mixed_case_name_c009():
    result = invoke(['High'])
    expect_ok(result, ['text=10', 'name=None'])


@rule('text_value_map', 'map-space', 'c010')
def test_text_value_map_padded_name_c010():
    result = invoke(['  low '])
    expect_ok(result, ['text=1', 'name=None'])


@rule('text_value_map', 'map-miss', 'c011')
def test_text_value_map_unknown_name_c011():
    result = invoke(['zz-unknown'])
    expect_error(result, "Error: Invalid value for 'TRIMMEDLOWERCASEDLEVELSCALE': 'zz-unknown' is not a known name.")


@rule('text_value_map', 'map-miss', 'c012')
def test_text_value_map_name_prefix_c012():
    result = invoke(['lo'])
    expect_error(result, "Error: Invalid value for 'TRIMMEDLOWERCASEDLEVELSCALE': 'lo' is not a known name.")


@rule('text_value_map', 'map-miss', 'c013')
def test_text_value_map_name_with_suffix_c013():
    result = invoke(['lowx'])
    expect_error(result, "Error: Invalid value for 'TRIMMEDLOWERCASEDLEVELSCALE': 'lowx' is not a known name.")


@rule('text_value_map', 'map-miss', 'c014')
def test_text_value_map_empty_c014():
    result = invoke([''])
    expect_error(result, "Error: Invalid value for 'TRIMMEDLOWERCASEDLEVELSCALE': '' is not a known name.")


@rule('text_value_map', 'map-miss', 'c015')
def test_text_value_map_number_text_c015():
    result = invoke(['1'])
    expect_error(result, "Error: Invalid value for 'TRIMMEDLOWERCASEDLEVELSCALE': '1' is not a known name.")


@rule('text_strip', 'boundary', 'x001')
def test_text_strip_extra_1_x001():
    result = invoke(['\tbeta '])
    expect_error(result, "Error: Invalid value for 'TRIMMEDLOWERCASEDLEVELSCALE': 'beta' is not a known name.")


@rule('text_strip', 'boundary', 'x002')
def test_text_strip_extra_2_x002():
    result = invoke([' gamma'])
    expect_error(result, "Error: Invalid value for 'TRIMMEDLOWERCASEDLEVELSCALE': 'gamma' is not a known name.")


@rule('text_lower', 'boundary', 'x003')
def test_text_lower_extra_3_x003():
    result = invoke(['ALPHA'])
    expect_error(result, "Error: Invalid value for 'TRIMMEDLOWERCASEDLEVELSCALE': 'alpha' is not a known name.")


@rule('text_lower', 'boundary', 'x004')
def test_text_lower_extra_4_x004():
    result = invoke(['NAME=v'])
    expect_error(result, "Error: Invalid value for 'TRIMMEDLOWERCASEDLEVELSCALE': 'name=v' is not a known name.")


@rule('text_lower', 'boundary', 'x005')
def test_text_lower_extra_5_x005():
    result = invoke(['1H'])
    expect_error(result, "Error: Invalid value for 'TRIMMEDLOWERCASEDLEVELSCALE': '1h' is not a known name.")


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    (['low', '--name', 'alpha'], {}, {'text': 'high', 'name': 'alpha'}, {}, ['text=1', "name='alpha'"]),
    (['medium'], {}, {}, {'text': 'high'}, ['text=5', 'name=None']),
    (['high'], {}, {}, {}, ['text=10', 'name=None']),
    (['high'], {}, {}, {'name': 'alpha', 'text': 'medium'}, ['text=10', "name='alpha'"]),
    (['--name', 'alpha', 'high'], {}, {}, {}, ['text=10', "name='alpha'"]),
    (['low'], {}, {'text': 'medium'}, {}, ['text=1', 'name=None']),
    (['--name', 'alpha', 'high'], {}, {'text': 'high'}, {}, ['text=10', "name='alpha'"]),
    (['medium'], {}, {}, {}, ['text=5', 'name=None']),
    (['high', '--name', 'alpha'], {}, {}, {}, ['text=10', "name='alpha'"]),
    (['--name', 'alpha', 'medium'], {}, {'name': 'alpha'}, {}, ['text=5', "name='alpha'"]),
    (['low'], {}, {}, {'name': 'alpha'}, ['text=1', "name='alpha'"]),
    (['low'], {}, {}, {}, ['text=1', 'name=None']),
    (['high'], {}, {}, {'text': 'high'}, ['text=10', 'name=None']),
    (['--name', 'alpha', 'high'], {}, {}, {'text': 'low'}, ['text=10', "name='alpha'"]),
    (['high', '--name', 'alpha'], {}, {}, {'name': 'alpha'}, ['text=10', "name='alpha'"]),
    (['low', '--name', 'alpha'], {}, {}, {'name': 'alpha'}, ['text=1', "name='alpha'"]),
    (['--name', 'alpha', 'medium'], {}, {'name': 'alpha'}, {'name': 'alpha'}, ['text=5', "name='alpha'"]),
    (['high'], {}, {}, {'text': 'low'}, ['text=10', 'name=None']),
    (['low'], {}, {'text': 'low'}, {}, ['text=1', 'name=None']),
    (['high'], {}, {'text': 'medium'}, {}, ['text=10', 'name=None']),
    (['--name', 'alpha', 'medium'], {}, {'name': 'alpha'}, {'text': 'medium'}, ['text=5', "name='alpha'"]),
    (['medium'], {}, {}, {'name': 'alpha'}, ['text=5', "name='alpha'"]),
    (['high'], {}, {'name': 'alpha'}, {}, ['text=10', "name='alpha'"]),
    (['high'], {}, {'text': 'low'}, {'text': 'low'}, ['text=10', 'name=None']),
    (['--name', 'alpha', 'medium'], {}, {}, {'name': 'alpha'}, ['text=5', "name='alpha'"]),
    (['medium'], {}, {'name': 'alpha'}, {}, ['text=5', "name='alpha'"]),
    (['medium'], {}, {'text': 'high', 'name': 'alpha'}, {}, ['text=5', "name='alpha'"]),
    (['--name', 'alpha', 'high'], {}, {}, {'name': 'alpha'}, ['text=10', "name='alpha'"]),
    (['--name', 'alpha', 'high'], {}, {'name': 'alpha'}, {}, ['text=10', "name='alpha'"]),
    (['medium', '--name', 'alpha'], {}, {'name': 'alpha'}, {}, ['text=5', "name='alpha'"]),
    (['medium', '--name', 'alpha'], {}, {'text': 'high'}, {}, ['text=5', "name='alpha'"]),
    (['medium'], {}, {'name': 'alpha'}, {'name': 'alpha'}, ['text=5', "name='alpha'"]),
    (['--name', 'alpha', 'low'], {}, {'name': 'alpha'}, {}, ['text=1', "name='alpha'"]),
    (['low', '--name', 'alpha'], {}, {'text': 'low'}, {}, ['text=1', "name='alpha'"]),
    (['low'], {}, {'text': 'high'}, {'text': 'low'}, ['text=1', 'name=None']),
    (['low'], {}, {'text': 'high'}, {'name': 'alpha'}, ['text=1', "name='alpha'"]),
    (['--name', 'alpha', 'medium'], {}, {}, {'text': 'low'}, ['text=5', "name='alpha'"]),
    (['high'], {}, {'text': 'high', 'name': 'alpha'}, {'text': 'medium', 'name': 'alpha'}, ['text=10', "name='alpha'"]),
    (['medium', '--name', 'alpha'], {}, {}, {}, ['text=5', "name='alpha'"]),
    (['medium'], {}, {}, {'text': 'low'}, ['text=5', 'name=None']),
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
