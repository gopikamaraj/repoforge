"""Feature tests for max-value, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ('APP_WORKERS',)


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.option('-w', '--workers', type=int, help='Worker count.', envvar='APP_WORKERS', **_default(defaults, 'workers', 4), **({} if plain else {'max_value': 8}))
    @click.option('--retries', type=int, help='Retries.', **_default(defaults, 'retries', 1))
    def cli(workers, retries):
        click.echo(f"workers={workers!r}")
        click.echo(f"retries={retries!r}")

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
    assert not any(out.startswith(('workers=', 'retries=')) for out in result.output.splitlines())


@rule('w_src', 'single-source', 'c001')
def test_w_src_cli_only_c001():
    result = invoke(['--workers', '1'])
    expect_ok(result, ['workers=1', 'retries=1'])


@rule('w_src', 'single-source', 'c002')
def test_w_src_env_only_c002():
    result = invoke([], env={'APP_WORKERS': '2'})
    expect_ok(result, ['workers=2', 'retries=1'])


@rule('w_src', 'single-source', 'c003')
def test_w_src_config_only_c003():
    result = invoke([], default_map={'workers': '3'})
    expect_ok(result, ['workers=3', 'retries=1'])


@rule('w_src', 'single-source', 'c004')
def test_w_src_default_only_c004():
    result = invoke([], defaults={'workers': '5'})
    expect_ok(result, ['workers=5', 'retries=1'])


@rule('w_src', 'source-pair', 'c005')
def test_w_src_cli_and_env_c005():
    result = invoke(['--workers', '1'], env={'APP_WORKERS': '2'})
    expect_ok(result, ['workers=1', 'retries=1'])


@rule('w_src', 'source-pair', 'c006')
def test_w_src_cli_and_config_c006():
    result = invoke(['--workers', '1'], default_map={'workers': '3'})
    expect_ok(result, ['workers=1', 'retries=1'])


@rule('w_src', 'source-pair', 'c007')
def test_w_src_cli_and_default_c007():
    result = invoke(['--workers', '1'], defaults={'workers': '5'})
    expect_ok(result, ['workers=1', 'retries=1'])


@rule('w_src', 'source-pair', 'c008')
def test_w_src_env_and_config_c008():
    result = invoke([], env={'APP_WORKERS': '2'}, default_map={'workers': '3'})
    expect_ok(result, ['workers=2', 'retries=1'])


@rule('w_src', 'source-pair', 'c009')
def test_w_src_env_and_default_c009():
    result = invoke([], env={'APP_WORKERS': '2'}, defaults={'workers': '5'})
    expect_ok(result, ['workers=2', 'retries=1'])


@rule('w_src', 'source-pair', 'c010')
def test_w_src_config_and_default_c010():
    result = invoke([], default_map={'workers': '3'}, defaults={'workers': '5'})
    expect_ok(result, ['workers=3', 'retries=1'])


@rule('w_max', 'max-n-1', 'c011')
def test_w_max_max_7_c011():
    result = invoke(['--workers', '7'])
    expect_ok(result, ['workers=7', 'retries=1'])


@rule('w_max', 'max-n', 'c012')
def test_w_max_max_8_c012():
    result = invoke(['--workers', '8'])
    expect_ok(result, ['workers=8', 'retries=1'])


@rule('w_max', 'max-n+1', 'c013')
def test_w_max_max_9_c013():
    result = invoke(['--workers', '9'])
    expect_error(result, "Error: Invalid value for '-w' / '--workers': 9 is above the maximum of 8.")


@rule('w_max', 'guard', 'c014')
def test_guard_w_max_without_keyword_max_9_c014():
    result = invoke(['--workers', '9'], plain=True)
    expect_ok(result, ['workers=9', 'retries=1'])


@rule('help_names', 'help', 'h001')
def test_help_workers_plain_h001():
    cli = make_cli()
    ctx = click.Context(cli)
    param = cli.params[0]
    assert param.get_help_record(ctx) == ('-w, --workers INTEGER', 'Worker count.  [max 8]')


@rule('help_names', 'help-direct', 'h001')
def test_help_workers_plain_h001_direct():
    ctx = click.Context(click.Command('cli'))
    assert click.Option(['-w', '--workers'], type=int, help='Worker count.', envvar='APP_WORKERS', default=4, max_value=8).get_help_record(ctx) == ('-w, --workers INTEGER', 'Worker count.  [max 8]')


@rule('help_names', 'help', 'h002')
def test_help_retries_plain_h002():
    cli = make_cli()
    ctx = click.Context(cli)
    param = cli.params[1]
    assert param.get_help_record(ctx) == ('--retries INTEGER', 'Retries.')


@rule('help_names', 'help-direct', 'h002')
def test_help_retries_plain_h002_direct():
    ctx = click.Context(click.Command('cli'))
    assert click.Option(['--retries'], type=int, help='Retries.', default=1).get_help_record(ctx) == ('--retries INTEGER', 'Retries.')


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {'APP_WORKERS': '1'}, {}, {'workers': '5'}, ['workers=1', 'retries=1']),
    ([], {}, {'workers': '3', 'retries': '3'}, {}, ['workers=3', 'retries=3']),
    (['--retries', '3'], {}, {}, {'retries': '3', 'workers': '5'}, ['workers=5', 'retries=3']),
    (['--workers', '2', '--retries', '1'], {}, {'workers': '2'}, {}, ['workers=2', 'retries=1']),
    (['--retries', '1'], {}, {}, {'workers': '3', 'retries': '3'}, ['workers=3', 'retries=1']),
    (['--workers', '5'], {}, {'retries': '2'}, {'workers': '1'}, ['workers=5', 'retries=2']),
    ([], {}, {'workers': '5', 'retries': '1'}, {}, ['workers=5', 'retries=1']),
    ([], {}, {'workers': '1', 'retries': '3'}, {'retries': '3'}, ['workers=1', 'retries=3']),
    ([], {}, {'retries': '2', 'workers': '3'}, {}, ['workers=3', 'retries=2']),
    ([], {}, {'workers': '1'}, {}, ['workers=1', 'retries=1']),
    (['--retries', '2'], {}, {'workers': '5'}, {}, ['workers=5', 'retries=2']),
    (['--retries', '2'], {}, {}, {}, ['workers=4', 'retries=2']),
    (['--retries', '2'], {}, {}, {'retries': '2'}, ['workers=4', 'retries=2']),
    (['--retries', '3', '--workers', '1'], {}, {}, {}, ['workers=1', 'retries=3']),
    ([], {}, {'retries': '5'}, {'workers': '5', 'retries': '1'}, ['workers=5', 'retries=5']),
    (['--workers', '2'], {}, {'workers': '3'}, {}, ['workers=2', 'retries=1']),
    ([], {}, {}, {}, ['workers=4', 'retries=1']),
    ([], {'APP_WORKERS': '2'}, {'workers': '2', 'retries': '3'}, {'retries': '5'}, ['workers=2', 'retries=3']),
    (['--retries', '2', '--workers', '1'], {}, {}, {}, ['workers=1', 'retries=2']),
    (['--workers', '3'], {}, {}, {}, ['workers=3', 'retries=1']),
    ([], {}, {}, {'workers': '5'}, ['workers=5', 'retries=1']),
    (['--workers', '5'], {}, {}, {'retries': '5'}, ['workers=5', 'retries=5']),
    (['--workers', '5'], {}, {}, {}, ['workers=5', 'retries=1']),
    (['--retries', '3'], {}, {}, {}, ['workers=4', 'retries=3']),
    (['--retries', '5'], {}, {}, {}, ['workers=4', 'retries=5']),
    (['--retries', '3'], {}, {'workers': '2'}, {'workers': '3'}, ['workers=2', 'retries=3']),
    ([], {}, {}, {'workers': '1', 'retries': '5'}, ['workers=1', 'retries=5']),
    (['--workers', '2'], {}, {'retries': '5'}, {}, ['workers=2', 'retries=5']),
    (['--workers', '1'], {}, {'retries': '2'}, {}, ['workers=1', 'retries=2']),
    (['--workers', '2'], {'APP_WORKERS': '5'}, {'retries': '2'}, {}, ['workers=2', 'retries=2']),
    (['--retries', '1'], {'APP_WORKERS': '3'}, {}, {'workers': '3'}, ['workers=3', 'retries=1']),
    (['--workers', '2'], {}, {}, {}, ['workers=2', 'retries=1']),
    (['--retries', '1'], {}, {}, {}, ['workers=4', 'retries=1']),
    (['--retries', '2'], {'APP_WORKERS': '2'}, {'workers': '1'}, {}, ['workers=2', 'retries=2']),
    (['--retries', '1'], {}, {'retries': '3'}, {}, ['workers=4', 'retries=1']),
    (['--workers', '5', '--retries', '3'], {}, {}, {}, ['workers=5', 'retries=3']),
    (['--retries', '3'], {'APP_WORKERS': '3'}, {'retries': '3'}, {'workers': '5'}, ['workers=3', 'retries=3']),
    ([], {}, {'workers': '3'}, {'workers': '2'}, ['workers=3', 'retries=1']),
    (['--workers', '5'], {}, {'retries': '3'}, {'retries': '1'}, ['workers=5', 'retries=3']),
    ([], {'APP_WORKERS': '5'}, {'workers': '5'}, {}, ['workers=5', 'retries=1']),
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
