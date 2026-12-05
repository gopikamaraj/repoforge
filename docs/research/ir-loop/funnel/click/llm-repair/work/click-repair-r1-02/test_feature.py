"""Feature tests for restrict-enum-values, generated from its IR by RepoForge (Phase 0).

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
    @click.option('--log-level', **_default(defaults, 'log_level', None), **({} if plain else {'enum_values': ['DEBUG', 'INFO', 'ERROR']}))
    def cli(log_level):
        click.echo(f"log_level={log_level!r}")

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
    assert not any(out.startswith(('log_level=',)) for out in result.output.splitlines())


@rule('log_res', 'single-source', 'c001')
@rule('log_val', 'member', 'c001')
def test_log_res_cli_only_c001():
    result = invoke(['--log-level', 'DEBUG'])
    expect_ok(result, ["log_level='DEBUG'"])


@rule('log_res', 'single-source', 'c002')
def test_log_res_config_only_c002():
    result = invoke([], default_map={'log_level': 'INFO'})
    expect_ok(result, ["log_level='INFO'"])


@rule('log_res', 'single-source', 'c003')
def test_log_res_default_only_c003():
    result = invoke([], defaults={'log_level': 'ERROR'})
    expect_ok(result, ["log_level='ERROR'"])


@rule('log_res', 'source-pair', 'c004')
def test_log_res_cli_and_config_c004():
    result = invoke(['--log-level', 'DEBUG'], default_map={'log_level': 'INFO'})
    expect_ok(result, ["log_level='DEBUG'"])


@rule('log_res', 'source-pair', 'c005')
def test_log_res_cli_and_default_c005():
    result = invoke(['--log-level', 'DEBUG'], defaults={'log_level': 'ERROR'})
    expect_ok(result, ["log_level='DEBUG'"])


@rule('log_res', 'source-pair', 'c006')
def test_log_res_config_and_default_c006():
    result = invoke([], default_map={'log_level': 'INFO'}, defaults={'log_level': 'ERROR'})
    expect_ok(result, ["log_level='INFO'"])


@rule('log_val', 'member', 'c007')
def test_log_val_member_info_c007():
    result = invoke(['--log-level', 'INFO'])
    expect_ok(result, ["log_level='INFO'"])


@rule('log_val', 'member', 'c008')
def test_log_val_member_error_c008():
    result = invoke(['--log-level', 'ERROR'])
    expect_ok(result, ["log_level='ERROR'"])


@rule('log_val', 'outsider', 'c009')
def test_log_val_outsider_c009():
    result = invoke(['--log-level', 'zz-outsider'])
    expect_error(result, "Error: Invalid value for '--log-level': Invalid value 'zz-outsider'. Must be one of: 'DEBUG', 'INFO', 'ERROR'.")


@rule('log_val', 'guard', 'c010')
def test_guard_log_val_without_keyword_outsider_c010():
    result = invoke(['--log-level', 'zz-outsider'], plain=True)
    expect_ok(result, ["log_level='zz-outsider'"])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    (['--log-level', 'ERROR'], {}, {'log_level': 'INFO'}, {'log_level': 'INFO'}, ["log_level='ERROR'"]),
    (['--log-level', 'ERROR'], {}, {}, {}, ["log_level='ERROR'"]),
    ([], {}, {'log_level': 'ERROR'}, {}, ["log_level='ERROR'"]),
    ([], {}, {}, {}, ['log_level=None']),
    ([], {}, {}, {'log_level': 'INFO'}, ["log_level='INFO'"]),
    (['--log-level', 'INFO'], {}, {}, {}, ["log_level='INFO'"]),
    (['--log-level', 'DEBUG'], {}, {}, {}, ["log_level='DEBUG'"]),
    (['--log-level', 'ERROR'], {}, {'log_level': 'DEBUG'}, {'log_level': 'INFO'}, ["log_level='ERROR'"]),
    (['--log-level', 'DEBUG'], {}, {'log_level': 'INFO'}, {}, ["log_level='DEBUG'"]),
    (['--log-level', 'ERROR'], {}, {}, {'log_level': 'ERROR'}, ["log_level='ERROR'"]),
    ([], {}, {'log_level': 'INFO'}, {}, ["log_level='INFO'"]),
    (['--log-level', 'DEBUG'], {}, {'log_level': 'DEBUG'}, {'log_level': 'ERROR'}, ["log_level='DEBUG'"]),
    (['--log-level', 'DEBUG'], {}, {'log_level': 'ERROR'}, {}, ["log_level='DEBUG'"]),
    (['--log-level', 'INFO'], {}, {'log_level': 'ERROR'}, {}, ["log_level='INFO'"]),
    (['--log-level', 'DEBUG'], {}, {}, {'log_level': 'INFO'}, ["log_level='DEBUG'"]),
    ([], {}, {'log_level': 'DEBUG'}, {}, ["log_level='DEBUG'"]),
    ([], {}, {}, {'log_level': 'DEBUG'}, ["log_level='DEBUG'"]),
    (['--log-level', 'ERROR'], {}, {}, {'log_level': 'INFO'}, ["log_level='ERROR'"]),
    (['--log-level', 'ERROR'], {}, {'log_level': 'DEBUG'}, {}, ["log_level='ERROR'"]),
    ([], {}, {}, {'log_level': 'ERROR'}, ["log_level='ERROR'"]),
    (['--log-level', 'ERROR'], {}, {'log_level': 'INFO'}, {}, ["log_level='ERROR'"]),
    (['--log-level', 'ERROR'], {}, {'log_level': 'INFO'}, {'log_level': 'ERROR'}, ["log_level='ERROR'"]),
    (['--log-level', 'INFO'], {}, {'log_level': 'INFO'}, {}, ["log_level='INFO'"]),
    (['--log-level', 'DEBUG'], {}, {}, {'log_level': 'DEBUG'}, ["log_level='DEBUG'"]),
    (['--log-level', 'INFO'], {}, {'log_level': 'DEBUG'}, {}, ["log_level='INFO'"]),
    (['--log-level', 'DEBUG'], {}, {}, {'log_level': 'ERROR'}, ["log_level='DEBUG'"]),
    (['--log-level', 'ERROR'], {}, {}, {'log_level': 'DEBUG'}, ["log_level='ERROR'"]),
    (['--log-level', 'INFO'], {}, {}, {'log_level': 'ERROR'}, ["log_level='INFO'"]),
    (['--log-level', 'DEBUG'], {}, {'log_level': 'DEBUG'}, {'log_level': 'DEBUG'}, ["log_level='DEBUG'"]),
    (['--log-level', 'ERROR'], {}, {'log_level': 'ERROR'}, {'log_level': 'DEBUG'}, ["log_level='ERROR'"]),
    (['--log-level', 'INFO'], {}, {}, {'log_level': 'INFO'}, ["log_level='INFO'"]),
    ([], {}, {'log_level': 'INFO'}, {'log_level': 'INFO'}, ["log_level='INFO'"]),
    (['--log-level', 'INFO'], {}, {'log_level': 'ERROR'}, {'log_level': 'DEBUG'}, ["log_level='INFO'"]),
    (['--log-level', 'ERROR'], {}, {'log_level': 'ERROR'}, {}, ["log_level='ERROR'"]),
    ([], {}, {'log_level': 'ERROR'}, {'log_level': 'INFO'}, ["log_level='ERROR'"]),
    ([], {}, {'log_level': 'INFO'}, {'log_level': 'DEBUG'}, ["log_level='INFO'"]),
    ([], {}, {'log_level': 'INFO'}, {'log_level': 'ERROR'}, ["log_level='INFO'"]),
    (['--log-level', 'INFO'], {}, {}, {'log_level': 'DEBUG'}, ["log_level='INFO'"]),
    (['--log-level', 'DEBUG'], {}, {'log_level': 'DEBUG'}, {'log_level': 'INFO'}, ["log_level='DEBUG'"]),
    (['--log-level', 'ERROR'], {}, {'log_level': 'DEBUG'}, {'log_level': 'ERROR'}, ["log_level='ERROR'"]),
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
