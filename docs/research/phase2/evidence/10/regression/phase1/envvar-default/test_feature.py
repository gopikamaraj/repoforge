"""Feature tests for envvar-default, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ('APP_COLOR', 'APP_PAGER', 'APP_FAST')


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.option('--color', is_flag=True, flag_value='always', help='Colour output.', envvar='APP_COLOR', **_default(defaults, 'color', None), **({} if plain else {'envvar_default': True}))
    @click.option('--pager', is_flag=True, envvar='APP_PAGER', **_default(defaults, 'pager', None), **({} if plain else {'envvar_default': True}))
    @click.option('--fast', is_flag=True, help='Go fast.', envvar='APP_FAST', **_default(defaults, 'fast', None))
    def cli(color, pager, fast):
        click.echo(f"color={color!r}")
        click.echo(f"pager={pager!r}")
        click.echo(f"fast={fast!r}")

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
    assert not any(out.startswith(('color=', 'pager=', 'fast=')) for out in result.output.splitlines())


@rule('color_src', 'single-source', 'c001')
@rule('color_act', 'activation', 'c001')
def test_color_src_cli_only_c001():
    result = invoke(['--color'])
    expect_ok(result, ["color='always'", 'pager=False', 'fast=False'])


@rule('color_src', 'single-source', 'c002')
def test_color_src_config_only_c002():
    result = invoke([], default_map={'color': False})
    expect_ok(result, ["color='False'", 'pager=False', 'fast=False'])


@rule('color_src', 'single-source', 'c003')
@rule('color_act', 'activation-env', 'c003')
def test_color_src_env_only_c003():
    result = invoke([], env={'APP_COLOR': '1'})
    expect_ok(result, ["color='always'", 'pager=False', 'fast=False'])


@rule('color_src', 'single-source', 'c004')
@rule('color_act', 'activation', 'c004')
@rule('pager_src', 'single-source', 'c004')
@rule('pager_act', 'activation', 'c004')
@rule('fast_src', 'single-source', 'c004')
def test_color_src_default_only_c004():
    result = invoke([])
    expect_ok(result, ['color=None', 'pager=False', 'fast=False'])


@rule('color_src', 'source-pair', 'c005')
def test_color_src_cli_and_config_c005():
    result = invoke(['--color'], default_map={'color': False})
    expect_ok(result, ["color='always'", 'pager=False', 'fast=False'])


@rule('color_src', 'source-pair', 'c006')
def test_color_src_cli_and_env_c006():
    result = invoke(['--color'], env={'APP_COLOR': '1'})
    expect_ok(result, ["color='always'", 'pager=False', 'fast=False'])


@rule('color_src', 'source-pair', 'c007')
def test_color_src_config_and_env_c007():
    result = invoke([], env={'APP_COLOR': '1'}, default_map={'color': False})
    expect_ok(result, ["color='False'", 'pager=False', 'fast=False'])


@rule('color_act', 'activation-env', 'c008')
def test_color_act_env_falsy_c008():
    result = invoke([], env={'APP_COLOR': '0'})
    expect_ok(result, ["color='always'", 'pager=False', 'fast=False'])


@rule('color_act', 'activation-env', 'c009')
def test_color_act_env_word_c009():
    result = invoke([], env={'APP_COLOR': 'yes'})
    expect_ok(result, ["color='always'", 'pager=False', 'fast=False'])


@rule('pager_src', 'single-source', 'c010')
@rule('pager_act', 'activation', 'c010')
def test_pager_src_cli_only_c010():
    result = invoke(['--pager'])
    expect_ok(result, ['color=None', 'pager=True', 'fast=False'])


@rule('pager_src', 'single-source', 'c011')
def test_pager_src_config_only_c011():
    result = invoke([], default_map={'pager': False})
    expect_ok(result, ['color=None', 'pager=False', 'fast=False'])


@rule('pager_src', 'single-source', 'c012')
@rule('pager_act', 'activation-env', 'c012')
def test_pager_src_env_only_c012():
    result = invoke([], env={'APP_PAGER': '1'})
    expect_ok(result, ['color=None', 'pager=True', 'fast=False'])


@rule('pager_src', 'source-pair', 'c013')
def test_pager_src_cli_and_config_c013():
    result = invoke(['--pager'], default_map={'pager': False})
    expect_ok(result, ['color=None', 'pager=True', 'fast=False'])


@rule('pager_src', 'source-pair', 'c014')
def test_pager_src_cli_and_env_c014():
    result = invoke(['--pager'], env={'APP_PAGER': '1'})
    expect_ok(result, ['color=None', 'pager=True', 'fast=False'])


@rule('pager_src', 'source-pair', 'c015')
def test_pager_src_config_and_env_c015():
    result = invoke([], env={'APP_PAGER': '1'}, default_map={'pager': False})
    expect_ok(result, ['color=None', 'pager=False', 'fast=False'])


@rule('pager_act', 'activation-env', 'c016')
def test_pager_act_env_falsy_c016():
    result = invoke([], env={'APP_PAGER': '0'})
    expect_ok(result, ['color=None', 'pager=True', 'fast=False'])


@rule('pager_act', 'activation-env', 'c017')
def test_pager_act_env_word_c017():
    result = invoke([], env={'APP_PAGER': 'yes'})
    expect_ok(result, ['color=None', 'pager=True', 'fast=False'])


@rule('fast_src', 'single-source', 'c018')
def test_fast_src_cli_only_c018():
    result = invoke(['--fast'])
    expect_ok(result, ['color=None', 'pager=False', 'fast=True'])


@rule('fast_src', 'single-source', 'c019')
def test_fast_src_env_only_c019():
    result = invoke([], env={'APP_FAST': '0'})
    expect_ok(result, ['color=None', 'pager=False', 'fast=False'])


@rule('fast_src', 'single-source', 'c020')
def test_fast_src_config_only_c020():
    result = invoke([], default_map={'fast': True})
    expect_ok(result, ['color=None', 'pager=False', 'fast=True'])


@rule('fast_src', 'source-pair', 'c021')
def test_fast_src_cli_and_env_c021():
    result = invoke(['--fast'], env={'APP_FAST': '0'})
    expect_ok(result, ['color=None', 'pager=False', 'fast=True'])


@rule('fast_src', 'source-pair', 'c022')
def test_fast_src_cli_and_config_c022():
    result = invoke(['--fast'], default_map={'fast': True})
    expect_ok(result, ['color=None', 'pager=False', 'fast=True'])


@rule('fast_src', 'source-pair', 'c023')
def test_fast_src_env_and_config_c023():
    result = invoke([], env={'APP_FAST': '0'}, default_map={'fast': True})
    expect_ok(result, ['color=None', 'pager=False', 'fast=False'])


@rule('help_names', 'help', 'h001')
def test_help_color_plain_h001():
    cli = make_cli()
    ctx = click.Context(cli)
    param = cli.params[0]
    assert param.get_help_record(ctx) == ('--color', 'Colour output.  [default from APP_COLOR]')


@rule('help_names', 'help-direct', 'h001')
def test_help_color_plain_h001_direct():
    ctx = click.Context(click.Command('cli'))
    assert click.Option(['--color'], is_flag=True, flag_value='always', help='Colour output.', envvar='APP_COLOR', envvar_default=True).get_help_record(ctx) == ('--color', 'Colour output.  [default from APP_COLOR]')


@rule('help_names', 'help', 'h002')
def test_help_pager_plain_h002():
    cli = make_cli()
    ctx = click.Context(cli)
    param = cli.params[1]
    assert param.get_help_record(ctx) == ('--pager', '[default from APP_PAGER]')


@rule('help_names', 'help-direct', 'h002')
def test_help_pager_plain_h002_direct():
    ctx = click.Context(click.Command('cli'))
    assert click.Option(['--pager'], is_flag=True, envvar='APP_PAGER', envvar_default=True).get_help_record(ctx) == ('--pager', '[default from APP_PAGER]')


@rule('help_names', 'help', 'h003')
def test_help_fast_plain_h003():
    cli = make_cli()
    ctx = click.Context(cli)
    param = cli.params[2]
    assert param.get_help_record(ctx) == ('--fast', 'Go fast.')


@rule('help_names', 'help-direct', 'h003')
def test_help_fast_plain_h003_direct():
    ctx = click.Context(click.Command('cli'))
    assert click.Option(['--fast'], is_flag=True, help='Go fast.', envvar='APP_FAST').get_help_record(ctx) == ('--fast', 'Go fast.')


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {'APP_PAGER': '1'}, {}, {'color': False}, ["color='False'", 'pager=True', 'fast=False']),
    ([], {'APP_COLOR': 'true'}, {}, {'pager': False, 'fast': False}, ["color='always'", 'pager=False', 'fast=False']),
    (['--color', '--fast'], {'APP_FAST': '0'}, {'color': True}, {}, ["color='always'", 'pager=False', 'fast=True']),
    (['--pager', '--fast'], {'APP_FAST': 'no'}, {'pager': False}, {}, ['color=None', 'pager=True', 'fast=True']),
    (['--fast', '--pager'], {'APP_COLOR': 'no', 'APP_PAGER': '1'}, {'pager': False}, {'fast': True}, ["color='always'", 'pager=True', 'fast=True']),
    (['--fast'], {'APP_COLOR': 'true', 'APP_FAST': 'no'}, {}, {'fast': True}, ["color='always'", 'pager=False', 'fast=True']),
    ([], {}, {'pager': True}, {'color': False}, ["color='False'", 'pager=True', 'fast=False']),
    ([], {'APP_PAGER': 'no'}, {}, {'pager': False}, ['color=None', 'pager=True', 'fast=False']),
    (['--color', '--pager'], {}, {'pager': True}, {}, ["color='always'", 'pager=True', 'fast=False']),
    (['--pager', '--fast'], {'APP_PAGER': 'true', 'APP_FAST': 'true'}, {}, {'color': True}, ["color='always'", 'pager=True', 'fast=True']),
    ([], {'APP_COLOR': 'true'}, {'pager': False, 'color': True}, {'pager': True, 'color': False}, ["color='True'", 'pager=False', 'fast=False']),
    (['--pager'], {}, {'pager': True}, {'pager': True}, ['color=None', 'pager=True', 'fast=False']),
    (['--color', '--fast'], {}, {}, {'fast': True}, ["color='always'", 'pager=False', 'fast=True']),
    (['--pager'], {}, {'fast': False}, {'fast': False}, ['color=None', 'pager=True', 'fast=False']),
    (['--pager'], {}, {'fast': False}, {'pager': False}, ['color=None', 'pager=True', 'fast=False']),
    (['--color', '--pager'], {}, {}, {}, ["color='always'", 'pager=True', 'fast=False']),
    (['--color'], {}, {}, {}, ["color='always'", 'pager=False', 'fast=False']),
    (['--color'], {'APP_FAST': '0'}, {'fast': True}, {}, ["color='always'", 'pager=False', 'fast=False']),
    (['--fast', '--color'], {}, {}, {'pager': True}, ["color='always'", 'pager=True', 'fast=True']),
    (['--fast'], {'APP_COLOR': '1'}, {}, {'color': False}, ["color='always'", 'pager=False', 'fast=True']),
    (['--fast', '--color', '--pager'], {'APP_PAGER': '0'}, {'fast': False}, {'pager': True}, ["color='always'", 'pager=True', 'fast=True']),
    (['--pager'], {'APP_FAST': 'no', 'APP_PAGER': 'no'}, {'pager': False}, {}, ['color=None', 'pager=True', 'fast=False']),
    (['--fast'], {}, {}, {'pager': True}, ['color=None', 'pager=True', 'fast=True']),
    (['--pager', '--color', '--fast'], {}, {'pager': False, 'color': False}, {}, ["color='always'", 'pager=True', 'fast=True']),
    (['--pager'], {'APP_COLOR': 'true', 'APP_FAST': '0'}, {'color': True, 'fast': False}, {'color': True, 'fast': True}, ["color='True'", 'pager=True', 'fast=False']),
    (['--fast'], {}, {'pager': True, 'color': False}, {'pager': True}, ["color='False'", 'pager=True', 'fast=True']),
    (['--fast', '--color'], {'APP_PAGER': 'no'}, {}, {'fast': True, 'pager': True}, ["color='always'", 'pager=True', 'fast=True']),
    (['--color', '--fast'], {'APP_PAGER': 'no'}, {'color': False, 'fast': False, 'pager': False}, {'pager': True}, ["color='always'", 'pager=False', 'fast=True']),
    (['--fast', '--pager', '--color'], {}, {}, {}, ["color='always'", 'pager=True', 'fast=True']),
    (['--color', '--fast'], {'APP_COLOR': '1'}, {}, {'color': False}, ["color='always'", 'pager=False', 'fast=True']),
    (['--color'], {}, {'pager': False, 'fast': False}, {}, ["color='always'", 'pager=False', 'fast=False']),
    (['--color', '--pager'], {'APP_PAGER': 'true'}, {'pager': False}, {'fast': False}, ["color='always'", 'pager=True', 'fast=False']),
    ([], {}, {'color': True}, {'fast': True}, ["color='True'", 'pager=False', 'fast=True']),
    (['--fast', '--color'], {}, {}, {}, ["color='always'", 'pager=False', 'fast=True']),
    ([], {}, {'fast': True}, {}, ['color=None', 'pager=False', 'fast=True']),
    (['--fast', '--color'], {'APP_PAGER': '0'}, {'fast': False}, {'fast': True, 'color': True, 'pager': True}, ["color='always'", 'pager=True', 'fast=True']),
    (['--color'], {}, {}, {'fast': True}, ["color='always'", 'pager=False', 'fast=True']),
    ([], {'APP_COLOR': 'true', 'APP_PAGER': '0'}, {}, {'color': False}, ["color='always'", 'pager=True', 'fast=False']),
    (['--pager'], {'APP_COLOR': 'true'}, {'color': True}, {'color': True}, ["color='True'", 'pager=True', 'fast=False']),
    (['--fast', '--color'], {}, {'fast': True, 'pager': True}, {'pager': True}, ["color='always'", 'pager=True', 'fast=True']),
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
