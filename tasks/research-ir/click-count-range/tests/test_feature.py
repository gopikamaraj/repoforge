"""Feature tests for count-range, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ('APP_DEBUG',)


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.option('-v', '--verbose', help='Verbosity.', count=True, **_default(defaults, 'verbose', None), **({} if plain else {'show_count_range': True}))
    @click.option('-q', '--quiet', help='Less output.', count=True, **_default(defaults, 'quiet', None))
    @click.option('-d', '--debug', help='Debug level.', show_default=True, count=True, envvar='APP_DEBUG', **_default(defaults, 'debug', None), **({} if plain else {'show_count_range': True}))
    def cli(verbose, quiet, debug):
        click.echo(f"verbose={verbose!r}")
        click.echo(f"quiet={quiet!r}")
        click.echo(f"debug={debug!r}")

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
    assert not any(out.startswith(('verbose=', 'quiet=', 'debug=')) for out in result.output.splitlines())


@rule('verbose_count', 'count', 'c001')
def test_verbose_count_cli_1_c001():
    result = invoke(['--verbose'])
    expect_ok(result, ['verbose=1', 'quiet=0', 'debug=0'])


@rule('verbose_count', 'count', 'c002')
def test_verbose_count_cli_3_c002():
    result = invoke(['--verbose', '--verbose', '--verbose'])
    expect_ok(result, ['verbose=3', 'quiet=0', 'debug=0'])


@rule('verbose_count', 'count', 'c003')
def test_verbose_count_config_2_c003():
    result = invoke([], default_map={'verbose': 2})
    expect_ok(result, ['verbose=2', 'quiet=0', 'debug=0'])


@rule('verbose_count', 'count', 'c004')
def test_verbose_count_config_text_2_c004():
    result = invoke([], default_map={'verbose': '2'})
    expect_ok(result, ['verbose=2', 'quiet=0', 'debug=0'])


@rule('verbose_count', 'count', 'c005')
def test_verbose_count_default_4_c005():
    result = invoke([], defaults={'verbose': 4})
    expect_ok(result, ['verbose=4', 'quiet=0', 'debug=0'])


@rule('verbose_count', 'count', 'c006')
def test_verbose_count_cli_over_config_c006():
    result = invoke(['--verbose'], default_map={'verbose': 3})
    expect_ok(result, ['verbose=1', 'quiet=0', 'debug=0'])


@rule('quiet_count', 'count', 'c007')
def test_quiet_count_cli_1_c007():
    result = invoke(['--quiet'])
    expect_ok(result, ['verbose=0', 'quiet=1', 'debug=0'])


@rule('quiet_count', 'count', 'c008')
def test_quiet_count_cli_3_c008():
    result = invoke(['--quiet', '--quiet', '--quiet'])
    expect_ok(result, ['verbose=0', 'quiet=3', 'debug=0'])


@rule('quiet_count', 'count', 'c009')
def test_quiet_count_config_2_c009():
    result = invoke([], default_map={'quiet': 2})
    expect_ok(result, ['verbose=0', 'quiet=2', 'debug=0'])


@rule('quiet_count', 'count', 'c010')
def test_quiet_count_config_text_2_c010():
    result = invoke([], default_map={'quiet': '2'})
    expect_ok(result, ['verbose=0', 'quiet=2', 'debug=0'])


@rule('quiet_count', 'count', 'c011')
def test_quiet_count_default_4_c011():
    result = invoke([], defaults={'quiet': 4})
    expect_ok(result, ['verbose=0', 'quiet=4', 'debug=0'])


@rule('quiet_count', 'count', 'c012')
def test_quiet_count_cli_over_config_c012():
    result = invoke(['--quiet'], default_map={'quiet': 3})
    expect_ok(result, ['verbose=0', 'quiet=1', 'debug=0'])


@rule('debug_count', 'count', 'c013')
def test_debug_count_cli_1_c013():
    result = invoke(['--debug'])
    expect_ok(result, ['verbose=0', 'quiet=0', 'debug=1'])


@rule('debug_count', 'count', 'c014')
def test_debug_count_cli_3_c014():
    result = invoke(['--debug', '--debug', '--debug'])
    expect_ok(result, ['verbose=0', 'quiet=0', 'debug=3'])


@rule('debug_count', 'count', 'c015')
def test_debug_count_config_2_c015():
    result = invoke([], default_map={'debug': 2})
    expect_ok(result, ['verbose=0', 'quiet=0', 'debug=2'])


@rule('debug_count', 'count', 'c016')
def test_debug_count_config_text_2_c016():
    result = invoke([], default_map={'debug': '2'})
    expect_ok(result, ['verbose=0', 'quiet=0', 'debug=2'])


@rule('debug_count', 'count', 'c017')
def test_debug_count_default_4_c017():
    result = invoke([], defaults={'debug': 4})
    expect_ok(result, ['verbose=0', 'quiet=0', 'debug=4'])


@rule('debug_count', 'count', 'c018')
def test_debug_count_cli_over_config_c018():
    result = invoke(['--debug'], default_map={'debug': 3})
    expect_ok(result, ['verbose=0', 'quiet=0', 'debug=1'])


@rule('debug_count', 'count', 'c019')
def test_debug_count_env_2_c019():
    result = invoke([], env={'APP_DEBUG': '2'})
    expect_ok(result, ['verbose=0', 'quiet=0', 'debug=2'])


@rule('help_names', 'help', 'h001')
def test_help_verbose_plain_h001():
    cli = make_cli()
    ctx = click.Context(cli)
    param = cli.params[0]
    assert param.get_help_record(ctx) == ('-v, --verbose', 'Verbosity.  [x>=0]')


@rule('help_names', 'help-direct', 'h001')
def test_help_verbose_plain_h001_direct():
    ctx = click.Context(click.Command('cli'))
    assert click.Option(['-v', '--verbose'], help='Verbosity.', count=True, show_count_range=True).get_help_record(ctx) == ('-v, --verbose', 'Verbosity.  [x>=0]')


@rule('help_names', 'help', 'h002')
def test_help_verbose_ctx_show_default_h002():
    cli = make_cli()
    ctx = click.Context(cli, show_default=True)
    param = cli.params[0]
    assert param.get_help_record(ctx) == ('-v, --verbose', 'Verbosity.  [default: 0; x>=0]')


@rule('help_names', 'help', 'h003')
def test_help_verbose_ctx_hide_default_h003():
    cli = make_cli()
    ctx = click.Context(cli, show_default=False)
    param = cli.params[0]
    assert param.get_help_record(ctx) == ('-v, --verbose', 'Verbosity.  [x>=0]')


@rule('help_names', 'help', 'h004')
def test_help_quiet_plain_h004():
    cli = make_cli()
    ctx = click.Context(cli)
    param = cli.params[1]
    assert param.get_help_record(ctx) == ('-q, --quiet', 'Less output.')


@rule('help_names', 'help-direct', 'h004')
def test_help_quiet_plain_h004_direct():
    ctx = click.Context(click.Command('cli'))
    assert click.Option(['-q', '--quiet'], help='Less output.', count=True).get_help_record(ctx) == ('-q, --quiet', 'Less output.')


@rule('help_names', 'help', 'h005')
def test_help_quiet_ctx_show_default_h005():
    cli = make_cli()
    ctx = click.Context(cli, show_default=True)
    param = cli.params[1]
    assert param.get_help_record(ctx) == ('-q, --quiet', 'Less output.  [default: 0]')


@rule('help_names', 'help', 'h006')
def test_help_quiet_ctx_hide_default_h006():
    cli = make_cli()
    ctx = click.Context(cli, show_default=False)
    param = cli.params[1]
    assert param.get_help_record(ctx) == ('-q, --quiet', 'Less output.')


@rule('help_names', 'help', 'h007')
def test_help_debug_plain_h007():
    cli = make_cli()
    ctx = click.Context(cli)
    param = cli.params[2]
    assert param.get_help_record(ctx) == ('-d, --debug', 'Debug level.  [default: 0; x>=0]')


@rule('help_names', 'help-direct', 'h007')
def test_help_debug_plain_h007_direct():
    ctx = click.Context(click.Command('cli'))
    assert click.Option(['-d', '--debug'], help='Debug level.', show_default=True, count=True, envvar='APP_DEBUG', show_count_range=True).get_help_record(ctx) == ('-d, --debug', 'Debug level.  [default: 0; x>=0]')


@rule('help_names', 'help', 'h008')
def test_help_debug_ctx_show_default_h008():
    cli = make_cli()
    ctx = click.Context(cli, show_default=True)
    param = cli.params[2]
    assert param.get_help_record(ctx) == ('-d, --debug', 'Debug level.  [default: 0; x>=0]')


@rule('help_names', 'help', 'h009')
def test_help_debug_ctx_hide_default_h009():
    cli = make_cli()
    ctx = click.Context(cli, show_default=False)
    param = cli.params[2]
    assert param.get_help_record(ctx) == ('-d, --debug', 'Debug level.  [default: 0; x>=0]')


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {}, {}, {'verbose': 2}, ['verbose=2', 'quiet=0', 'debug=0']),
    (['--verbose', '--verbose'], {}, {}, {'quiet': 1, 'verbose': 2, 'debug': 2}, ['verbose=2', 'quiet=1', 'debug=2']),
    ([], {}, {'debug': 2}, {'verbose': 3}, ['verbose=3', 'quiet=0', 'debug=2']),
    (['--quiet', '--quiet', '--verbose', '--verbose'], {}, {}, {}, ['verbose=2', 'quiet=2', 'debug=0']),
    (['--quiet'], {}, {'quiet': 2, 'debug': 3}, {}, ['verbose=0', 'quiet=1', 'debug=3']),
    (['--debug', '--debug', '--debug', '--quiet', '--verbose'], {}, {'debug': 1}, {'debug': 3}, ['verbose=1', 'quiet=1', 'debug=3']),
    (['--verbose', '--verbose', '--quiet'], {}, {'debug': 3}, {}, ['verbose=2', 'quiet=1', 'debug=3']),
    ([], {}, {'debug': 3}, {}, ['verbose=0', 'quiet=0', 'debug=3']),
    ([], {}, {}, {'quiet': 3}, ['verbose=0', 'quiet=3', 'debug=0']),
    (['--verbose', '--verbose', '--verbose'], {}, {'debug': 1}, {'verbose': 2}, ['verbose=3', 'quiet=0', 'debug=1']),
    (['--debug', '--quiet', '--quiet', '--quiet'], {'APP_DEBUG': '3'}, {}, {}, ['verbose=0', 'quiet=3', 'debug=1']),
    ([], {}, {'verbose': 3}, {'quiet': 2, 'debug': 1}, ['verbose=3', 'quiet=2', 'debug=1']),
    (['--verbose', '--debug', '--debug', '--debug'], {}, {}, {}, ['verbose=1', 'quiet=0', 'debug=3']),
    (['--debug', '--debug', '--debug'], {}, {'verbose': 1}, {'debug': 3}, ['verbose=1', 'quiet=0', 'debug=3']),
    ([], {'APP_DEBUG': '2'}, {}, {}, ['verbose=0', 'quiet=0', 'debug=2']),
    ([], {}, {}, {'quiet': 2}, ['verbose=0', 'quiet=2', 'debug=0']),
    (['--quiet', '--quiet', '--quiet'], {'APP_DEBUG': '3'}, {'verbose': 2}, {}, ['verbose=2', 'quiet=3', 'debug=3']),
    (['--verbose', '--verbose', '--quiet', '--quiet', '--quiet'], {}, {}, {'verbose': 2}, ['verbose=2', 'quiet=3', 'debug=0']),
    (['--verbose', '--verbose', '--verbose'], {}, {'verbose': 2}, {'verbose': 3}, ['verbose=3', 'quiet=0', 'debug=0']),
    ([], {'APP_DEBUG': '2'}, {}, {'debug': 2}, ['verbose=0', 'quiet=0', 'debug=2']),
    (['--debug', '--debug', '--debug', '--quiet', '--quiet', '--quiet'], {'APP_DEBUG': '1'}, {}, {'debug': 1, 'quiet': 1, 'verbose': 3}, ['verbose=3', 'quiet=3', 'debug=3']),
    (['--verbose', '--verbose', '--verbose'], {'APP_DEBUG': '2'}, {'verbose': 1, 'quiet': 3}, {}, ['verbose=3', 'quiet=3', 'debug=2']),
    (['--debug', '--debug', '--debug', '--quiet'], {}, {}, {'verbose': 1, 'quiet': 2}, ['verbose=1', 'quiet=1', 'debug=3']),
    (['--debug'], {'APP_DEBUG': '1'}, {'quiet': 3, 'verbose': 3}, {'quiet': 3}, ['verbose=3', 'quiet=3', 'debug=1']),
    (['--quiet'], {}, {}, {'verbose': 1}, ['verbose=1', 'quiet=1', 'debug=0']),
    (['--debug', '--debug', '--debug', '--quiet', '--quiet'], {}, {}, {}, ['verbose=0', 'quiet=2', 'debug=3']),
    (['--quiet', '--quiet', '--quiet', '--debug'], {}, {'debug': 3}, {}, ['verbose=0', 'quiet=3', 'debug=1']),
    (['--quiet'], {}, {'verbose': 3}, {'verbose': 2, 'debug': 1}, ['verbose=3', 'quiet=1', 'debug=1']),
    (['--debug', '--debug', '--verbose', '--verbose', '--quiet', '--quiet', '--quiet'], {}, {}, {'quiet': 1}, ['verbose=2', 'quiet=3', 'debug=2']),
    (['--quiet', '--quiet', '--quiet'], {'APP_DEBUG': '2'}, {}, {'quiet': 3, 'debug': 3}, ['verbose=0', 'quiet=3', 'debug=2']),
    (['--debug', '--quiet'], {'APP_DEBUG': '1'}, {}, {'debug': 2, 'verbose': 2}, ['verbose=2', 'quiet=1', 'debug=1']),
    (['--quiet', '--debug', '--debug'], {'APP_DEBUG': '3'}, {}, {'verbose': 3, 'quiet': 3}, ['verbose=3', 'quiet=1', 'debug=2']),
    ([], {}, {}, {}, ['verbose=0', 'quiet=0', 'debug=0']),
    ([], {}, {'debug': 1, 'quiet': 2}, {}, ['verbose=0', 'quiet=2', 'debug=1']),
    (['--quiet', '--quiet', '--quiet', '--verbose', '--verbose'], {}, {}, {'quiet': 1}, ['verbose=2', 'quiet=3', 'debug=0']),
    ([], {}, {'verbose': 3}, {}, ['verbose=3', 'quiet=0', 'debug=0']),
    (['--debug', '--debug'], {}, {}, {'verbose': 3}, ['verbose=3', 'quiet=0', 'debug=2']),
    (['--verbose', '--quiet', '--quiet'], {}, {'quiet': 1}, {}, ['verbose=1', 'quiet=2', 'debug=0']),
    (['--quiet', '--quiet', '--quiet'], {'APP_DEBUG': '3'}, {}, {'quiet': 2}, ['verbose=0', 'quiet=3', 'debug=3']),
    (['--verbose', '--verbose', '--verbose'], {}, {'quiet': 3}, {'verbose': 2}, ['verbose=3', 'quiet=3', 'debug=0']),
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
