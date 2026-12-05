"""Feature tests for era-flags, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ('PLAIN', 'LIT', 'SW', 'UP', 'LO')


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.option('--plain', is_flag=True, envvar='PLAIN', **_default(defaults, 'plain', None))
    @click.option('--lit', is_flag=True, envvar='LIT', **_default(defaults, 'lit', True))
    @click.option('--sw/--no-sw', envvar='SW', **_default(defaults, 'sw', True))
    @click.option('--up', is_flag=True, flag_value='upper', envvar='UP', **_default(defaults, 'up', None))
    @click.option('--lo', is_flag=True, flag_value='lower', envvar='LO', **_default(defaults, 'lo', True))
    def cli(plain, lit, sw, up, lo):
        click.echo(f"plain={plain!r}")
        click.echo(f"lit={lit!r}")
        click.echo(f"sw={sw!r}")
        click.echo(f"up={up!r}")
        click.echo(f"lo={lo!r}")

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
    assert not any(out.startswith(('plain=', 'lit=', 'sw=', 'up=', 'lo=')) for out in result.output.splitlines())


@rule('plain_act', 'activation', 'c001')
@rule('lit_act', 'activation', 'c001')
@rule('sw_act', 'activation', 'c001')
@rule('up_act', 'activation', 'c001')
@rule('lo_act', 'activation', 'c001')
def test_plain_act_nothing_given_c001():
    result = invoke([])
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', 'up=None', "lo='lower'"])


@rule('plain_act', 'activation', 'c002')
def test_plain_act_given_c002():
    result = invoke(['--plain'])
    expect_ok(result, ['plain=True', 'lit=True', 'sw=True', 'up=None', "lo='lower'"])


@rule('plain_act', 'activation-env', 'c003')
def test_plain_act_env_truthy_c003():
    result = invoke([], env={'PLAIN': '1'})
    expect_ok(result, ['plain=True', 'lit=True', 'sw=True', 'up=None', "lo='lower'"])


@rule('plain_act', 'activation-env', 'c004')
def test_plain_act_env_falsy_c004():
    result = invoke([], env={'PLAIN': '0'})
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', 'up=None', "lo='lower'"])


@rule('plain_act', 'activation-env', 'c005')
def test_plain_act_env_word_c005():
    result = invoke([], env={'PLAIN': 'yes'})
    expect_ok(result, ['plain=True', 'lit=True', 'sw=True', 'up=None', "lo='lower'"])


@rule('lit_act', 'activation', 'c006')
def test_lit_act_given_c006():
    result = invoke(['--lit'])
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', 'up=None', "lo='lower'"])


@rule('lit_act', 'activation-env', 'c007')
def test_lit_act_env_truthy_c007():
    result = invoke([], env={'LIT': '1'})
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', 'up=None', "lo='lower'"])


@rule('lit_act', 'activation-env', 'c008')
def test_lit_act_env_falsy_c008():
    result = invoke([], env={'LIT': '0'})
    expect_ok(result, ['plain=False', 'lit=False', 'sw=True', 'up=None', "lo='lower'"])


@rule('lit_act', 'activation-env', 'c009')
def test_lit_act_env_word_c009():
    result = invoke([], env={'LIT': 'yes'})
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', 'up=None', "lo='lower'"])


@rule('sw_act', 'activation', 'c010')
def test_sw_act_given_c010():
    result = invoke(['--sw'])
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', 'up=None', "lo='lower'"])


@rule('sw_act', 'activation', 'c011')
def test_sw_act_secondary_given_c011():
    result = invoke(['--no-sw'])
    expect_ok(result, ['plain=False', 'lit=True', 'sw=False', 'up=None', "lo='lower'"])


@rule('sw_act', 'activation-env', 'c012')
def test_sw_act_env_truthy_c012():
    result = invoke([], env={'SW': '1'})
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', 'up=None', "lo='lower'"])


@rule('sw_act', 'activation-env', 'c013')
def test_sw_act_env_falsy_c013():
    result = invoke([], env={'SW': '0'})
    expect_ok(result, ['plain=False', 'lit=True', 'sw=False', 'up=None', "lo='lower'"])


@rule('sw_act', 'activation-env', 'c014')
def test_sw_act_env_word_c014():
    result = invoke([], env={'SW': 'yes'})
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', 'up=None', "lo='lower'"])


@rule('up_act', 'activation', 'c015')
def test_up_act_given_c015():
    result = invoke(['--up'])
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', "up='upper'", "lo='lower'"])


@rule('up_act', 'activation-env', 'c016')
def test_up_act_env_truthy_c016():
    result = invoke([], env={'UP': '1'})
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', "up='upper'", "lo='lower'"])


@rule('up_act', 'activation-env', 'c017')
def test_up_act_env_falsy_c017():
    result = invoke([], env={'UP': '0'})
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', "up='False'", "lo='lower'"])


@rule('up_act', 'activation-env', 'c018')
def test_up_act_env_word_c018():
    result = invoke([], env={'UP': 'yes'})
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', "up='upper'", "lo='lower'"])


@rule('lo_act', 'activation', 'c019')
def test_lo_act_given_c019():
    result = invoke(['--lo'])
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', 'up=None', "lo='lower'"])


@rule('lo_act', 'activation-env', 'c020')
def test_lo_act_env_truthy_c020():
    result = invoke([], env={'LO': '1'})
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', 'up=None', "lo='lower'"])


@rule('lo_act', 'activation-env', 'c021')
def test_lo_act_env_falsy_c021():
    result = invoke([], env={'LO': '0'})
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', 'up=None', "lo='False'"])


@rule('lo_act', 'activation-env', 'c022')
def test_lo_act_env_word_c022():
    result = invoke([], env={'LO': 'yes'})
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', 'up=None', "lo='lower'"])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    (['--lo', '--up'], {'PLAIN': '1', 'SW': '1', 'LIT': '0', 'LO': 'true'}, {'sw': False}, {}, ['plain=True', 'lit=False', 'sw=True', "up='upper'", "lo='lower'"]),
    (['--up', '--lo', '--no-sw'], {'LO': 'no', 'SW': '1'}, {'up': False}, {'up': True}, ['plain=False', 'lit=True', 'sw=False', "up='upper'", "lo='lower'"]),
    (['--lit', '--up', '--plain'], {'LO': 'true'}, {'sw': True}, {'up': True, 'plain': False}, ['plain=True', 'lit=True', 'sw=True', "up='upper'", "lo='lower'"]),
    (['--up', '--sw'], {'PLAIN': '0', 'LO': 'no'}, {}, {}, ['plain=False', 'lit=True', 'sw=True', "up='upper'", "lo='False'"]),
    (['--lo', '--lit'], {}, {'plain': True}, {}, ['plain=True', 'lit=True', 'sw=True', 'up=None', "lo='lower'"]),
    (['--up', '--lit'], {'LIT': 'no'}, {'up': True, 'sw': False, 'plain': True}, {}, ['plain=True', 'lit=True', 'sw=False', "up='upper'", "lo='lower'"]),
    (['--sw', '--lit'], {'UP': '0'}, {'up': True}, {}, ['plain=False', 'lit=True', 'sw=True', "up='False'", "lo='lower'"]),
    ([], {'LIT': '1'}, {'plain': False}, {'plain': False}, ['plain=False', 'lit=True', 'sw=True', 'up=None', "lo='lower'"]),
    (['--lit'], {}, {}, {'lo': False, 'up': False}, ['plain=False', 'lit=True', 'sw=True', "up='False'", "lo='False'"]),
    (['--up', '--plain'], {}, {}, {}, ['plain=True', 'lit=True', 'sw=True', "up='upper'", "lo='lower'"]),
    (['--sw', '--lit'], {'LO': 'true'}, {'lit': False, 'lo': False}, {'plain': True}, ['plain=True', 'lit=True', 'sw=True', 'up=None', "lo='lower'"]),
    (['--plain', '--up', '--lo'], {'PLAIN': '1', 'SW': 'no', 'LO': '0', 'LIT': 'no'}, {}, {}, ['plain=True', 'lit=False', 'sw=False', "up='upper'", "lo='lower'"]),
    (['--no-sw', '--up', '--plain'], {'LO': 'true'}, {'sw': True}, {'lo': False, 'sw': False}, ['plain=True', 'lit=True', 'sw=False', "up='upper'", "lo='lower'"]),
    (['--lit', '--plain', '--lo'], {'PLAIN': 'no', 'LO': 'true'}, {'lo': True, 'sw': True}, {'lit': False}, ['plain=True', 'lit=True', 'sw=True', 'up=None', "lo='lower'"]),
    (['--lit', '--up', '--sw', '--lo', '--plain'], {}, {'sw': True, 'plain': True}, {'lo': False}, ['plain=True', 'lit=True', 'sw=True', "up='upper'", "lo='lower'"]),
    (['--plain', '--lo'], {}, {'lit': True, 'sw': False}, {'lit': True}, ['plain=True', 'lit=True', 'sw=False', 'up=None', "lo='lower'"]),
    (['--no-sw', '--up', '--plain'], {'LO': 'no'}, {'sw': True}, {'sw': False, 'lo': True}, ['plain=True', 'lit=True', 'sw=False', "up='upper'", "lo='False'"]),
    (['--up', '--lo', '--sw', '--plain'], {'UP': 'no'}, {'lit': False, 'plain': True}, {'sw': True}, ['plain=True', 'lit=False', 'sw=True', "up='upper'", "lo='lower'"]),
    (['--plain'], {'SW': 'no', 'PLAIN': 'no'}, {'plain': False}, {}, ['plain=True', 'lit=True', 'sw=False', 'up=None', "lo='lower'"]),
    (['--plain', '--lit'], {}, {'up': True}, {'sw': True}, ['plain=True', 'lit=True', 'sw=True', "up='True'", "lo='lower'"]),
    ([], {'UP': '1'}, {'plain': True}, {}, ['plain=True', 'lit=True', 'sw=True', "up='upper'", "lo='lower'"]),
    (['--lo', '--up', '--lit'], {}, {'plain': False, 'up': False}, {'plain': True}, ['plain=False', 'lit=True', 'sw=True', "up='upper'", "lo='lower'"]),
    (['--lit', '--sw', '--lo'], {'UP': '1', 'LO': 'no'}, {'plain': False, 'lo': False}, {'up': False}, ['plain=False', 'lit=True', 'sw=True', "up='upper'", "lo='lower'"]),
    (['--up', '--lo', '--plain'], {'LO': 'no', 'LIT': 'true'}, {'lit': True}, {'lo': True, 'lit': True, 'sw': False}, ['plain=True', 'lit=True', 'sw=False', "up='upper'", "lo='lower'"]),
    (['--lit', '--up'], {'PLAIN': '0', 'SW': '0'}, {}, {'lit': False}, ['plain=False', 'lit=True', 'sw=False', "up='upper'", "lo='lower'"]),
    (['--sw'], {'PLAIN': 'true', 'UP': 'true'}, {'lo': False, 'plain': False, 'sw': False}, {'up': False}, ['plain=True', 'lit=True', 'sw=True', "up='upper'", "lo='False'"]),
    ([], {'LO': '1', 'LIT': 'no', 'SW': '1', 'UP': '0'}, {'lo': False}, {'plain': True}, ['plain=True', 'lit=False', 'sw=True', "up='False'", "lo='lower'"]),
    (['--lit', '--plain'], {}, {'up': True, 'lit': False}, {'sw': False, 'lit': True, 'lo': True}, ['plain=True', 'lit=True', 'sw=False', "up='True'", "lo='lower'"]),
    (['--plain', '--lit', '--up'], {}, {'plain': True, 'sw': True, 'up': False}, {'up': True}, ['plain=True', 'lit=True', 'sw=True', "up='upper'", "lo='lower'"]),
    (['--lo', '--lit'], {'PLAIN': '0'}, {'sw': True}, {}, ['plain=False', 'lit=True', 'sw=True', 'up=None', "lo='lower'"]),
    (['--up', '--plain'], {}, {'plain': True}, {'sw': True}, ['plain=True', 'lit=True', 'sw=True', "up='upper'", "lo='lower'"]),
    (['--lo', '--up', '--plain'], {'LIT': 'true', 'PLAIN': '0', 'SW': '0'}, {'lit': False, 'plain': True}, {'plain': False}, ['plain=True', 'lit=True', 'sw=False', "up='upper'", "lo='lower'"]),
    (['--lit', '--plain'], {'UP': '0', 'LIT': '1'}, {'lit': False, 'lo': True}, {'sw': True}, ['plain=True', 'lit=True', 'sw=True', "up='False'", "lo='True'"]),
    (['--sw', '--lit', '--up'], {'LIT': '0'}, {'lit': False, 'lo': False}, {}, ['plain=False', 'lit=True', 'sw=True', "up='upper'", "lo='False'"]),
    (['--plain', '--up', '--no-sw'], {'SW': '1'}, {}, {'lo': False}, ['plain=True', 'lit=True', 'sw=False', "up='upper'", "lo='False'"]),
    (['--up', '--lo', '--lit'], {}, {'plain': False, 'lit': False}, {}, ['plain=False', 'lit=True', 'sw=True', "up='upper'", "lo='lower'"]),
    (['--plain', '--up'], {}, {'sw': True}, {'lit': False, 'sw': False}, ['plain=True', 'lit=False', 'sw=True', "up='upper'", "lo='lower'"]),
    (['--plain'], {'LO': 'no', 'PLAIN': 'true'}, {'sw': True}, {'sw': True}, ['plain=True', 'lit=True', 'sw=True', 'up=None', "lo='False'"]),
    (['--lit', '--lo'], {'LIT': 'no'}, {'up': False}, {'plain': True}, ['plain=True', 'lit=True', 'sw=True', "up='False'", "lo='lower'"]),
    (['--lit', '--lo'], {}, {'sw': False, 'lit': True}, {'plain': False, 'sw': False, 'up': False}, ['plain=False', 'lit=True', 'sw=False', "up='False'", "lo='lower'"]),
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
