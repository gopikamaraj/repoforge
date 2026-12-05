"""Feature tests for option-hint, generated from its IR by RepoForge (Phase 0).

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
    @click.option('-o', '--output', help='Output file.', show_default=True, **_default(defaults, 'output', 'out.txt'), **({} if plain else {'hint': 'use - for stdout'}))
    @click.option('--mode', help='Mode.', **_default(defaults, 'mode', None))
    def cli(output, mode):
        click.echo(f"output={output!r}")
        click.echo(f"mode={mode!r}")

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
    assert not any(out.startswith(('output=', 'mode=')) for out in result.output.splitlines())


@rule('hint_not_empty', 'declaration', 'd001')
def test_declaration_hint_not_empty_violates_d001():
    with pytest.raises(ValueError) as exc:
        click.Option(['--opt'], hint='')
    assert str(exc.value) == 'hint must not be empty.'


@rule('hint_not_empty', 'declaration', 'd002')
def test_declaration_hint_not_empty_without_hint_d002():
    click.Option(['--opt'])


@rule('help_names', 'help', 'h001')
def test_help_output_plain_h001():
    cli = make_cli()
    ctx = click.Context(cli)
    param = cli.params[0]
    assert param.get_help_record(ctx) == ('-o, --output TEXT', 'Output file.  [default: out.txt; hint: use - for stdout]')


@rule('help_names', 'help-direct', 'h001')
def test_help_output_plain_h001_direct():
    ctx = click.Context(click.Command('cli'))
    assert click.Option(['-o', '--output'], help='Output file.', show_default=True, default='out.txt', hint='use - for stdout').get_help_record(ctx) == ('-o, --output TEXT', 'Output file.  [default: out.txt; hint: use - for stdout]')


@rule('help_names', 'help', 'h002')
def test_help_output_ctx_show_default_h002():
    cli = make_cli()
    ctx = click.Context(cli, show_default=True)
    param = cli.params[0]
    assert param.get_help_record(ctx) == ('-o, --output TEXT', 'Output file.  [default: out.txt; hint: use - for stdout]')


@rule('help_names', 'help', 'h003')
def test_help_output_ctx_hide_default_h003():
    cli = make_cli()
    ctx = click.Context(cli, show_default=False)
    param = cli.params[0]
    assert param.get_help_record(ctx) == ('-o, --output TEXT', 'Output file.  [default: out.txt; hint: use - for stdout]')


@rule('help_names', 'help', 'h004')
def test_help_mode_plain_h004():
    cli = make_cli()
    ctx = click.Context(cli)
    param = cli.params[1]
    assert param.get_help_record(ctx) == ('--mode TEXT', 'Mode.')


@rule('help_names', 'help-direct', 'h004')
def test_help_mode_plain_h004_direct():
    ctx = click.Context(click.Command('cli'))
    assert click.Option(['--mode'], help='Mode.').get_help_record(ctx) == ('--mode TEXT', 'Mode.')


@rule('help_names', 'help', 'h005')
def test_help_mode_ctx_show_default_h005():
    cli = make_cli()
    ctx = click.Context(cli, show_default=True)
    param = cli.params[1]
    assert param.get_help_record(ctx) == ('--mode TEXT', 'Mode.')


@rule('help_names', 'help', 'h006')
def test_help_mode_ctx_hide_default_h006():
    cli = make_cli()
    ctx = click.Context(cli, show_default=False)
    param = cli.params[1]
    assert param.get_help_record(ctx) == ('--mode TEXT', 'Mode.')


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {}, {'output': 'delta'}, {'output': 'delta'}, ["output='delta'", 'mode=None']),
    ([], {}, {'output': 'gamma', 'mode': 'gamma'}, {}, ["output='gamma'", "mode='gamma'"]),
    (['--mode', 'gamma'], {}, {}, {'mode': 'gamma', 'output': 'delta'}, ["output='delta'", "mode='gamma'"]),
    (['--output', 'beta', '--mode', 'alpha'], {}, {'output': 'beta'}, {}, ["output='beta'", "mode='alpha'"]),
    (['--mode', 'alpha'], {}, {}, {'output': 'gamma', 'mode': 'gamma'}, ["output='gamma'", "mode='alpha'"]),
    (['--output', 'delta'], {}, {'mode': 'beta'}, {'output': 'alpha'}, ["output='delta'", "mode='beta'"]),
    ([], {}, {'output': 'delta', 'mode': 'alpha'}, {}, ["output='delta'", "mode='alpha'"]),
    ([], {}, {'output': 'alpha', 'mode': 'gamma'}, {'mode': 'gamma'}, ["output='alpha'", "mode='gamma'"]),
    ([], {}, {'mode': 'beta', 'output': 'gamma'}, {}, ["output='gamma'", "mode='beta'"]),
    ([], {}, {'output': 'alpha'}, {}, ["output='alpha'", 'mode=None']),
    (['--mode', 'beta'], {}, {'output': 'delta'}, {}, ["output='delta'", "mode='beta'"]),
    (['--mode', 'beta'], {}, {}, {}, ["output='out.txt'", "mode='beta'"]),
    (['--mode', 'beta'], {}, {}, {'mode': 'beta'}, ["output='out.txt'", "mode='beta'"]),
    (['--mode', 'gamma', '--output', 'alpha'], {}, {}, {}, ["output='alpha'", "mode='gamma'"]),
    ([], {}, {'mode': 'delta'}, {'output': 'delta', 'mode': 'alpha'}, ["output='delta'", "mode='delta'"]),
    (['--output', 'beta'], {}, {'output': 'gamma'}, {}, ["output='beta'", 'mode=None']),
    ([], {}, {}, {}, ["output='out.txt'", 'mode=None']),
    (['--mode', 'gamma'], {}, {}, {'output': 'beta'}, ["output='beta'", "mode='gamma'"]),
    (['--mode', 'beta', '--output', 'alpha'], {}, {}, {}, ["output='alpha'", "mode='beta'"]),
    (['--output', 'gamma'], {}, {}, {}, ["output='gamma'", 'mode=None']),
    ([], {}, {}, {'output': 'delta'}, ["output='delta'", 'mode=None']),
    (['--output', 'delta'], {}, {}, {'mode': 'delta'}, ["output='delta'", "mode='delta'"]),
    (['--output', 'delta'], {}, {}, {}, ["output='delta'", 'mode=None']),
    (['--mode', 'gamma'], {}, {}, {}, ["output='out.txt'", "mode='gamma'"]),
    (['--mode', 'delta'], {}, {}, {}, ["output='out.txt'", "mode='delta'"]),
    (['--mode', 'gamma'], {}, {'output': 'beta'}, {'output': 'gamma'}, ["output='beta'", "mode='gamma'"]),
    ([], {}, {}, {'output': 'alpha', 'mode': 'delta'}, ["output='alpha'", "mode='delta'"]),
    (['--output', 'beta'], {}, {'mode': 'delta'}, {}, ["output='beta'", "mode='delta'"]),
    (['--output', 'alpha'], {}, {'mode': 'beta'}, {}, ["output='alpha'", "mode='beta'"]),
    (['--output', 'beta'], {}, {}, {'mode': 'beta'}, ["output='beta'", "mode='beta'"]),
    ([], {}, {'mode': 'delta', 'output': 'gamma'}, {}, ["output='gamma'", "mode='delta'"]),
    ([], {}, {}, {'mode': 'delta', 'output': 'gamma'}, ["output='gamma'", "mode='delta'"]),
    (['--mode', 'gamma'], {}, {'output': 'delta'}, {}, ["output='delta'", "mode='gamma'"]),
    ([], {}, {'output': 'beta'}, {}, ["output='beta'", 'mode=None']),
    ([], {}, {'output': 'alpha'}, {'mode': 'alpha'}, ["output='alpha'", "mode='alpha'"]),
    (['--output', 'gamma'], {}, {'output': 'alpha'}, {'output': 'delta'}, ["output='gamma'", 'mode=None']),
    (['--mode', 'alpha', '--output', 'gamma'], {}, {'mode': 'gamma'}, {'mode': 'alpha'}, ["output='gamma'", "mode='alpha'"]),
    (['--output', 'alpha', '--mode', 'beta'], {}, {}, {}, ["output='alpha'", "mode='beta'"]),
    (['--output', 'beta'], {}, {'mode': 'delta'}, {'mode': 'gamma'}, ["output='beta'", "mode='delta'"]),
    (['--output', 'delta'], {}, {'mode': 'delta', 'output': 'gamma'}, {'output': 'alpha'}, ["output='delta'", "mode='delta'"]),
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
