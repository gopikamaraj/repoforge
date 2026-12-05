"""Feature tests for trimmedlowercasedalnumtext, generated from its IR by RepoForge (Phase 0).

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
    @click.argument('text', type=click.TrimmedLowercasedAlnumText(), **_default(defaults, 'text', None))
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
def test_text_src_cli_only_c001():
    result = invoke(['alpha'])
    expect_ok(result, ["text='alpha'", 'name=None'])


@rule('text_src', 'source-pair', 'c002')
def test_text_src_cli_and_config_c002():
    result = invoke(['alpha'], default_map={'text': 'beta'})
    expect_ok(result, ["text='alpha'", 'name=None'])


@rule('text_src', 'source-pair', 'c003')
def test_text_src_cli_and_default_c003():
    result = invoke(['alpha'], defaults={'text': 'gamma'})
    expect_ok(result, ["text='alpha'", 'name=None'])


@rule('text_strip', 'padded', 'c004')
def test_text_strip_padded_c004():
    result = invoke(['  padded  '])
    expect_ok(result, ["text='padded'", 'name=None'])


@rule('text_lower', 'mixed-case', 'c005')
def test_text_lower_mixed_case_c005():
    result = invoke(['MiXeD'])
    expect_ok(result, ["text='mixed'", 'name=None'])


@rule('text_pattern', 'mismatch', 'c006')
def test_text_pattern_mismatch_c006():
    result = invoke(['!!'])
    expect_error(result, "Error: Invalid value for 'TRIMMEDLOWERCASEDALNUMTEXT': '!!' does not match the required pattern.")


@rule('text_pattern', 'boundary', 'x001')
def test_text_pattern_extra_1_x001():
    result = invoke(['a-b'])
    expect_error(result, "Error: Invalid value for 'TRIMMEDLOWERCASEDALNUMTEXT': 'a-b' does not match the required pattern.")


@rule('text_pattern', 'boundary', 'x002')
def test_text_pattern_extra_2_x002():
    result = invoke(['a b'])
    expect_error(result, "Error: Invalid value for 'TRIMMEDLOWERCASEDALNUMTEXT': 'a b' does not match the required pattern.")


@rule('text_pattern', 'boundary', 'x003')
def test_text_pattern_extra_3_x003():
    result = invoke([''])
    expect_error(result, "Error: Invalid value for 'TRIMMEDLOWERCASEDALNUMTEXT': '' does not match the required pattern.")


@rule('text_strip', 'boundary', 'x004')
def test_text_strip_extra_4_x004():
    result = invoke(['\tbeta '])
    expect_ok(result, ["text='beta'", 'name=None'])


@rule('text_strip', 'boundary', 'x005')
def test_text_strip_extra_5_x005():
    result = invoke([' gamma'])
    expect_ok(result, ["text='gamma'", 'name=None'])


@rule('text_strip', 'boundary', 'x006')
def test_text_strip_extra_6_x006():
    result = invoke(['delta '])
    expect_ok(result, ["text='delta'", 'name=None'])


@rule('text_lower', 'boundary', 'x007')
def test_text_lower_extra_7_x007():
    result = invoke(['ALPHA'])
    expect_ok(result, ["text='alpha'", 'name=None'])


@rule('text_lower', 'boundary', 'x008')
def test_text_lower_extra_8_x008():
    result = invoke(['1H'])
    expect_ok(result, ["text='1h'", 'name=None'])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    (['beta', '--name', 'alpha'], {}, {'text': 'beta'}, {}, ["text='beta'", "name='alpha'"]),
    (['delta'], {}, {'name': 'alpha'}, {'text': 'alpha'}, ["text='delta'", "name='alpha'"]),
    (['--name', 'alpha', 'alpha'], {}, {}, {}, ["text='alpha'", "name='alpha'"]),
    (['beta'], {}, {'text': 'gamma'}, {}, ["text='beta'", 'name=None']),
    (['gamma'], {}, {}, {}, ["text='gamma'", 'name=None']),
    (['delta'], {}, {}, {'name': 'alpha'}, ["text='delta'", "name='alpha'"]),
    (['delta'], {}, {}, {}, ["text='delta'", 'name=None']),
    (['beta'], {}, {'name': 'alpha'}, {}, ["text='beta'", "name='alpha'"]),
    (['alpha'], {}, {'name': 'alpha'}, {}, ["text='alpha'", "name='alpha'"]),
    (['beta'], {}, {}, {'name': 'alpha'}, ["text='beta'", "name='alpha'"]),
    (['gamma'], {}, {'text': 'alpha'}, {'text': 'delta'}, ["text='gamma'", 'name=None']),
    (['--name', 'alpha', 'gamma'], {}, {'name': 'alpha'}, {'name': 'alpha'}, ["text='gamma'", "name='alpha'"]),
    (['alpha', '--name', 'alpha'], {}, {}, {}, ["text='alpha'", "name='alpha'"]),
    (['beta'], {}, {'name': 'alpha'}, {'name': 'alpha'}, ["text='beta'", "name='alpha'"]),
    (['delta'], {}, {'name': 'alpha', 'text': 'gamma'}, {'text': 'alpha'}, ["text='delta'", "name='alpha'"]),
    (['beta', '--name', 'alpha'], {}, {'name': 'alpha'}, {'name': 'alpha'}, ["text='beta'", "name='alpha'"]),
    (['alpha'], {}, {'name': 'alpha'}, {'name': 'alpha'}, ["text='alpha'", "name='alpha'"]),
    (['alpha'], {}, {'text': 'alpha'}, {}, ["text='alpha'", 'name=None']),
    (['--name', 'alpha', 'gamma'], {}, {'text': 'alpha'}, {}, ["text='gamma'", "name='alpha'"]),
    (['beta'], {}, {'text': 'alpha'}, {}, ["text='beta'", 'name=None']),
    (['beta'], {}, {}, {}, ["text='beta'", 'name=None']),
    (['delta', '--name', 'alpha'], {}, {}, {'text': 'alpha', 'name': 'alpha'}, ["text='delta'", "name='alpha'"]),
    (['delta', '--name', 'alpha'], {}, {}, {'text': 'beta'}, ["text='delta'", "name='alpha'"]),
    (['alpha'], {}, {}, {'name': 'alpha'}, ["text='alpha'", "name='alpha'"]),
    (['alpha', '--name', 'alpha'], {}, {'name': 'alpha'}, {'text': 'alpha'}, ["text='alpha'", "name='alpha'"]),
    (['beta'], {}, {'name': 'alpha'}, {'text': 'gamma', 'name': 'alpha'}, ["text='beta'", "name='alpha'"]),
    (['delta', '--name', 'alpha'], {}, {}, {}, ["text='delta'", "name='alpha'"]),
    (['gamma'], {}, {'text': 'gamma'}, {'name': 'alpha'}, ["text='gamma'", "name='alpha'"]),
    (['gamma'], {}, {'name': 'alpha'}, {}, ["text='gamma'", "name='alpha'"]),
    (['--name', 'alpha', 'alpha'], {}, {'name': 'alpha'}, {'text': 'alpha'}, ["text='alpha'", "name='alpha'"]),
    (['alpha'], {}, {}, {}, ["text='alpha'", 'name=None']),
    (['gamma'], {}, {}, {'name': 'alpha'}, ["text='gamma'", "name='alpha'"]),
    (['--name', 'alpha', 'alpha'], {}, {'name': 'alpha'}, {'text': 'gamma'}, ["text='alpha'", "name='alpha'"]),
    (['--name', 'alpha', 'delta'], {}, {}, {'name': 'alpha'}, ["text='delta'", "name='alpha'"]),
    (['gamma'], {}, {'name': 'alpha'}, {'name': 'alpha'}, ["text='gamma'", "name='alpha'"]),
    (['--name', 'alpha', 'delta'], {}, {'name': 'alpha', 'text': 'alpha'}, {}, ["text='delta'", "name='alpha'"]),
    (['--name', 'alpha', 'alpha'], {}, {'name': 'alpha'}, {}, ["text='alpha'", "name='alpha'"]),
    (['alpha', '--name', 'alpha'], {}, {'text': 'alpha'}, {}, ["text='alpha'", "name='alpha'"]),
    (['--name', 'alpha', 'delta'], {}, {'name': 'alpha'}, {}, ["text='delta'", "name='alpha'"]),
    (['alpha', '--name', 'alpha'], {}, {}, {'name': 'alpha'}, ["text='alpha'", "name='alpha'"]),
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
