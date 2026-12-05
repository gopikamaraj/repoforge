"""Feature tests for r-0f71fe77, generated from its IR by RepoForge (Phase 0).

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
    @click.option('--without-a', 'feat_a', is_flag=True, flag_value=False, **_default(defaults, 'without_a', None))
    @click.option('--with-a', 'feat_a', is_flag=True, flag_value=True, **_default(defaults, 'with_a', True))
    @click.option('--with-b', 'feat_b', is_flag=True, flag_value=True, **_default(defaults, 'with_b', True))
    @click.option('--without-b', 'feat_b', is_flag=True, flag_value=False, **_default(defaults, 'without_b', None))
    @click.option('--with-c', 'feat_c', is_flag=True, flag_value=True, **_default(defaults, 'with_c', True))
    @click.option('--without-c', 'feat_c', is_flag=True, flag_value=False, **_default(defaults, 'without_c', False))
    def cli(feat_a, feat_b, feat_c):
        click.echo(f"feat_a={feat_a!r}")
        click.echo(f"feat_b={feat_b!r}")
        click.echo(f"feat_c={feat_c!r}")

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
    assert not any(out.startswith(('feat_a=', 'feat_b=', 'feat_c=')) for out in result.output.splitlines())


@rule('wa_src', 'single-source', 'c001')
@rule('feat_a_slot', 'alone', 'c001')
def test_wa_src_cli_only_c001():
    result = invoke(['--without-a'])
    expect_ok(result, ['feat_a=False', 'feat_b=True', 'feat_c=False'])


@rule('wa_src', 'single-source', 'c002')
@rule('ya_src', 'single-source', 'c002')
def test_wa_src_config_only_c002():
    result = invoke([], default_map={'feat_a': False})
    expect_ok(result, ['feat_a=False', 'feat_b=True', 'feat_c=False'])


@rule('wa_src', 'single-source', 'c003')
@rule('ya_src', 'single-source', 'c003')
@rule('yb_src', 'single-source', 'c003')
@rule('wb_src', 'single-source', 'c003')
@rule('yc_src', 'single-source', 'c003')
@rule('wc_src', 'single-source', 'c003')
@rule('feat_a_slot', 'none', 'c003')
@rule('feat_b_slot', 'none', 'c003')
@rule('feat_c_slot', 'none', 'c003')
def test_wa_src_default_only_c003():
    result = invoke([])
    expect_ok(result, ['feat_a=True', 'feat_b=True', 'feat_c=False'])


@rule('wa_src', 'source-pair', 'c004')
def test_wa_src_cli_and_config_c004():
    result = invoke(['--without-a'], default_map={'feat_a': False})
    expect_ok(result, ['feat_a=False', 'feat_b=True', 'feat_c=False'])


@rule('ya_src', 'single-source', 'c005')
@rule('feat_a_slot', 'alone', 'c005')
def test_ya_src_cli_only_c005():
    result = invoke(['--with-a'])
    expect_ok(result, ['feat_a=True', 'feat_b=True', 'feat_c=False'])


@rule('ya_src', 'source-pair', 'c006')
def test_ya_src_cli_and_config_c006():
    result = invoke(['--with-a'], default_map={'feat_a': False})
    expect_ok(result, ['feat_a=True', 'feat_b=True', 'feat_c=False'])


@rule('yb_src', 'single-source', 'c007')
@rule('feat_b_slot', 'alone', 'c007')
def test_yb_src_cli_only_c007():
    result = invoke(['--with-b'])
    expect_ok(result, ['feat_a=True', 'feat_b=True', 'feat_c=False'])


@rule('yb_src', 'single-source', 'c008')
@rule('wb_src', 'single-source', 'c008')
def test_yb_src_config_only_c008():
    result = invoke([], default_map={'feat_b': False})
    expect_ok(result, ['feat_a=True', 'feat_b=False', 'feat_c=False'])


@rule('yb_src', 'source-pair', 'c009')
def test_yb_src_cli_and_config_c009():
    result = invoke(['--with-b'], default_map={'feat_b': False})
    expect_ok(result, ['feat_a=True', 'feat_b=True', 'feat_c=False'])


@rule('wb_src', 'single-source', 'c010')
@rule('feat_b_slot', 'alone', 'c010')
def test_wb_src_cli_only_c010():
    result = invoke(['--without-b'])
    expect_ok(result, ['feat_a=True', 'feat_b=False', 'feat_c=False'])


@rule('wb_src', 'source-pair', 'c011')
def test_wb_src_cli_and_config_c011():
    result = invoke(['--without-b'], default_map={'feat_b': False})
    expect_ok(result, ['feat_a=True', 'feat_b=False', 'feat_c=False'])


@rule('yc_src', 'single-source', 'c012')
@rule('feat_c_slot', 'alone', 'c012')
def test_yc_src_cli_only_c012():
    result = invoke(['--with-c'])
    expect_ok(result, ['feat_a=True', 'feat_b=True', 'feat_c=True'])


@rule('yc_src', 'single-source', 'c013')
@rule('wc_src', 'single-source', 'c013')
def test_yc_src_config_only_c013():
    result = invoke([], default_map={'feat_c': False})
    expect_ok(result, ['feat_a=True', 'feat_b=True', 'feat_c=False'])


@rule('yc_src', 'source-pair', 'c014')
def test_yc_src_cli_and_config_c014():
    result = invoke(['--with-c'], default_map={'feat_c': False})
    expect_ok(result, ['feat_a=True', 'feat_b=True', 'feat_c=True'])


@rule('wc_src', 'single-source', 'c015')
@rule('feat_c_slot', 'alone', 'c015')
def test_wc_src_cli_only_c015():
    result = invoke(['--without-c'])
    expect_ok(result, ['feat_a=True', 'feat_b=True', 'feat_c=False'])


@rule('wc_src', 'source-pair', 'c016')
def test_wc_src_cli_and_config_c016():
    result = invoke(['--without-c'], default_map={'feat_c': False})
    expect_ok(result, ['feat_a=True', 'feat_b=True', 'feat_c=False'])


@rule('feat_a_slot', 'pair', 'c017')
def test_feat_a_slot_without_a_then_with_a_c017():
    result = invoke(['--without-a', '--with-a'])
    expect_ok(result, ['feat_a=True', 'feat_b=True', 'feat_c=False'])


@rule('feat_a_slot', 'pair', 'c018')
def test_feat_a_slot_with_a_then_without_a_c018():
    result = invoke(['--with-a', '--without-a'])
    expect_ok(result, ['feat_a=False', 'feat_b=True', 'feat_c=False'])


@rule('feat_a_slot', 'config', 'c019')
def test_feat_a_slot_dest_from_config_c019():
    result = invoke([], default_map={'feat_a': True})
    expect_ok(result, ['feat_a=True', 'feat_b=True', 'feat_c=False'])


@rule('feat_a_slot', 'config', 'c020')
def test_feat_a_slot_config_and_without_a_c020():
    result = invoke(['--without-a'], default_map={'feat_a': True})
    expect_ok(result, ['feat_a=False', 'feat_b=True', 'feat_c=False'])


@rule('feat_a_slot', 'config', 'c021')
def test_feat_a_slot_config_and_with_a_c021():
    result = invoke(['--with-a'], default_map={'feat_a': True})
    expect_ok(result, ['feat_a=True', 'feat_b=True', 'feat_c=False'])


@rule('feat_b_slot', 'pair', 'c022')
def test_feat_b_slot_with_b_then_without_b_c022():
    result = invoke(['--with-b', '--without-b'])
    expect_ok(result, ['feat_a=True', 'feat_b=False', 'feat_c=False'])


@rule('feat_b_slot', 'pair', 'c023')
def test_feat_b_slot_without_b_then_with_b_c023():
    result = invoke(['--without-b', '--with-b'])
    expect_ok(result, ['feat_a=True', 'feat_b=True', 'feat_c=False'])


@rule('feat_b_slot', 'config', 'c024')
def test_feat_b_slot_dest_from_config_c024():
    result = invoke([], default_map={'feat_b': True})
    expect_ok(result, ['feat_a=True', 'feat_b=True', 'feat_c=False'])


@rule('feat_b_slot', 'config', 'c025')
def test_feat_b_slot_config_and_with_b_c025():
    result = invoke(['--with-b'], default_map={'feat_b': True})
    expect_ok(result, ['feat_a=True', 'feat_b=True', 'feat_c=False'])


@rule('feat_b_slot', 'config', 'c026')
def test_feat_b_slot_config_and_without_b_c026():
    result = invoke(['--without-b'], default_map={'feat_b': True})
    expect_ok(result, ['feat_a=True', 'feat_b=False', 'feat_c=False'])


@rule('feat_c_slot', 'pair', 'c027')
def test_feat_c_slot_with_c_then_without_c_c027():
    result = invoke(['--with-c', '--without-c'])
    expect_ok(result, ['feat_a=True', 'feat_b=True', 'feat_c=False'])


@rule('feat_c_slot', 'pair', 'c028')
def test_feat_c_slot_without_c_then_with_c_c028():
    result = invoke(['--without-c', '--with-c'])
    expect_ok(result, ['feat_a=True', 'feat_b=True', 'feat_c=True'])


@rule('feat_c_slot', 'config', 'c029')
def test_feat_c_slot_dest_from_config_c029():
    result = invoke([], default_map={'feat_c': True})
    expect_ok(result, ['feat_a=True', 'feat_b=True', 'feat_c=True'])


@rule('feat_c_slot', 'config', 'c030')
def test_feat_c_slot_config_and_with_c_c030():
    result = invoke(['--with-c'], default_map={'feat_c': True})
    expect_ok(result, ['feat_a=True', 'feat_b=True', 'feat_c=True'])


@rule('feat_c_slot', 'config', 'c031')
def test_feat_c_slot_config_and_without_c_c031():
    result = invoke(['--without-c'], default_map={'feat_c': True})
    expect_ok(result, ['feat_a=True', 'feat_b=True', 'feat_c=False'])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    (['--with-b'], {}, {'feat_b': False, 'feat_c': False, 'feat_a': False}, {'with_b': False}, ['feat_a=False', 'feat_b=True', 'feat_c=False']),
    (['--without-c', '--without-b', '--with-b'], {}, {'feat_c': False, 'feat_b': False, 'feat_a': True}, {'without_c': True}, ['feat_a=True', 'feat_b=True', 'feat_c=False']),
    (['--with-b', '--without-b', '--without-a', '--without-c'], {}, {'feat_c': True, 'feat_a': True}, {'without_b': True, 'without_a': True}, ['feat_a=False', 'feat_b=False', 'feat_c=False']),
    (['--without-c'], {}, {'feat_a': True, 'feat_b': False}, {}, ['feat_a=True', 'feat_b=False', 'feat_c=False']),
    (['--without-c', '--with-b'], {}, {}, {'without_c': True}, ['feat_a=True', 'feat_b=True', 'feat_c=False']),
    (['--with-a', '--without-c', '--with-c', '--without-b'], {}, {'feat_a': False, 'feat_c': False}, {'with_b': True, 'with_c': True}, ['feat_a=True', 'feat_b=False', 'feat_c=True']),
    (['--with-a', '--without-a', '--without-b', '--with-c'], {}, {'feat_a': False, 'feat_b': False, 'feat_c': True}, {'with_a': False}, ['feat_a=False', 'feat_b=False', 'feat_c=True']),
    (['--without-a', '--with-b', '--with-c'], {}, {'feat_c': False}, {'with_b': True, 'without_b': False}, ['feat_a=False', 'feat_b=True', 'feat_c=True']),
    (['--with-c', '--without-a', '--without-b', '--with-a'], {}, {'feat_c': False}, {'without_a': False, 'with_a': False}, ['feat_a=True', 'feat_b=False', 'feat_c=True']),
    (['--without-a', '--without-b', '--with-a'], {}, {'feat_a': False, 'feat_c': False}, {'without_a': True, 'without_c': False}, ['feat_a=True', 'feat_b=False', 'feat_c=False']),
    (['--without-a', '--without-c', '--without-b', '--with-c'], {}, {'feat_b': True, 'feat_a': False}, {'with_b': False, 'with_c': False}, ['feat_a=False', 'feat_b=False', 'feat_c=True']),
    (['--without-c', '--without-b', '--with-b', '--with-c', '--with-a'], {}, {'feat_c': False, 'feat_b': False, 'feat_a': False}, {'without_a': True, 'with_a': False}, ['feat_a=True', 'feat_b=True', 'feat_c=True']),
    (['--without-b', '--without-c'], {}, {'feat_c': True}, {}, ['feat_a=True', 'feat_b=False', 'feat_c=False']),
    (['--without-a', '--without-b'], {}, {'feat_c': True, 'feat_a': True}, {'without_a': True, 'without_b': True}, ['feat_a=False', 'feat_b=False', 'feat_c=True']),
    (['--with-b', '--without-c', '--with-c', '--without-a', '--with-a'], {}, {'feat_a': False}, {}, ['feat_a=True', 'feat_b=True', 'feat_c=True']),
    (['--without-c', '--with-b', '--without-a', '--without-b', '--with-a'], {}, {'feat_c': False, 'feat_b': False}, {'with_c': False}, ['feat_a=True', 'feat_b=False', 'feat_c=False']),
    (['--with-b', '--without-c'], {}, {}, {'with_b': True}, ['feat_a=True', 'feat_b=True', 'feat_c=False']),
    (['--without-c', '--with-c', '--with-a'], {}, {'feat_c': True, 'feat_a': True}, {'with_b': True}, ['feat_a=True', 'feat_b=True', 'feat_c=True']),
    ([], {}, {'feat_b': True}, {}, ['feat_a=True', 'feat_b=True', 'feat_c=False']),
    (['--with-c', '--with-a', '--without-a'], {}, {'feat_c': False, 'feat_b': True}, {'with_b': False}, ['feat_a=False', 'feat_b=True', 'feat_c=True']),
    (['--without-b', '--with-a'], {}, {'feat_a': False, 'feat_c': True}, {'without_b': True, 'with_b': False}, ['feat_a=True', 'feat_b=False', 'feat_c=True']),
    (['--with-a', '--without-c', '--with-c'], {}, {}, {'without_b': True, 'without_c': True, 'without_a': False}, ['feat_a=True', 'feat_b=True', 'feat_c=True']),
    (['--without-c', '--with-a', '--with-b'], {}, {'feat_a': True, 'feat_b': False}, {'without_c': False, 'with_b': True}, ['feat_a=True', 'feat_b=True', 'feat_c=False']),
    (['--with-a', '--with-c', '--without-b'], {}, {'feat_b': True, 'feat_a': True}, {'with_a': False}, ['feat_a=True', 'feat_b=False', 'feat_c=True']),
    (['--without-c'], {}, {'feat_b': True, 'feat_c': False, 'feat_a': False}, {'with_a': False}, ['feat_a=False', 'feat_b=True', 'feat_c=False']),
    (['--with-c', '--without-b', '--with-b'], {}, {'feat_c': True, 'feat_a': True}, {'with_c': True, 'with_b': False, 'with_a': True}, ['feat_a=True', 'feat_b=True', 'feat_c=True']),
    (['--with-b', '--with-a', '--without-a'], {}, {'feat_a': True}, {'without_c': False}, ['feat_a=False', 'feat_b=True', 'feat_c=False']),
    (['--without-c', '--with-b', '--without-a'], {}, {}, {}, ['feat_a=False', 'feat_b=True', 'feat_c=False']),
    (['--without-c', '--without-a', '--without-b', '--with-a'], {}, {'feat_c': True, 'feat_a': True}, {'with_a': False}, ['feat_a=True', 'feat_b=False', 'feat_c=False']),
    (['--with-a', '--without-b'], {}, {}, {'with_c': False, 'without_b': False, 'without_c': True}, ['feat_a=True', 'feat_b=False', 'feat_c=True']),
    (['--without-c', '--with-a'], {}, {}, {'without_b': True, 'with_b': True}, ['feat_a=True', 'feat_b=True', 'feat_c=False']),
    (['--with-a', '--without-b', '--with-c'], {}, {'feat_c': True}, {'with_a': True, 'without_a': False, 'with_c': True}, ['feat_a=True', 'feat_b=False', 'feat_c=True']),
    (['--without-b', '--without-a', '--with-c'], {}, {'feat_b': False, 'feat_c': False}, {}, ['feat_a=False', 'feat_b=False', 'feat_c=True']),
    (['--without-c', '--with-a', '--with-c'], {}, {'feat_b': False, 'feat_a': False}, {'without_b': False, 'with_c': True}, ['feat_a=True', 'feat_b=False', 'feat_c=True']),
    (['--without-a', '--with-b'], {}, {'feat_a': True, 'feat_c': True}, {}, ['feat_a=False', 'feat_b=True', 'feat_c=True']),
    (['--without-a', '--without-b'], {}, {}, {'with_a': True}, ['feat_a=False', 'feat_b=False', 'feat_c=False']),
    (['--without-a', '--with-c', '--with-a', '--without-c'], {}, {'feat_c': True}, {'without_a': False, 'without_b': False}, ['feat_a=True', 'feat_b=False', 'feat_c=False']),
    (['--without-c', '--with-c', '--without-a', '--without-b'], {}, {'feat_a': False}, {}, ['feat_a=False', 'feat_b=False', 'feat_c=True']),
    (['--with-b', '--without-c'], {}, {'feat_c': False, 'feat_b': True}, {}, ['feat_a=True', 'feat_b=True', 'feat_c=False']),
    (['--without-b', '--with-c'], {}, {'feat_a': True}, {'without_a': True}, ['feat_a=True', 'feat_b=False', 'feat_c=True']),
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
