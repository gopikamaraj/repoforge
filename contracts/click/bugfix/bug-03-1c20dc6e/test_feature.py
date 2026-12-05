"""Feature tests for h-1c20dc6e, generated from its IR by RepoForge (Phase 0).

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
    @click.option('--fast', 'mode', is_flag=True, flag_value='fast', **_default(defaults, 'a_first', None))
    @click.option('--slow', 'mode', is_flag=True, flag_value='slow', **_default(defaults, 'a_second', 'slow'))
    @click.option('--high', 'level', is_flag=True, flag_value='high', **_default(defaults, 'b_first', 'high'))
    @click.option('--low', 'level', is_flag=True, flag_value='low', **_default(defaults, 'b_second', None))
    def cli(mode, level):
        click.echo(f"mode={mode!r}")
        click.echo(f"level={level!r}")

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
    assert not any(out.startswith(('mode=', 'level=')) for out in result.output.splitlines())


@rule('a_first_src', 'single-source', 'c001')
@rule('mode_slot', 'alone', 'c001')
def test_a_first_src_cli_only_c001():
    result = invoke(['--fast'])
    expect_ok(result, ["mode='fast'", "level='high'"])


@rule('a_first_src', 'single-source', 'c002')
@rule('a_second_src', 'single-source', 'c002')
def test_a_first_src_config_only_c002():
    result = invoke([], default_map={'mode': False})
    expect_ok(result, ["mode='False'", "level='high'"])


@rule('a_first_src', 'single-source', 'c003')
@rule('a_second_src', 'single-source', 'c003')
@rule('b_first_src', 'single-source', 'c003')
@rule('b_second_src', 'single-source', 'c003')
@rule('mode_slot', 'none', 'c003')
@rule('level_slot', 'none', 'c003')
def test_a_first_src_default_only_c003():
    result = invoke([])
    expect_ok(result, ["mode='slow'", "level='high'"])


@rule('a_first_src', 'source-pair', 'c004')
def test_a_first_src_cli_and_config_c004():
    result = invoke(['--fast'], default_map={'mode': False})
    expect_ok(result, ["mode='fast'", "level='high'"])


@rule('a_second_src', 'single-source', 'c005')
@rule('mode_slot', 'alone', 'c005')
def test_a_second_src_cli_only_c005():
    result = invoke(['--slow'])
    expect_ok(result, ["mode='slow'", "level='high'"])


@rule('a_second_src', 'source-pair', 'c006')
def test_a_second_src_cli_and_config_c006():
    result = invoke(['--slow'], default_map={'mode': False})
    expect_ok(result, ["mode='slow'", "level='high'"])


@rule('b_first_src', 'single-source', 'c007')
@rule('level_slot', 'alone', 'c007')
def test_b_first_src_cli_only_c007():
    result = invoke(['--high'])
    expect_ok(result, ["mode='slow'", "level='high'"])


@rule('b_first_src', 'single-source', 'c008')
@rule('b_second_src', 'single-source', 'c008')
def test_b_first_src_config_only_c008():
    result = invoke([], default_map={'level': False})
    expect_ok(result, ["mode='slow'", "level='False'"])


@rule('b_first_src', 'source-pair', 'c009')
def test_b_first_src_cli_and_config_c009():
    result = invoke(['--high'], default_map={'level': False})
    expect_ok(result, ["mode='slow'", "level='high'"])


@rule('b_second_src', 'single-source', 'c010')
@rule('level_slot', 'alone', 'c010')
def test_b_second_src_cli_only_c010():
    result = invoke(['--low'])
    expect_ok(result, ["mode='slow'", "level='low'"])


@rule('b_second_src', 'source-pair', 'c011')
def test_b_second_src_cli_and_config_c011():
    result = invoke(['--low'], default_map={'level': False})
    expect_ok(result, ["mode='slow'", "level='low'"])


@rule('mode_slot', 'pair', 'c012')
def test_mode_slot_a_first_then_a_second_c012():
    result = invoke(['--fast', '--slow'])
    expect_ok(result, ["mode='slow'", "level='high'"])


@rule('mode_slot', 'pair', 'c013')
def test_mode_slot_a_second_then_a_first_c013():
    result = invoke(['--slow', '--fast'])
    expect_ok(result, ["mode='fast'", "level='high'"])


@rule('mode_slot', 'config', 'c014')
def test_mode_slot_dest_from_config_c014():
    result = invoke([], default_map={'mode': True})
    expect_ok(result, ["mode='True'", "level='high'"])


@rule('mode_slot', 'config', 'c015')
def test_mode_slot_config_and_a_first_c015():
    result = invoke(['--fast'], default_map={'mode': True})
    expect_ok(result, ["mode='fast'", "level='high'"])


@rule('mode_slot', 'config', 'c016')
def test_mode_slot_config_and_a_second_c016():
    result = invoke(['--slow'], default_map={'mode': True})
    expect_ok(result, ["mode='slow'", "level='high'"])


@rule('level_slot', 'pair', 'c017')
def test_level_slot_b_first_then_b_second_c017():
    result = invoke(['--high', '--low'])
    expect_ok(result, ["mode='slow'", "level='low'"])


@rule('level_slot', 'pair', 'c018')
def test_level_slot_b_second_then_b_first_c018():
    result = invoke(['--low', '--high'])
    expect_ok(result, ["mode='slow'", "level='high'"])


@rule('level_slot', 'config', 'c019')
def test_level_slot_dest_from_config_c019():
    result = invoke([], default_map={'level': True})
    expect_ok(result, ["mode='slow'", "level='True'"])


@rule('level_slot', 'config', 'c020')
def test_level_slot_config_and_b_first_c020():
    result = invoke(['--high'], default_map={'level': True})
    expect_ok(result, ["mode='slow'", "level='high'"])


@rule('level_slot', 'config', 'c021')
def test_level_slot_config_and_b_second_c021():
    result = invoke(['--low'], default_map={'level': True})
    expect_ok(result, ["mode='slow'", "level='low'"])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    (['--slow'], {}, {'mode': False, 'level': False}, {}, ["mode='slow'", "level='False'"]),
    (['--slow', '--low'], {}, {'level': False}, {'a_second': False, 'b_first': False, 'a_first': False, 'b_second': True}, ["mode='slow'", "level='low'"]),
    (['--high', '--low'], {}, {'level': False}, {'b_second': False}, ["mode='slow'", "level='low'"]),
    (['--low', '--fast'], {}, {'level': False, 'mode': True}, {'a_first': True}, ["mode='fast'", "level='low'"]),
    (['--fast', '--low'], {}, {'level': True}, {'a_first': True, 'a_second': False}, ["mode='fast'", "level='low'"]),
    (['--low'], {}, {}, {}, ["mode='slow'", "level='low'"]),
    (['--fast', '--high'], {}, {}, {'a_first': True}, ["mode='fast'", "level='high'"]),
    (['--low', '--slow', '--fast'], {}, {'mode': False}, {'b_second': True}, ["mode='fast'", "level='low'"]),
    (['--high', '--slow', '--fast'], {}, {'level': True}, {'a_first': False}, ["mode='fast'", "level='high'"]),
    (['--slow', '--fast'], {}, {'mode': False, 'level': False}, {}, ["mode='fast'", "level='False'"]),
    (['--high', '--low', '--slow'], {}, {'level': False}, {'b_first': True, 'b_second': False, 'a_second': True}, ["mode='slow'", "level='low'"]),
    (['--fast', '--slow'], {}, {'mode': False}, {'b_first': False}, ["mode='slow'", "level='False'"]),
    (['--fast', '--high'], {}, {}, {'b_second': False}, ["mode='fast'", "level='high'"]),
    (['--fast', '--high'], {}, {'level': False}, {'b_first': True}, ["mode='fast'", "level='high'"]),
    (['--fast'], {}, {'level': False}, {'b_first': True}, ["mode='fast'", "level='False'"]),
    (['--fast'], {}, {'mode': False}, {'a_first': True, 'a_second': True, 'b_second': False}, ["mode='fast'", "level='False'"]),
    (['--slow', '--high'], {}, {}, {'b_second': False, 'a_first': True}, ["mode='slow'", "level='high'"]),
    (['--high', '--slow'], {}, {'level': False}, {'a_first': True, 'b_first': False, 'a_second': False}, ["mode='slow'", "level='high'"]),
    (['--fast', '--slow'], {}, {'level': True}, {'b_second': True}, ["mode='slow'", "level='True'"]),
    (['--low', '--high'], {}, {}, {'b_second': False}, ["mode='slow'", "level='high'"]),
    (['--fast', '--low'], {}, {}, {'a_first': True, 'b_second': True}, ["mode='fast'", "level='low'"]),
    (['--slow', '--fast'], {}, {'level': False, 'mode': True}, {'a_first': False}, ["mode='fast'", "level='False'"]),
    (['--slow', '--fast', '--low'], {}, {'mode': True, 'level': True}, {'b_first': False, 'a_second': False}, ["mode='fast'", "level='low'"]),
    (['--low'], {}, {'level': False, 'mode': True}, {'b_first': True, 'a_first': True}, ["mode='True'", "level='low'"]),
    (['--low', '--fast'], {}, {}, {}, ["mode='fast'", "level='low'"]),
    (['--low', '--fast'], {}, {'mode': True}, {'b_first': True}, ["mode='fast'", "level='low'"]),
    (['--slow'], {}, {}, {}, ["mode='slow'", "level='high'"]),
    (['--low', '--fast'], {}, {'mode': False, 'level': True}, {}, ["mode='fast'", "level='low'"]),
    (['--slow', '--fast', '--high'], {}, {'mode': False}, {'b_first': True, 'b_second': False}, ["mode='fast'", "level='high'"]),
    (['--low', '--slow', '--fast'], {}, {'level': True}, {}, ["mode='fast'", "level='low'"]),
    (['--low', '--high'], {}, {'level': True, 'mode': True}, {}, ["mode='True'", "level='high'"]),
    (['--slow', '--low'], {}, {'level': True}, {'b_first': True, 'a_second': True}, ["mode='slow'", "level='low'"]),
    (['--slow', '--fast'], {}, {'mode': True}, {'a_second': False, 'a_first': False}, ["mode='fast'", "level='high'"]),
    (['--low'], {}, {'mode': False}, {'a_second': True}, ["mode='False'", "level='low'"]),
    (['--slow', '--high'], {}, {}, {'a_second': False}, ["mode='slow'", "level='high'"]),
    (['--fast', '--low', '--slow'], {}, {'mode': False}, {'b_second': True, 'b_first': False}, ["mode='slow'", "level='low'"]),
    (['--high', '--slow', '--fast'], {}, {'level': True}, {'b_first': True, 'a_first': False}, ["mode='fast'", "level='high'"]),
    (['--fast'], {}, {'level': True}, {'a_first': True}, ["mode='fast'", "level='True'"]),
    (['--high'], {}, {'level': False}, {'b_second': True, 'b_first': True}, ["mode='slow'", "level='high'"]),
    (['--slow', '--fast', '--high'], {}, {}, {'a_second': False}, ["mode='fast'", "level='high'"]),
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
