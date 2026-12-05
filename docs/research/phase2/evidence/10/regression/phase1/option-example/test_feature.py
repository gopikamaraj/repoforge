"""Feature tests for option-example, generated from its IR by RepoForge (Phase 0).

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
    @click.option('-t', '--timeout', type=int, help='Seconds to wait.', show_default=True, **_default(defaults, 'timeout', 30), **({} if plain else {'example': '90'}))
    @click.option('--user', **_default(defaults, 'user', None), **({} if plain else {'example': 'alice'}))
    @click.option('--mode', type=click.Choice(['fast', 'slow']), help='Mode.', show_envvar=True, envvar='APP_MODE', **_default(defaults, 'mode', None), **({} if plain else {'example': 'fast'}))
    @click.option('--plain', help='No example.', **_default(defaults, 'plain', None))
    def cli(timeout, user, mode, plain):
        click.echo(f"timeout={timeout!r}")
        click.echo(f"user={user!r}")
        click.echo(f"mode={mode!r}")
        click.echo(f"plain={plain!r}")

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
    assert not any(out.startswith(('timeout=', 'user=', 'mode=', 'plain=')) for out in result.output.splitlines())


@rule('user_src', 'single-source', 'c001')
def test_user_src_cli_only_c001():
    result = invoke(['--user', 'alpha'])
    expect_ok(result, ['timeout=30', "user='alpha'", 'mode=None', 'plain=None'])


@rule('user_src', 'single-source', 'c002')
def test_user_src_config_only_c002():
    result = invoke([], default_map={'user': 'beta'})
    expect_ok(result, ['timeout=30', "user='beta'", 'mode=None', 'plain=None'])


@rule('user_src', 'single-source', 'c003')
def test_user_src_default_only_c003():
    result = invoke([], defaults={'user': 'gamma'})
    expect_ok(result, ['timeout=30', "user='gamma'", 'mode=None', 'plain=None'])


@rule('user_src', 'source-pair', 'c004')
def test_user_src_cli_and_config_c004():
    result = invoke(['--user', 'alpha'], default_map={'user': 'beta'})
    expect_ok(result, ['timeout=30', "user='alpha'", 'mode=None', 'plain=None'])


@rule('user_src', 'source-pair', 'c005')
def test_user_src_cli_and_default_c005():
    result = invoke(['--user', 'alpha'], defaults={'user': 'gamma'})
    expect_ok(result, ['timeout=30', "user='alpha'", 'mode=None', 'plain=None'])


@rule('user_src', 'source-pair', 'c006')
def test_user_src_config_and_default_c006():
    result = invoke([], default_map={'user': 'beta'}, defaults={'user': 'gamma'})
    expect_ok(result, ['timeout=30', "user='beta'", 'mode=None', 'plain=None'])


@rule('mode_src', 'single-source', 'c007')
@rule('mode_choice', 'member', 'c007')
def test_mode_src_cli_only_c007():
    result = invoke(['--mode', 'fast'])
    expect_ok(result, ['timeout=30', 'user=None', "mode='fast'", 'plain=None'])


@rule('mode_src', 'single-source', 'c008')
def test_mode_src_env_only_c008():
    result = invoke([], env={'APP_MODE': 'slow'})
    expect_ok(result, ['timeout=30', 'user=None', "mode='slow'", 'plain=None'])


@rule('mode_src', 'single-source', 'c009')
def test_mode_src_config_only_c009():
    result = invoke([], default_map={'mode': 'fast'})
    expect_ok(result, ['timeout=30', 'user=None', "mode='fast'", 'plain=None'])


@rule('mode_src', 'single-source', 'c010')
def test_mode_src_default_only_c010():
    result = invoke([], defaults={'mode': 'slow'})
    expect_ok(result, ['timeout=30', 'user=None', "mode='slow'", 'plain=None'])


@rule('mode_src', 'source-pair', 'c011')
def test_mode_src_cli_and_env_c011():
    result = invoke(['--mode', 'fast'], env={'APP_MODE': 'slow'})
    expect_ok(result, ['timeout=30', 'user=None', "mode='fast'", 'plain=None'])


@rule('mode_src', 'source-pair', 'c012')
def test_mode_src_cli_and_config_c012():
    result = invoke(['--mode', 'fast'], default_map={'mode': 'fast'})
    expect_ok(result, ['timeout=30', 'user=None', "mode='fast'", 'plain=None'])


@rule('mode_src', 'source-pair', 'c013')
def test_mode_src_cli_and_default_c013():
    result = invoke(['--mode', 'fast'], defaults={'mode': 'slow'})
    expect_ok(result, ['timeout=30', 'user=None', "mode='fast'", 'plain=None'])


@rule('mode_src', 'source-pair', 'c014')
def test_mode_src_env_and_config_c014():
    result = invoke([], env={'APP_MODE': 'slow'}, default_map={'mode': 'fast'})
    expect_ok(result, ['timeout=30', 'user=None', "mode='slow'", 'plain=None'])


@rule('mode_src', 'source-pair', 'c015')
def test_mode_src_env_and_default_c015():
    result = invoke([], env={'APP_MODE': 'slow'}, defaults={'mode': 'slow'})
    expect_ok(result, ['timeout=30', 'user=None', "mode='slow'", 'plain=None'])


@rule('mode_src', 'source-pair', 'c016')
def test_mode_src_config_and_default_c016():
    result = invoke([], default_map={'mode': 'fast'}, defaults={'mode': 'slow'})
    expect_ok(result, ['timeout=30', 'user=None', "mode='fast'", 'plain=None'])


@rule('plain_src', 'single-source', 'c017')
def test_plain_src_cli_only_c017():
    result = invoke(['--plain', 'alpha'])
    expect_ok(result, ['timeout=30', 'user=None', 'mode=None', "plain='alpha'"])


@rule('plain_src', 'single-source', 'c018')
def test_plain_src_config_only_c018():
    result = invoke([], default_map={'plain': 'beta'})
    expect_ok(result, ['timeout=30', 'user=None', 'mode=None', "plain='beta'"])


@rule('plain_src', 'single-source', 'c019')
def test_plain_src_default_only_c019():
    result = invoke([], defaults={'plain': 'gamma'})
    expect_ok(result, ['timeout=30', 'user=None', 'mode=None', "plain='gamma'"])


@rule('plain_src', 'source-pair', 'c020')
def test_plain_src_cli_and_config_c020():
    result = invoke(['--plain', 'alpha'], default_map={'plain': 'beta'})
    expect_ok(result, ['timeout=30', 'user=None', 'mode=None', "plain='alpha'"])


@rule('plain_src', 'source-pair', 'c021')
def test_plain_src_cli_and_default_c021():
    result = invoke(['--plain', 'alpha'], defaults={'plain': 'gamma'})
    expect_ok(result, ['timeout=30', 'user=None', 'mode=None', "plain='alpha'"])


@rule('plain_src', 'source-pair', 'c022')
def test_plain_src_config_and_default_c022():
    result = invoke([], default_map={'plain': 'beta'}, defaults={'plain': 'gamma'})
    expect_ok(result, ['timeout=30', 'user=None', 'mode=None', "plain='beta'"])


@rule('mode_choice', 'member', 'c023')
def test_mode_choice_member_slow_c023():
    result = invoke(['--mode', 'slow'])
    expect_ok(result, ['timeout=30', 'user=None', "mode='slow'", 'plain=None'])


@rule('mode_choice', 'outsider', 'c024')
def test_mode_choice_outsider_c024():
    result = invoke(['--mode', 'zz-outsider'])
    expect_error(result, "Error: Invalid value for '--mode' (env var: 'APP_MODE'): 'zz-outsider' is not one of 'fast', 'slow'.")


@rule('mode_choice', 'guard', 'c025')
def test_guard_mode_choice_without_keyword_outsider_c025():
    result = invoke(['--mode', 'zz-outsider'], plain=True)
    expect_error(result, "Error: Invalid value for '--mode' (env var: 'APP_MODE'): 'zz-outsider' is not one of 'fast', 'slow'.")


@rule('help_names', 'help', 'h001')
def test_help_timeout_plain_h001():
    cli = make_cli()
    ctx = click.Context(cli)
    param = cli.params[0]
    assert param.get_help_record(ctx) == ('-t, --timeout INTEGER', 'Seconds to wait.  [default: 30; e.g. 90]')


@rule('help_names', 'help-direct', 'h001')
def test_help_timeout_plain_h001_direct():
    ctx = click.Context(click.Command('cli'))
    assert click.Option(['-t', '--timeout'], type=int, help='Seconds to wait.', show_default=True, default=30, example='90').get_help_record(ctx) == ('-t, --timeout INTEGER', 'Seconds to wait.  [default: 30; e.g. 90]')


@rule('help_names', 'help', 'h002')
def test_help_timeout_ctx_show_default_h002():
    cli = make_cli()
    ctx = click.Context(cli, show_default=True)
    param = cli.params[0]
    assert param.get_help_record(ctx) == ('-t, --timeout INTEGER', 'Seconds to wait.  [default: 30; e.g. 90]')


@rule('help_names', 'help', 'h003')
def test_help_timeout_ctx_hide_default_h003():
    cli = make_cli()
    ctx = click.Context(cli, show_default=False)
    param = cli.params[0]
    assert param.get_help_record(ctx) == ('-t, --timeout INTEGER', 'Seconds to wait.  [default: 30; e.g. 90]')


@rule('help_names', 'help', 'h004')
def test_help_user_plain_h004():
    cli = make_cli()
    ctx = click.Context(cli)
    param = cli.params[1]
    assert param.get_help_record(ctx) == ('--user TEXT', '[e.g. alice]')


@rule('help_names', 'help-direct', 'h004')
def test_help_user_plain_h004_direct():
    ctx = click.Context(click.Command('cli'))
    assert click.Option(['--user'], example='alice').get_help_record(ctx) == ('--user TEXT', '[e.g. alice]')


@rule('help_names', 'help', 'h005')
def test_help_user_ctx_show_default_h005():
    cli = make_cli()
    ctx = click.Context(cli, show_default=True)
    param = cli.params[1]
    assert param.get_help_record(ctx) == ('--user TEXT', '[e.g. alice]')


@rule('help_names', 'help', 'h006')
def test_help_user_ctx_hide_default_h006():
    cli = make_cli()
    ctx = click.Context(cli, show_default=False)
    param = cli.params[1]
    assert param.get_help_record(ctx) == ('--user TEXT', '[e.g. alice]')


@rule('help_names', 'help', 'h007')
def test_help_mode_plain_h007():
    cli = make_cli()
    ctx = click.Context(cli)
    param = cli.params[2]
    assert param.get_help_record(ctx) == ('--mode [fast|slow]', 'Mode.  [env var: APP_MODE; e.g. fast]')


@rule('help_names', 'help-direct', 'h007')
def test_help_mode_plain_h007_direct():
    ctx = click.Context(click.Command('cli'))
    assert click.Option(['--mode'], type=click.Choice(['fast', 'slow']), help='Mode.', show_envvar=True, envvar='APP_MODE', example='fast').get_help_record(ctx) == ('--mode [fast|slow]', 'Mode.  [env var: APP_MODE; e.g. fast]')


@rule('help_names', 'help', 'h008')
def test_help_mode_ctx_show_default_h008():
    cli = make_cli()
    ctx = click.Context(cli, show_default=True)
    param = cli.params[2]
    assert param.get_help_record(ctx) == ('--mode [fast|slow]', 'Mode.  [env var: APP_MODE; e.g. fast]')


@rule('help_names', 'help', 'h009')
def test_help_mode_ctx_hide_default_h009():
    cli = make_cli()
    ctx = click.Context(cli, show_default=False)
    param = cli.params[2]
    assert param.get_help_record(ctx) == ('--mode [fast|slow]', 'Mode.  [env var: APP_MODE; e.g. fast]')


@rule('help_names', 'help', 'h010')
def test_help_plain_plain_h010():
    cli = make_cli()
    ctx = click.Context(cli)
    param = cli.params[3]
    assert param.get_help_record(ctx) == ('--plain TEXT', 'No example.')


@rule('help_names', 'help-direct', 'h010')
def test_help_plain_plain_h010_direct():
    ctx = click.Context(click.Command('cli'))
    assert click.Option(['--plain'], help='No example.').get_help_record(ctx) == ('--plain TEXT', 'No example.')


@rule('help_names', 'help', 'h011')
def test_help_plain_ctx_show_default_h011():
    cli = make_cli()
    ctx = click.Context(cli, show_default=True)
    param = cli.params[3]
    assert param.get_help_record(ctx) == ('--plain TEXT', 'No example.')


@rule('help_names', 'help', 'h012')
def test_help_plain_ctx_hide_default_h012():
    cli = make_cli()
    ctx = click.Context(cli, show_default=False)
    param = cli.params[3]
    assert param.get_help_record(ctx) == ('--plain TEXT', 'No example.')


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    (['--mode', 'slow'], {'APP_MODE': 'fast'}, {'user': 'gamma', 'plain': 'delta'}, {'plain': 'delta', 'mode': 'fast'}, ['timeout=30', "user='gamma'", "mode='slow'", "plain='delta'"]),
    (['--mode', 'fast'], {}, {'user': 'delta', 'mode': 'fast'}, {}, ['timeout=30', "user='delta'", "mode='fast'", 'plain=None']),
    (['--mode', 'fast', '--user', 'gamma', '--plain', 'delta'], {}, {}, {}, ['timeout=30', "user='gamma'", "mode='fast'", "plain='delta'"]),
    (['--plain', 'alpha'], {}, {'plain': 'gamma'}, {'plain': 'beta', 'user': 'alpha', 'mode': 'slow'}, ['timeout=30', "user='alpha'", "mode='slow'", "plain='alpha'"]),
    (['--mode', 'fast', '--plain', 'gamma'], {}, {'mode': 'slow'}, {'mode': 'fast'}, ['timeout=30', 'user=None', "mode='fast'", "plain='gamma'"]),
    (['--user', 'beta'], {}, {'user': 'gamma', 'plain': 'delta'}, {'user': 'beta'}, ['timeout=30', "user='beta'", 'mode=None', "plain='delta'"]),
    (['--user', 'alpha'], {}, {}, {'user': 'delta'}, ['timeout=30', "user='alpha'", 'mode=None', 'plain=None']),
    (['--user', 'alpha'], {}, {}, {}, ['timeout=30', "user='alpha'", 'mode=None', 'plain=None']),
    (['--user', 'delta'], {}, {'plain': 'alpha'}, {'user': 'delta'}, ['timeout=30', "user='delta'", 'mode=None', "plain='alpha'"]),
    (['--mode', 'slow'], {}, {'plain': 'alpha'}, {}, ['timeout=30', 'user=None', "mode='slow'", "plain='alpha'"]),
    (['--user', 'gamma'], {}, {'mode': 'slow', 'user': 'alpha'}, {}, ['timeout=30', "user='gamma'", "mode='slow'", 'plain=None']),
    (['--plain', 'delta'], {'APP_MODE': 'fast'}, {'plain': 'gamma'}, {'mode': 'fast'}, ['timeout=30', 'user=None', "mode='fast'", "plain='delta'"]),
    ([], {}, {'user': 'alpha'}, {}, ['timeout=30', "user='alpha'", 'mode=None', 'plain=None']),
    (['--plain', 'gamma'], {}, {'user': 'delta'}, {'mode': 'fast'}, ['timeout=30', "user='delta'", "mode='fast'", "plain='gamma'"]),
    (['--plain', 'delta'], {'APP_MODE': 'fast'}, {}, {}, ['timeout=30', 'user=None', "mode='fast'", "plain='delta'"]),
    ([], {}, {'user': 'delta'}, {}, ['timeout=30', "user='delta'", 'mode=None', 'plain=None']),
    ([], {'APP_MODE': 'slow'}, {'mode': 'slow', 'plain': 'alpha'}, {}, ['timeout=30', 'user=None', "mode='slow'", "plain='alpha'"]),
    (['--user', 'beta', '--mode', 'slow'], {}, {'mode': 'slow'}, {}, ['timeout=30', "user='beta'", "mode='slow'", 'plain=None']),
    ([], {}, {'plain': 'gamma'}, {}, ['timeout=30', 'user=None', 'mode=None', "plain='gamma'"]),
    (['--mode', 'fast'], {}, {}, {}, ['timeout=30', 'user=None', "mode='fast'", 'plain=None']),
    (['--plain', 'beta', '--user', 'alpha'], {'APP_MODE': 'slow'}, {}, {}, ['timeout=30', "user='alpha'", "mode='slow'", "plain='beta'"]),
    (['--user', 'delta', '--plain', 'gamma'], {}, {'user': 'beta'}, {'plain': 'alpha'}, ['timeout=30', "user='delta'", 'mode=None', "plain='gamma'"]),
    (['--user', 'delta'], {'APP_MODE': 'slow'}, {}, {'plain': 'beta'}, ['timeout=30', "user='delta'", "mode='slow'", "plain='beta'"]),
    (['--user', 'beta'], {'APP_MODE': 'slow'}, {}, {'plain': 'beta', 'mode': 'fast'}, ['timeout=30', "user='beta'", "mode='slow'", "plain='beta'"]),
    (['--plain', 'beta'], {}, {'mode': 'fast'}, {'user': 'delta'}, ['timeout=30', "user='delta'", "mode='fast'", "plain='beta'"]),
    (['--mode', 'slow'], {}, {}, {'user': 'delta', 'mode': 'fast'}, ['timeout=30', "user='delta'", "mode='slow'", 'plain=None']),
    ([], {'APP_MODE': 'slow'}, {}, {}, ['timeout=30', 'user=None', "mode='slow'", 'plain=None']),
    (['--mode', 'fast'], {'APP_MODE': 'fast'}, {}, {'mode': 'fast'}, ['timeout=30', 'user=None', "mode='fast'", 'plain=None']),
    (['--mode', 'fast'], {}, {'plain': 'alpha'}, {}, ['timeout=30', 'user=None', "mode='fast'", "plain='alpha'"]),
    (['--mode', 'fast', '--plain', 'gamma'], {}, {}, {}, ['timeout=30', 'user=None', "mode='fast'", "plain='gamma'"]),
    (['--user', 'gamma', '--mode', 'slow'], {}, {'user': 'gamma', 'plain': 'alpha'}, {'user': 'alpha'}, ['timeout=30', "user='gamma'", "mode='slow'", "plain='alpha'"]),
    (['--plain', 'alpha', '--mode', 'slow'], {}, {'mode': 'slow'}, {}, ['timeout=30', 'user=None', "mode='slow'", "plain='alpha'"]),
    (['--user', 'beta'], {}, {'plain': 'alpha'}, {'user': 'gamma', 'plain': 'alpha'}, ['timeout=30', "user='beta'", 'mode=None', "plain='alpha'"]),
    (['--user', 'gamma', '--mode', 'slow'], {}, {}, {'user': 'gamma'}, ['timeout=30', "user='gamma'", "mode='slow'", 'plain=None']),
    (['--user', 'gamma', '--mode', 'slow'], {}, {'user': 'alpha'}, {'user': 'alpha'}, ['timeout=30', "user='gamma'", "mode='slow'", 'plain=None']),
    (['--mode', 'slow'], {}, {}, {'user': 'gamma', 'mode': 'fast', 'plain': 'delta'}, ['timeout=30', "user='gamma'", "mode='slow'", "plain='delta'"]),
    (['--mode', 'fast'], {'APP_MODE': 'fast'}, {'mode': 'slow'}, {'plain': 'delta'}, ['timeout=30', 'user=None', "mode='fast'", "plain='delta'"]),
    ([], {}, {'plain': 'delta'}, {}, ['timeout=30', 'user=None', 'mode=None', "plain='delta'"]),
    (['--mode', 'fast', '--plain', 'gamma', '--user', 'alpha'], {}, {}, {}, ['timeout=30', "user='alpha'", "mode='fast'", "plain='gamma'"]),
    (['--plain', 'alpha', '--mode', 'fast'], {}, {'plain': 'beta'}, {'plain': 'gamma'}, ['timeout=30', 'user=None', "mode='fast'", "plain='alpha'"]),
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
