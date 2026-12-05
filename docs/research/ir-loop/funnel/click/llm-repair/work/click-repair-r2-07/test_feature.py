"""Feature tests for foreign-enum-support, generated from its IR by RepoForge (Phase 0).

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
    @click.option('--level', **_default(defaults, 'level', None), **({} if plain else {'enum_map': {'debug': 'EXT_DEBUG', 'info': 'EXT_INFO'}}))
    def cli(level):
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
    assert not any(out.startswith(('level=',)) for out in result.output.splitlines())


@rule('l_res', 'single-source', 'c001')
@rule('l_val', 'member', 'c001')
def test_l_res_cli_only_c001():
    result = invoke(['--level', 'debug'])
    expect_ok(result, ["level='debug'"])


@rule('l_res', 'single-source', 'c002')
def test_l_res_config_only_c002():
    result = invoke([], default_map={'level': 'info'})
    expect_ok(result, ["level='info'"])


@rule('l_res', 'single-source', 'c003')
def test_l_res_default_only_c003():
    result = invoke([], defaults={'level': 'debug'})
    expect_ok(result, ["level='debug'"])


@rule('l_res', 'source-pair', 'c004')
def test_l_res_cli_and_config_c004():
    result = invoke(['--level', 'debug'], default_map={'level': 'info'})
    expect_ok(result, ["level='debug'"])


@rule('l_res', 'source-pair', 'c005')
def test_l_res_cli_and_default_c005():
    result = invoke(['--level', 'debug'], defaults={'level': 'debug'})
    expect_ok(result, ["level='debug'"])


@rule('l_res', 'source-pair', 'c006')
def test_l_res_config_and_default_c006():
    result = invoke([], default_map={'level': 'info'}, defaults={'level': 'debug'})
    expect_ok(result, ["level='info'"])


@rule('l_trans', 'mixed-case', 'c007')
def test_l_trans_mixed_case_c007():
    result = invoke(['--level', 'MiXeD'])
    expect_error(result, "Error: Invalid value for '--level': Invalid level 'MiXeD'. Use debug or info.")


@rule('l_val', 'member', 'c008')
def test_l_val_member_info_c008():
    result = invoke(['--level', 'info'])
    expect_ok(result, ["level='info'"])


@rule('l_val', 'outsider', 'c009')
def test_l_val_outsider_c009():
    result = invoke(['--level', 'zz-outsider'])
    expect_error(result, "Error: Invalid value for '--level': Invalid level 'zz-outsider'. Use debug or info.")


@rule('l_trans', 'guard', 'c010')
def test_guard_l_trans_without_keyword_mixed_case_c010():
    result = invoke(['--level', 'MiXeD'], plain=True)
    expect_ok(result, ["level='MiXeD'"])


@rule('l_val', 'guard', 'c011')
def test_guard_l_val_without_keyword_outsider_c011():
    result = invoke(['--level', 'zz-outsider'], plain=True)
    expect_ok(result, ["level='zz-outsider'"])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    (['--level', 'debug'], {}, {}, {'level': 'info'}, ["level='debug'"]),
    (['--level', 'info'], {}, {'level': 'info'}, {}, ["level='info'"]),
    (['--level', 'info'], {}, {}, {'level': 'debug'}, ["level='info'"]),
    (['--level', 'info'], {}, {}, {}, ["level='info'"]),
    ([], {}, {}, {'level': 'info'}, ["level='info'"]),
    ([], {}, {}, {}, ['level=None']),
    (['--level', 'info'], {}, {'level': 'debug'}, {}, ["level='info'"]),
    (['--level', 'debug'], {}, {'level': 'info'}, {}, ["level='debug'"]),
    (['--level', 'debug'], {}, {'level': 'debug'}, {}, ["level='debug'"]),
    ([], {}, {'level': 'info'}, {}, ["level='info'"]),
    ([], {}, {'level': 'debug'}, {}, ["level='debug'"]),
    (['--level', 'debug'], {}, {}, {}, ["level='debug'"]),
    ([], {}, {'level': 'debug'}, {'level': 'info'}, ["level='debug'"]),
    ([], {}, {}, {'level': 'debug'}, ["level='debug'"]),
    ([], {}, {'level': 'info'}, {'level': 'info'}, ["level='info'"]),
    (['--level', 'debug'], {}, {}, {'level': 'debug'}, ["level='debug'"]),
    (['--level', 'info'], {}, {'level': 'debug'}, {'level': 'info'}, ["level='info'"]),
    (['--level', 'debug'], {}, {'level': 'info'}, {'level': 'debug'}, ["level='debug'"]),
    (['--level', 'debug'], {}, {'level': 'debug'}, {'level': 'info'}, ["level='debug'"]),
    ([], {}, {'level': 'info'}, {'level': 'debug'}, ["level='info'"]),
    (['--level', 'info'], {}, {}, {'level': 'info'}, ["level='info'"]),
    (['--level', 'info'], {}, {'level': 'info'}, {'level': 'info'}, ["level='info'"]),
    (['--level', 'debug'], {}, {'level': 'debug'}, {'level': 'debug'}, ["level='debug'"]),
    ([], {}, {'level': 'debug'}, {'level': 'debug'}, ["level='debug'"]),
    (['--level', 'info'], {}, {'level': 'info'}, {'level': 'debug'}, ["level='info'"]),
    (['--level', 'info'], {}, {'level': 'debug'}, {'level': 'debug'}, ["level='info'"]),
    (['--level', 'debug'], {}, {'level': 'info'}, {'level': 'info'}, ["level='debug'"]),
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
