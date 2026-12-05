"""Feature tests for trim-whitespace, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ('APP_MODE',)


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.option('--mode', type=click.Choice(['red', 'green', 'blue'], **({} if plain else {'trim_whitespace': True})), envvar='APP_MODE', **_default(defaults, 'mode', None))
    @click.option('--name', **_default(defaults, 'name', None))
    def cli(mode, name):
        click.echo(f"mode={mode!r}")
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
    assert not any(out.startswith(('mode=', 'name=')) for out in result.output.splitlines())


@rule('mode_src', 'single-source', 'c001')
@rule('mode_choice', 'member', 'c001')
def test_mode_src_cli_only_c001():
    result = invoke(['--mode', 'red'])
    expect_ok(result, ["mode='red'", 'name=None'])


@rule('mode_src', 'single-source', 'c002')
def test_mode_src_env_only_c002():
    result = invoke([], env={'APP_MODE': 'green'})
    expect_ok(result, ["mode='green'", 'name=None'])


@rule('mode_src', 'single-source', 'c003')
def test_mode_src_config_only_c003():
    result = invoke([], default_map={'mode': 'blue'})
    expect_ok(result, ["mode='blue'", 'name=None'])


@rule('mode_src', 'single-source', 'c004')
def test_mode_src_default_only_c004():
    result = invoke([], defaults={'mode': 'red'})
    expect_ok(result, ["mode='red'", 'name=None'])


@rule('mode_src', 'source-pair', 'c005')
def test_mode_src_cli_and_env_c005():
    result = invoke(['--mode', 'red'], env={'APP_MODE': 'green'})
    expect_ok(result, ["mode='red'", 'name=None'])


@rule('mode_src', 'source-pair', 'c006')
def test_mode_src_cli_and_config_c006():
    result = invoke(['--mode', 'red'], default_map={'mode': 'blue'})
    expect_ok(result, ["mode='red'", 'name=None'])


@rule('mode_src', 'source-pair', 'c007')
def test_mode_src_cli_and_default_c007():
    result = invoke(['--mode', 'red'], defaults={'mode': 'red'})
    expect_ok(result, ["mode='red'", 'name=None'])


@rule('mode_src', 'source-pair', 'c008')
def test_mode_src_env_and_config_c008():
    result = invoke([], env={'APP_MODE': 'green'}, default_map={'mode': 'blue'})
    expect_ok(result, ["mode='green'", 'name=None'])


@rule('mode_src', 'source-pair', 'c009')
def test_mode_src_env_and_default_c009():
    result = invoke([], env={'APP_MODE': 'green'}, defaults={'mode': 'red'})
    expect_ok(result, ["mode='green'", 'name=None'])


@rule('mode_src', 'source-pair', 'c010')
def test_mode_src_config_and_default_c010():
    result = invoke([], default_map={'mode': 'blue'}, defaults={'mode': 'red'})
    expect_ok(result, ["mode='blue'", 'name=None'])


@rule('mode_strip', 'padded', 'c011')
def test_mode_strip_padded_c011():
    result = invoke(['--mode', '  padded  '])
    expect_error(result, "Error: Invalid value for '--mode': '  padded  ' is not one of 'red', 'green', 'blue'.")


@rule('mode_strip', 'padded-member', 'c012')
def test_mode_strip_padded_red_c012():
    result = invoke(['--mode', '  red  '])
    expect_ok(result, ["mode='red'", 'name=None'])


@rule('mode_choice', 'member', 'c013')
def test_mode_choice_member_green_c013():
    result = invoke(['--mode', 'green'])
    expect_ok(result, ["mode='green'", 'name=None'])


@rule('mode_choice', 'member', 'c014')
def test_mode_choice_member_blue_c014():
    result = invoke(['--mode', 'blue'])
    expect_ok(result, ["mode='blue'", 'name=None'])


@rule('mode_choice', 'outsider', 'c015')
def test_mode_choice_outsider_c015():
    result = invoke(['--mode', 'zz-outsider'])
    expect_error(result, "Error: Invalid value for '--mode': 'zz-outsider' is not one of 'red', 'green', 'blue'.")


@rule('mode_strip', 'guard', 'c016')
def test_guard_mode_strip_without_keyword_padded_c016():
    result = invoke(['--mode', '  padded  '], plain=True)
    expect_error(result, "Error: Invalid value for '--mode': '  padded  ' is not one of 'red', 'green', 'blue'.")


@rule('mode_choice', 'guard', 'c017')
def test_guard_mode_choice_without_keyword_outsider_c017():
    result = invoke(['--mode', 'zz-outsider'], plain=True)
    expect_error(result, "Error: Invalid value for '--mode': 'zz-outsider' is not one of 'red', 'green', 'blue'.")


@rule('mode_strip', 'guard', 'c018')
def test_guard_mode_strip_without_keyword_padded_red_c018():
    result = invoke(['--mode', '  red  '], plain=True)
    expect_error(result, "Error: Invalid value for '--mode': '  red  ' is not one of 'red', 'green', 'blue'.")


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {'APP_MODE': 'red'}, {}, {'mode': 'green'}, ["mode='red'", 'name=None']),
    ([], {}, {'mode': 'blue'}, {'name': 'delta'}, ["mode='blue'", "name='delta'"]),
    (['--name', 'gamma'], {}, {}, {'name': 'gamma', 'mode': 'green'}, ["mode='green'", "name='gamma'"]),
    (['--mode', 'red', '--name', 'delta'], {}, {'mode': 'blue', 'name': 'delta'}, {}, ["mode='red'", "name='delta'"]),
    ([], {}, {'name': 'alpha'}, {'mode': 'blue'}, ["mode='blue'", "name='alpha'"]),
    ([], {}, {'name': 'delta'}, {}, ['mode=None', "name='delta'"]),
    (['--name', 'gamma'], {}, {'mode': 'blue', 'name': 'delta'}, {'mode': 'blue'}, ["mode='blue'", "name='gamma'"]),
    (['--mode', 'green'], {}, {}, {'mode': 'blue'}, ["mode='green'", 'name=None']),
    (['--mode', 'blue'], {}, {}, {}, ["mode='blue'", 'name=None']),
    ([], {}, {'name': 'gamma'}, {}, ['mode=None', "name='gamma'"]),
    (['--name', 'delta'], {}, {}, {}, ['mode=None', "name='delta'"]),
    ([], {}, {'mode': 'blue', 'name': 'delta'}, {}, ["mode='blue'", "name='delta'"]),
    (['--mode', 'blue'], {}, {}, {'name': 'gamma', 'mode': 'green'}, ["mode='blue'", "name='gamma'"]),
    (['--name', 'beta'], {}, {}, {'name': 'beta'}, ['mode=None', "name='beta'"]),
    (['--name', 'gamma', '--mode', 'blue'], {'APP_MODE': 'blue'}, {}, {}, ["mode='blue'", "name='gamma'"]),
    ([], {}, {'name': 'delta'}, {'mode': 'green', 'name': 'alpha'}, ["mode='green'", "name='delta'"]),
    (['--mode', 'red'], {}, {'mode': 'green'}, {}, ["mode='red'", 'name=None']),
    ([], {}, {}, {}, ['mode=None', 'name=None']),
    (['--name', 'gamma'], {'APP_MODE': 'blue'}, {}, {'mode': 'red'}, ["mode='blue'", "name='gamma'"]),
    (['--name', 'beta', '--mode', 'blue'], {'APP_MODE': 'red'}, {}, {}, ["mode='blue'", "name='beta'"]),
    (['--mode', 'green'], {}, {}, {}, ["mode='green'", 'name=None']),
    ([], {}, {}, {'mode': 'blue'}, ["mode='blue'", 'name=None']),
    (['--name', 'gamma'], {}, {}, {'name': 'gamma'}, ['mode=None', "name='gamma'"]),
    (['--name', 'alpha'], {'APP_MODE': 'blue'}, {}, {}, ["mode='blue'", "name='alpha'"]),
    (['--name', 'delta'], {'APP_MODE': 'green'}, {}, {}, ["mode='green'", "name='delta'"]),
    (['--mode', 'red'], {}, {'name': 'beta'}, {'name': 'gamma'}, ["mode='red'", "name='beta'"]),
    (['--name', 'delta'], {'APP_MODE': 'blue'}, {}, {}, ["mode='blue'", "name='delta'"]),
    (['--mode', 'blue'], {}, {}, {'name': 'beta'}, ["mode='blue'", "name='beta'"]),
    (['--name', 'beta'], {}, {}, {'mode': 'blue'}, ["mode='blue'", "name='beta'"]),
    (['--name', 'delta'], {}, {'mode': 'red', 'name': 'gamma'}, {}, ["mode='red'", "name='delta'"]),
    ([], {}, {}, {'name': 'delta', 'mode': 'blue'}, ["mode='blue'", "name='delta'"]),
    (['--name', 'gamma', '--mode', 'red'], {}, {'mode': 'red'}, {}, ["mode='red'", "name='gamma'"]),
    ([], {'APP_MODE': 'red'}, {'name': 'delta'}, {'mode': 'blue'}, ["mode='red'", "name='delta'"]),
    (['--mode', 'blue'], {}, {'mode': 'blue'}, {'mode': 'green', 'name': 'alpha'}, ["mode='blue'", "name='alpha'"]),
    (['--mode', 'blue'], {}, {}, {'mode': 'blue'}, ["mode='blue'", 'name=None']),
    (['--mode', 'blue', '--name', 'beta'], {}, {}, {'mode': 'blue', 'name': 'delta'}, ["mode='blue'", "name='beta'"]),
    (['--name', 'beta', '--mode', 'blue'], {'APP_MODE': 'blue'}, {'mode': 'green'}, {'mode': 'green'}, ["mode='blue'", "name='beta'"]),
    ([], {}, {}, {'name': 'delta'}, ['mode=None', "name='delta'"]),
    (['--mode', 'blue', '--name', 'alpha'], {}, {}, {'mode': 'blue', 'name': 'beta'}, ["mode='blue'", "name='alpha'"]),
    (['--mode', 'blue'], {}, {}, {'mode': 'red'}, ["mode='blue'", 'name=None']),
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
