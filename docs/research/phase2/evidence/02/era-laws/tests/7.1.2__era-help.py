"""Era law probe era-help at click 7.1.2 (era 7).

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


ENVVARS = ('TOKEN',)


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.option('--verbose', is_flag=True, show_default=True, help='Verbose.', **_default(defaults, 'verbose', False))
    @click.option('--color', is_flag=True, show_default=True, help='Color.', **_default(defaults, 'color', True))
    @click.option('--sw/--no-sw', show_default=True, **_default(defaults, 'sw', True))
    @click.option('-n', '--name', show_default=True, help='The name.', **_default(defaults, 'name', 'x'))
    @click.option('--level', show_default=False, **_default(defaults, 'level', 'lo'))
    @click.option('--mode', **_default(defaults, 'mode', 'fast'))
    @click.option('--token', show_envvar=True, envvar='TOKEN', **_default(defaults, 'token', None))
    def cli(verbose, color, sw, name, level, mode, token):
        click.echo(f"verbose={verbose!r}")
        click.echo(f"color={color!r}")
        click.echo(f"sw={sw!r}")
        click.echo(f"name={name!r}")
        click.echo(f"level={level!r}")
        click.echo(f"mode={mode!r}")
        click.echo(f"token={token!r}")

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
    assert not any(out.startswith(('verbose=', 'color=', 'sw=', 'name=', 'level=', 'mode=', 'token=')) for out in result.output.splitlines())


@rule('help_names', 'help', 'h001')
def test_help_verbose_plain_h001():
    cli = make_cli()
    ctx = click.Context(cli)
    param = cli.params[0]
    assert param.get_help_record(ctx) == ('--verbose', 'Verbose.  [default: False]')


@rule('help_names', 'help-direct', 'h001')
def test_help_verbose_plain_h001_direct():
    ctx = click.Context(click.Command('cli'))
    assert click.Option(['--verbose'], is_flag=True, show_default=True, help='Verbose.', default=False).get_help_record(ctx) == ('--verbose', 'Verbose.  [default: False]')


@rule('help_names', 'help', 'h002')
def test_help_verbose_ctx_show_default_h002():
    cli = make_cli()
    ctx = click.Context(cli, show_default=True)
    param = cli.params[0]
    assert param.get_help_record(ctx) == ('--verbose', 'Verbose.  [default: False]')


@rule('help_names', 'help', 'h003')
def test_help_verbose_ctx_hide_default_h003():
    cli = make_cli()
    ctx = click.Context(cli, show_default=False)
    param = cli.params[0]
    assert param.get_help_record(ctx) == ('--verbose', 'Verbose.  [default: False]')


@rule('help_names', 'help', 'h004')
def test_help_color_plain_h004():
    cli = make_cli()
    ctx = click.Context(cli)
    param = cli.params[1]
    assert param.get_help_record(ctx) == ('--color', 'Color.  [default: True]')


@rule('help_names', 'help-direct', 'h004')
def test_help_color_plain_h004_direct():
    ctx = click.Context(click.Command('cli'))
    assert click.Option(['--color'], is_flag=True, show_default=True, help='Color.', default=True).get_help_record(ctx) == ('--color', 'Color.  [default: True]')


@rule('help_names', 'help', 'h005')
def test_help_color_ctx_show_default_h005():
    cli = make_cli()
    ctx = click.Context(cli, show_default=True)
    param = cli.params[1]
    assert param.get_help_record(ctx) == ('--color', 'Color.  [default: True]')


@rule('help_names', 'help', 'h006')
def test_help_color_ctx_hide_default_h006():
    cli = make_cli()
    ctx = click.Context(cli, show_default=False)
    param = cli.params[1]
    assert param.get_help_record(ctx) == ('--color', 'Color.  [default: True]')


@rule('help_names', 'help', 'h007')
def test_help_sw_plain_h007():
    cli = make_cli()
    ctx = click.Context(cli)
    param = cli.params[2]
    assert param.get_help_record(ctx) == ('--sw / --no-sw', '[default: True]')


@rule('help_names', 'help-direct', 'h007')
def test_help_sw_plain_h007_direct():
    ctx = click.Context(click.Command('cli'))
    assert click.Option(['--sw/--no-sw'], show_default=True, default=True).get_help_record(ctx) == ('--sw / --no-sw', '[default: True]')


@rule('help_names', 'help', 'h008')
def test_help_sw_ctx_show_default_h008():
    cli = make_cli()
    ctx = click.Context(cli, show_default=True)
    param = cli.params[2]
    assert param.get_help_record(ctx) == ('--sw / --no-sw', '[default: True]')


@rule('help_names', 'help', 'h009')
def test_help_sw_ctx_hide_default_h009():
    cli = make_cli()
    ctx = click.Context(cli, show_default=False)
    param = cli.params[2]
    assert param.get_help_record(ctx) == ('--sw / --no-sw', '[default: True]')


@rule('help_names', 'help', 'h010')
def test_help_name_plain_h010():
    cli = make_cli()
    ctx = click.Context(cli)
    param = cli.params[3]
    assert param.get_help_record(ctx) == ('-n, --name TEXT', 'The name.  [default: x]')


@rule('help_names', 'help-direct', 'h010')
def test_help_name_plain_h010_direct():
    ctx = click.Context(click.Command('cli'))
    assert click.Option(['-n', '--name'], show_default=True, help='The name.', default='x').get_help_record(ctx) == ('-n, --name TEXT', 'The name.  [default: x]')


@rule('help_names', 'help', 'h011')
def test_help_name_ctx_show_default_h011():
    cli = make_cli()
    ctx = click.Context(cli, show_default=True)
    param = cli.params[3]
    assert param.get_help_record(ctx) == ('-n, --name TEXT', 'The name.  [default: x]')


@rule('help_names', 'help', 'h012')
def test_help_name_ctx_hide_default_h012():
    cli = make_cli()
    ctx = click.Context(cli, show_default=False)
    param = cli.params[3]
    assert param.get_help_record(ctx) == ('-n, --name TEXT', 'The name.  [default: x]')


@rule('help_names', 'help', 'h013')
def test_help_level_plain_h013():
    cli = make_cli()
    ctx = click.Context(cli)
    param = cli.params[4]
    assert param.get_help_record(ctx) == ('--level TEXT', '')


@rule('help_names', 'help-direct', 'h013')
def test_help_level_plain_h013_direct():
    ctx = click.Context(click.Command('cli'))
    assert click.Option(['--level'], show_default=False, default='lo').get_help_record(ctx) == ('--level TEXT', '')


@rule('help_names', 'help', 'h014')
def test_help_level_ctx_show_default_h014():
    cli = make_cli()
    ctx = click.Context(cli, show_default=True)
    param = cli.params[4]
    assert param.get_help_record(ctx) == ('--level TEXT', '[default: lo]')


@rule('help_names', 'help', 'h015')
def test_help_level_ctx_hide_default_h015():
    cli = make_cli()
    ctx = click.Context(cli, show_default=False)
    param = cli.params[4]
    assert param.get_help_record(ctx) == ('--level TEXT', '')


@rule('help_names', 'help', 'h016')
def test_help_mode_plain_h016():
    cli = make_cli()
    ctx = click.Context(cli)
    param = cli.params[5]
    assert param.get_help_record(ctx) == ('--mode TEXT', '')


@rule('help_names', 'help-direct', 'h016')
def test_help_mode_plain_h016_direct():
    ctx = click.Context(click.Command('cli'))
    assert click.Option(['--mode'], default='fast').get_help_record(ctx) == ('--mode TEXT', '')


@rule('help_names', 'help', 'h017')
def test_help_mode_ctx_show_default_h017():
    cli = make_cli()
    ctx = click.Context(cli, show_default=True)
    param = cli.params[5]
    assert param.get_help_record(ctx) == ('--mode TEXT', '[default: fast]')


@rule('help_names', 'help', 'h018')
def test_help_mode_ctx_hide_default_h018():
    cli = make_cli()
    ctx = click.Context(cli, show_default=False)
    param = cli.params[5]
    assert param.get_help_record(ctx) == ('--mode TEXT', '')


@rule('help_names', 'help', 'h019')
def test_help_token_plain_h019():
    cli = make_cli()
    ctx = click.Context(cli)
    param = cli.params[6]
    assert param.get_help_record(ctx) == ('--token TEXT', '[env var: TOKEN]')


@rule('help_names', 'help-direct', 'h019')
def test_help_token_plain_h019_direct():
    ctx = click.Context(click.Command('cli'))
    assert click.Option(['--token'], show_envvar=True, envvar='TOKEN').get_help_record(ctx) == ('--token TEXT', '[env var: TOKEN]')


@rule('help_names', 'help', 'h020')
def test_help_token_ctx_show_default_h020():
    cli = make_cli()
    ctx = click.Context(cli, show_default=True)
    param = cli.params[6]
    assert param.get_help_record(ctx) == ('--token TEXT', '[env var: TOKEN]')


@rule('help_names', 'help', 'h021')
def test_help_token_ctx_hide_default_h021():
    cli = make_cli()
    ctx = click.Context(cli, show_default=False)
    param = cli.params[6]
    assert param.get_help_record(ctx) == ('--token TEXT', '[env var: TOKEN]')


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    (['--verbose', '--sw', '--name', 'gamma'], {}, {'sw': True, 'mode': 'beta', 'name': 'delta'}, {'level': 'beta', 'sw': False}, ['verbose=True', 'color=True', 'sw=True', "name='gamma'", "level='beta'", "mode='beta'", 'token=None']),
    (['--token', 'alpha', '--color', '--verbose', '--mode', 'alpha', '--level', 'gamma'], {}, {'token': 'gamma', 'name': 'beta'}, {'color': False, 'level': 'gamma'}, ['verbose=True', 'color=True', 'sw=True', "name='beta'", "level='gamma'", "mode='alpha'", "token='alpha'"]),
    (['--level', 'beta', '--color', '--mode', 'alpha', '--verbose'], {}, {'verbose': True}, {'token': 'alpha', 'mode': 'gamma'}, ['verbose=True', 'color=False', 'sw=True', "name='x'", "level='beta'", "mode='alpha'", "token='alpha'"]),
    (['--no-sw', '--verbose', '--name', 'alpha'], {}, {'mode': 'alpha', 'verbose': True, 'name': 'gamma'}, {'mode': 'beta', 'sw': False}, ['verbose=True', 'color=True', 'sw=False', "name='alpha'", "level='lo'", "mode='alpha'", 'token=None']),
    (['--color', '--sw'], {}, {'level': 'beta', 'token': 'delta', 'sw': True}, {'name': 'delta', 'level': 'alpha', 'color': True}, ['verbose=False', 'color=False', 'sw=True', "name='delta'", "level='beta'", "mode='fast'", "token='delta'"]),
    (['--name', 'alpha'], {}, {'verbose': True, 'token': 'gamma'}, {'level': 'beta', 'token': 'delta'}, ['verbose=True', 'color=True', 'sw=True', "name='alpha'", "level='beta'", "mode='fast'", "token='gamma'"]),
    (['--level', 'beta', '--name', 'beta', '--sw'], {}, {'level': 'delta', 'token': 'gamma'}, {'verbose': True}, ['verbose=True', 'color=True', 'sw=True', "name='beta'", "level='beta'", "mode='fast'", "token='gamma'"]),
    (['--color', '--mode', 'beta'], {}, {'level': 'alpha', 'sw': False, 'name': 'beta'}, {'level': 'gamma', 'sw': True}, ['verbose=False', 'color=False', 'sw=False', "name='beta'", "level='alpha'", "mode='beta'", 'token=None']),
    (['--color', '--verbose', '--name', 'beta'], {}, {'mode': 'delta', 'verbose': True, 'name': 'delta', 'level': 'alpha'}, {'verbose': False}, ['verbose=True', 'color=False', 'sw=True', "name='beta'", "level='alpha'", "mode='delta'", 'token=None']),
    (['--level', 'alpha', '--sw'], {'TOKEN': 'alpha'}, {}, {'verbose': True}, ['verbose=True', 'color=True', 'sw=True', "name='x'", "level='alpha'", "mode='fast'", "token='alpha'"]),
    (['--verbose', '--level', 'beta'], {}, {'name': 'delta', 'mode': 'gamma'}, {'mode': 'delta'}, ['verbose=True', 'color=True', 'sw=True', "name='delta'", "level='beta'", "mode='gamma'", 'token=None']),
    (['--mode', 'alpha', '--level', 'gamma', '--verbose', '--token', 'delta'], {'TOKEN': 'gamma'}, {'color': True, 'verbose': False, 'name': 'alpha'}, {'sw': True, 'color': True, 'verbose': False}, ['verbose=True', 'color=True', 'sw=True', "name='alpha'", "level='gamma'", "mode='alpha'", "token='delta'"]),
    (['--color', '--name', 'gamma', '--mode', 'gamma'], {}, {'token': 'beta'}, {'sw': False}, ['verbose=False', 'color=False', 'sw=False', "name='gamma'", "level='lo'", "mode='gamma'", "token='beta'"]),
    (['--level', 'alpha', '--color', '--name', 'beta'], {'TOKEN': 'delta'}, {'color': False, 'sw': False}, {'verbose': True, 'color': True}, ['verbose=True', 'color=False', 'sw=False', "name='beta'", "level='alpha'", "mode='fast'", "token='delta'"]),
    (['--verbose', '--mode', 'gamma', '--color'], {}, {'name': 'delta'}, {'name': 'delta', 'token': 'gamma'}, ['verbose=True', 'color=False', 'sw=True', "name='delta'", "level='lo'", "mode='gamma'", "token='gamma'"]),
    (['--sw', '--color'], {'TOKEN': 'gamma'}, {'sw': True, 'color': True}, {'sw': False}, ['verbose=False', 'color=False', 'sw=True', "name='x'", "level='lo'", "mode='fast'", "token='gamma'"]),
    (['--color', '--token', 'delta', '--no-sw'], {'TOKEN': 'beta'}, {'color': False, 'level': 'delta', 'sw': False}, {'level': 'beta', 'name': 'beta'}, ['verbose=False', 'color=False', 'sw=False', "name='beta'", "level='delta'", "mode='fast'", "token='delta'"]),
    (['--name', 'beta', '--level', 'gamma', '--mode', 'delta', '--color'], {}, {'level': 'alpha', 'mode': 'beta', 'sw': True, 'verbose': True}, {'token': 'delta'}, ['verbose=True', 'color=False', 'sw=True', "name='beta'", "level='gamma'", "mode='delta'", "token='delta'"]),
    (['--sw', '--verbose'], {}, {}, {'verbose': False}, ['verbose=True', 'color=True', 'sw=True', "name='x'", "level='lo'", "mode='fast'", 'token=None']),
    (['--level', 'gamma'], {}, {'color': True, 'name': 'gamma'}, {'token': 'beta', 'name': 'alpha', 'mode': 'beta'}, ['verbose=False', 'color=True', 'sw=True', "name='gamma'", "level='gamma'", "mode='beta'", "token='beta'"]),
    (['--color', '--name', 'alpha', '--sw', '--token', 'alpha'], {'TOKEN': 'alpha'}, {'verbose': False}, {'level': 'gamma', 'color': False}, ['verbose=False', 'color=True', 'sw=True', "name='alpha'", "level='gamma'", "mode='fast'", "token='alpha'"]),
    (['--mode', 'alpha', '--color'], {}, {'verbose': True}, {'sw': False}, ['verbose=True', 'color=False', 'sw=False', "name='x'", "level='lo'", "mode='alpha'", 'token=None']),
    (['--verbose'], {}, {'verbose': True, 'sw': False, 'mode': 'beta'}, {'level': 'gamma', 'color': True, 'mode': 'beta'}, ['verbose=True', 'color=True', 'sw=False', "name='x'", "level='gamma'", "mode='beta'", 'token=None']),
    (['--verbose', '--sw', '--level', 'beta'], {'TOKEN': 'alpha'}, {}, {}, ['verbose=True', 'color=True', 'sw=True', "name='x'", "level='beta'", "mode='fast'", "token='alpha'"]),
    (['--sw', '--level', 'gamma', '--verbose'], {}, {}, {'name': 'beta', 'token': 'beta', 'color': False}, ['verbose=True', 'color=False', 'sw=True', "name='beta'", "level='gamma'", "mode='fast'", "token='beta'"]),
    (['--color', '--sw', '--mode', 'gamma', '--name', 'gamma', '--verbose'], {'TOKEN': 'gamma'}, {'name': 'alpha'}, {'color': False, 'level': 'gamma', 'mode': 'alpha'}, ['verbose=True', 'color=True', 'sw=True', "name='gamma'", "level='gamma'", "mode='gamma'", "token='gamma'"]),
    (['--level', 'beta', '--token', 'gamma', '--name', 'delta', '--verbose'], {}, {'verbose': False}, {'verbose': True}, ['verbose=False', 'color=True', 'sw=True', "name='delta'", "level='beta'", "mode='fast'", "token='gamma'"]),
    (['--token', 'alpha', '--sw'], {}, {'color': False, 'level': 'beta', 'sw': True}, {'name': 'gamma', 'token': 'alpha', 'color': True, 'mode': 'alpha', 'sw': False}, ['verbose=False', 'color=False', 'sw=True', "name='gamma'", "level='beta'", "mode='alpha'", "token='alpha'"]),
    (['--mode', 'gamma', '--verbose', '--level', 'gamma'], {}, {'mode': 'delta', 'name': 'gamma', 'level': 'beta', 'color': False}, {'mode': 'alpha', 'verbose': True, 'token': 'alpha', 'level': 'gamma'}, ['verbose=False', 'color=False', 'sw=True', "name='gamma'", "level='gamma'", "mode='gamma'", "token='alpha'"]),
    (['--name', 'beta', '--color', '--token', 'beta', '--mode', 'beta'], {}, {'sw': True, 'verbose': False}, {'level': 'beta'}, ['verbose=False', 'color=False', 'sw=True', "name='beta'", "level='beta'", "mode='beta'", "token='beta'"]),
    (['--color', '--token', 'delta', '--verbose'], {}, {'sw': False, 'name': 'alpha', 'verbose': True, 'level': 'delta'}, {'color': True, 'name': 'delta', 'verbose': False}, ['verbose=True', 'color=False', 'sw=False', "name='alpha'", "level='delta'", "mode='fast'", "token='delta'"]),
    (['--mode', 'delta', '--token', 'delta', '--sw', '--name', 'gamma', '--verbose'], {}, {'level': 'delta'}, {'token': 'delta'}, ['verbose=True', 'color=True', 'sw=True', "name='gamma'", "level='delta'", "mode='delta'", "token='delta'"]),
    (['--name', 'delta', '--mode', 'alpha', '--level', 'beta'], {}, {'mode': 'delta'}, {'mode': 'alpha', 'verbose': True}, ['verbose=True', 'color=True', 'sw=True', "name='delta'", "level='beta'", "mode='alpha'", 'token=None']),
    (['--level', 'gamma', '--mode', 'alpha', '--color', '--token', 'delta', '--sw'], {}, {'verbose': False, 'sw': False}, {}, ['verbose=False', 'color=False', 'sw=True', "name='x'", "level='gamma'", "mode='alpha'", "token='delta'"]),
    (['--color', '--name', 'beta'], {'TOKEN': 'gamma'}, {'name': 'beta', 'verbose': False}, {'sw': True, 'mode': 'beta', 'verbose': False, 'level': 'alpha'}, ['verbose=False', 'color=False', 'sw=True', "name='beta'", "level='alpha'", "mode='beta'", "token='gamma'"]),
    (['--verbose', '--name', 'alpha', '--level', 'beta', '--token', 'beta', '--mode', 'alpha'], {}, {'token': 'gamma'}, {}, ['verbose=True', 'color=True', 'sw=True', "name='alpha'", "level='beta'", "mode='alpha'", "token='beta'"]),
    (['--level', 'gamma', '--mode', 'delta'], {}, {'token': 'delta', 'mode': 'delta'}, {'token': 'delta', 'name': 'alpha'}, ['verbose=False', 'color=True', 'sw=True', "name='alpha'", "level='gamma'", "mode='delta'", "token='delta'"]),
    (['--verbose', '--name', 'delta', '--color', '--mode', 'delta', '--level', 'delta'], {}, {'mode': 'gamma', 'sw': True, 'level': 'beta'}, {'color': True}, ['verbose=True', 'color=False', 'sw=True', "name='delta'", "level='delta'", "mode='delta'", 'token=None']),
    (['--color', '--name', 'beta', '--level', 'delta', '--token', 'delta', '--verbose', '--mode', 'delta', '--sw'], {}, {'name': 'delta', 'mode': 'beta'}, {'color': False, 'sw': False}, ['verbose=True', 'color=True', 'sw=True', "name='beta'", "level='delta'", "mode='delta'", "token='delta'"]),
    (['--level', 'delta', '--token', 'delta'], {}, {'name': 'gamma', 'level': 'gamma', 'token': 'beta'}, {'sw': True, 'name': 'beta', 'color': True}, ['verbose=False', 'color=True', 'sw=True', "name='gamma'", "level='delta'", "mode='fast'", "token='delta'"]),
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
