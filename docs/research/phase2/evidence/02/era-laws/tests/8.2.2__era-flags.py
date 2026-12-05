"""Era law probe era-flags at click 8.2.2 (era 8.2.2).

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


def invoke(args, env=None, default_map=None, defaults=None, plain=False):
    environ = {name: None for name in ENVVARS}
    environ.update(env or {})
    extra = {"default_map": default_map} if default_map else {}
    return CliRunner().invoke(make_cli(defaults, plain), args, env=environ, **extra)


def expect_ok(result, lines):
    assert result.exit_code == 0, result.output
    assert result.output.splitlines() == lines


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
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', "up='False'", "lo='True'"])


@rule('plain_act', 'activation', 'c002')
def test_plain_act_given_c002():
    result = invoke(['--plain'])
    expect_ok(result, ['plain=True', 'lit=True', 'sw=True', "up='False'", "lo='True'"])


@rule('plain_act', 'activation-env', 'c003')
def test_plain_act_env_truthy_c003():
    result = invoke([], env={'PLAIN': '1'})
    expect_ok(result, ['plain=True', 'lit=True', 'sw=True', "up='False'", "lo='True'"])


@rule('plain_act', 'activation-env', 'c004')
def test_plain_act_env_falsy_c004():
    result = invoke([], env={'PLAIN': '0'})
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', "up='False'", "lo='True'"])


@rule('plain_act', 'activation-env', 'c005')
def test_plain_act_env_word_c005():
    result = invoke([], env={'PLAIN': 'yes'})
    expect_ok(result, ['plain=True', 'lit=True', 'sw=True', "up='False'", "lo='True'"])


@rule('lit_act', 'activation', 'c006')
def test_lit_act_given_c006():
    result = invoke(['--lit'])
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', "up='False'", "lo='True'"])


@rule('lit_act', 'activation-env', 'c007')
def test_lit_act_env_truthy_c007():
    result = invoke([], env={'LIT': '1'})
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', "up='False'", "lo='True'"])


@rule('lit_act', 'activation-env', 'c008')
def test_lit_act_env_falsy_c008():
    result = invoke([], env={'LIT': '0'})
    expect_ok(result, ['plain=False', 'lit=False', 'sw=True', "up='False'", "lo='True'"])


@rule('lit_act', 'activation-env', 'c009')
def test_lit_act_env_word_c009():
    result = invoke([], env={'LIT': 'yes'})
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', "up='False'", "lo='True'"])


@rule('sw_act', 'activation', 'c010')
def test_sw_act_given_c010():
    result = invoke(['--sw'])
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', "up='False'", "lo='True'"])


@rule('sw_act', 'activation', 'c011')
def test_sw_act_secondary_given_c011():
    result = invoke(['--no-sw'])
    expect_ok(result, ['plain=False', 'lit=True', 'sw=False', "up='False'", "lo='True'"])


@rule('sw_act', 'activation-env', 'c012')
def test_sw_act_env_truthy_c012():
    result = invoke([], env={'SW': '1'})
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', "up='False'", "lo='True'"])


@rule('sw_act', 'activation-env', 'c013')
def test_sw_act_env_falsy_c013():
    result = invoke([], env={'SW': '0'})
    expect_ok(result, ['plain=False', 'lit=True', 'sw=False', "up='False'", "lo='True'"])


@rule('sw_act', 'activation-env', 'c014')
def test_sw_act_env_word_c014():
    result = invoke([], env={'SW': 'yes'})
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', "up='False'", "lo='True'"])


@rule('up_act', 'activation', 'c015')
def test_up_act_given_c015():
    result = invoke(['--up'])
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', "up='upper'", "lo='True'"])


@rule('up_act', 'activation-env', 'c016')
def test_up_act_env_truthy_c016():
    result = invoke([], env={'UP': '1'})
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', "up='upper'", "lo='True'"])


@rule('up_act', 'activation-env', 'c017')
def test_up_act_env_falsy_c017():
    result = invoke([], env={'UP': '0'})
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', "up='False'", "lo='True'"])


@rule('up_act', 'activation-env', 'c018')
def test_up_act_env_word_c018():
    result = invoke([], env={'UP': 'yes'})
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', "up='upper'", "lo='True'"])


@rule('lo_act', 'activation', 'c019')
def test_lo_act_given_c019():
    result = invoke(['--lo'])
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', "up='False'", "lo='lower'"])


@rule('lo_act', 'activation-env', 'c020')
def test_lo_act_env_truthy_c020():
    result = invoke([], env={'LO': '1'})
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', "up='False'", "lo='lower'"])


@rule('lo_act', 'activation-env', 'c021')
def test_lo_act_env_falsy_c021():
    result = invoke([], env={'LO': '0'})
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', "up='False'", "lo='False'"])


@rule('lo_act', 'activation-env', 'c022')
def test_lo_act_env_word_c022():
    result = invoke([], env={'LO': 'yes'})
    expect_ok(result, ['plain=False', 'lit=True', 'sw=True', "up='False'", "lo='lower'"])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    (['--plain'], {'PLAIN': '1', 'SW': '1'}, {}, {'lit': False, 'up': True}, ['plain=True', 'lit=False', 'sw=True', "up='True'", "lo='True'"]),
    (['--lo'], {}, {'up': False, 'plain': True}, {}, ['plain=True', 'lit=True', 'sw=True', "up='False'", "lo='lower'"]),
    (['--up', '--plain'], {'SW': 'true', 'PLAIN': '1'}, {'sw': False}, {'up': True}, ['plain=True', 'lit=True', 'sw=True', "up='upper'", "lo='True'"]),
    (['--lit'], {'PLAIN': 'true'}, {'plain': False, 'up': True}, {'sw': False}, ['plain=True', 'lit=True', 'sw=False', "up='upper'", "lo='True'"]),
    (['--lit', '--lo'], {'LIT': 'no'}, {}, {'lo': True}, ['plain=False', 'lit=True', 'sw=True', "up='False'", "lo='lower'"]),
    (['--lit', '--plain', '--sw'], {'LIT': 'no', 'PLAIN': '0'}, {'plain': False, 'sw': False}, {'sw': False}, ['plain=True', 'lit=True', 'sw=True', "up='False'", "lo='True'"]),
    (['--up', '--lo'], {'LIT': '1', 'UP': '1', 'SW': 'no'}, {'lit': False, 'up': True}, {'up': False, 'sw': True, 'lo': True}, ['plain=False', 'lit=True', 'sw=False', "up='upper'", "lo='lower'"]),
    (['--lit', '--plain', '--sw'], {'PLAIN': 'no', 'SW': '0'}, {'up': True}, {}, ['plain=True', 'lit=True', 'sw=True', "up='upper'", "lo='True'"]),
    (['--lo', '--lit'], {'LO': 'true', 'LIT': 'no'}, {'plain': True, 'lo': False, 'sw': False}, {'sw': True}, ['plain=True', 'lit=True', 'sw=False', "up='False'", "lo='lower'"]),
    (['--lit', '--lo', '--up', '--plain'], {'LIT': '1', 'LO': '0'}, {'up': True}, {'lo': False, 'up': True}, ['plain=True', 'lit=True', 'sw=True', "up='upper'", "lo='lower'"]),
    (['--up', '--lit'], {'UP': '0', 'SW': '1'}, {}, {'lo': True}, ['plain=False', 'lit=True', 'sw=True', "up='upper'", "lo='True'"]),
    (['--lo', '--up', '--plain'], {'UP': 'no', 'PLAIN': 'no'}, {'up': False}, {'sw': True, 'plain': True}, ['plain=True', 'lit=True', 'sw=True', "up='upper'", "lo='lower'"]),
    (['--lo', '--lit', '--up'], {}, {'plain': True, 'sw': False}, {'lit': True, 'sw': True}, ['plain=True', 'lit=True', 'sw=False', "up='upper'", "lo='lower'"]),
    (['--plain', '--lit'], {'LIT': '0'}, {'lit': False, 'sw': True}, {'plain': True, 'lo': True}, ['plain=True', 'lit=True', 'sw=True', "up='False'", "lo='True'"]),
    (['--lit'], {'SW': 'no', 'PLAIN': '0'}, {'lo': True}, {'sw': True, 'plain': False}, ['plain=False', 'lit=True', 'sw=False', "up='False'", "lo='lower'"]),
    (['--lo'], {'UP': 'no'}, {'plain': True, 'sw': True, 'lo': False}, {'plain': False}, ['plain=True', 'lit=True', 'sw=True', "up='False'", "lo='lower'"]),
    (['--lo', '--sw', '--plain'], {'SW': '0'}, {'sw': False}, {'lo': True}, ['plain=True', 'lit=True', 'sw=True', "up='False'", "lo='lower'"]),
    (['--lo', '--lit', '--plain'], {}, {'lit': True}, {'sw': False}, ['plain=True', 'lit=True', 'sw=False', "up='False'", "lo='lower'"]),
    (['--up'], {'PLAIN': '0'}, {'lo': False}, {'sw': True, 'lo': True, 'plain': True, 'up': False}, ['plain=False', 'lit=True', 'sw=True', "up='upper'", "lo='False'"]),
    ([], {}, {'up': False, 'lit': False}, {}, ['plain=False', 'lit=False', 'sw=True', "up='False'", "lo='True'"]),
    (['--sw', '--lit'], {}, {'sw': False, 'up': False, 'lit': True}, {}, ['plain=False', 'lit=True', 'sw=True', "up='False'", "lo='True'"]),
    (['--lo', '--lit'], {'LO': 'true', 'LIT': '1'}, {'plain': False}, {'plain': False}, ['plain=False', 'lit=True', 'sw=True', "up='False'", "lo='lower'"]),
    (['--lit', '--plain'], {'UP': '0', 'SW': '0'}, {'plain': True}, {'lo': False, 'plain': False}, ['plain=True', 'lit=True', 'sw=False', "up='False'", "lo='False'"]),
    (['--up'], {'LIT': '1'}, {'plain': False, 'lit': True}, {'sw': False, 'up': True}, ['plain=False', 'lit=True', 'sw=False', "up='upper'", "lo='True'"]),
    (['--plain', '--up'], {}, {}, {}, ['plain=True', 'lit=True', 'sw=True', "up='upper'", "lo='True'"]),
    (['--lo'], {}, {'up': True}, {'lo': True, 'lit': True}, ['plain=False', 'lit=True', 'sw=True', "up='upper'", "lo='lower'"]),
    (['--sw', '--plain'], {'PLAIN': 'no'}, {}, {'lo': True, 'lit': False}, ['plain=True', 'lit=False', 'sw=True', "up='False'", "lo='True'"]),
    (['--lit', '--sw'], {'UP': 'no', 'SW': 'no', 'LO': 'no'}, {'up': False, 'lit': False, 'lo': False}, {}, ['plain=False', 'lit=True', 'sw=True', "up='False'", "lo='False'"]),
    (['--plain'], {'PLAIN': 'true', 'LIT': 'no'}, {'sw': True}, {'lo': False}, ['plain=True', 'lit=False', 'sw=True', "up='False'", "lo='False'"]),
    (['--plain', '--lit', '--up', '--lo', '--sw'], {'PLAIN': 'no', 'UP': 'no'}, {'plain': True, 'sw': True}, {'up': True, 'sw': True}, ['plain=True', 'lit=True', 'sw=True', "up='upper'", "lo='lower'"]),
    (['--plain', '--lo'], {}, {'plain': False, 'up': True, 'lit': True}, {'plain': False}, ['plain=True', 'lit=True', 'sw=True', "up='upper'", "lo='lower'"]),
    (['--up', '--lit', '--no-sw'], {'SW': '0'}, {}, {}, ['plain=False', 'lit=True', 'sw=False', "up='upper'", "lo='True'"]),
    (['--sw', '--lit'], {'SW': '1'}, {'sw': True, 'up': False}, {'up': True, 'lo': True, 'plain': False}, ['plain=False', 'lit=True', 'sw=True', "up='False'", "lo='True'"]),
    (['--lit', '--plain'], {'PLAIN': 'true'}, {'plain': True, 'up': True}, {}, ['plain=True', 'lit=True', 'sw=True', "up='upper'", "lo='True'"]),
    (['--up', '--plain'], {'SW': '1'}, {}, {'sw': True, 'plain': False}, ['plain=True', 'lit=True', 'sw=True', "up='upper'", "lo='True'"]),
    (['--up'], {'LO': 'no', 'SW': '1'}, {'lit': False, 'plain': True}, {'lit': True}, ['plain=True', 'lit=False', 'sw=True', "up='upper'", "lo='False'"]),
    (['--lo', '--lit'], {}, {'plain': True}, {'sw': True, 'lo': True, 'lit': True}, ['plain=True', 'lit=True', 'sw=True', "up='False'", "lo='lower'"]),
    (['--lit', '--lo'], {'SW': '1', 'LIT': '0'}, {}, {'up': True}, ['plain=False', 'lit=True', 'sw=True', "up='True'", "lo='lower'"]),
    (['--up', '--sw', '--plain'], {'LO': 'no'}, {}, {'up': True}, ['plain=True', 'lit=True', 'sw=True', "up='upper'", "lo='False'"]),
    (['--no-sw', '--plain'], {'PLAIN': 'no'}, {'lit': False, 'lo': False, 'up': False}, {}, ['plain=True', 'lit=False', 'sw=False', "up='False'", "lo='False'"]),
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
