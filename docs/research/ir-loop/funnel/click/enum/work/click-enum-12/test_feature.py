"""Feature tests for max-chars-min-chars-units-label, generated from its IR by RepoForge (Phase 0).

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
    @click.argument('label', help='The label.', **_default(defaults, 'label', None), **({} if plain else {'max_chars': 3, 'min_chars': 2, 'units_label': 'seconds'}))
    @click.option('--name', **_default(defaults, 'name', None))
    def cli(label, name):
        click.echo(f"label={label!r}")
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
    assert not any(out.startswith(('label=', 'name=')) for out in result.output.splitlines())


@rule('label_src', 'single-source', 'c001')
def test_label_src_cli_only_c001():
    result = invoke(['alpha'])
    expect_error(result, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed.")


@rule('label_src', 'source-pair', 'c002')
def test_label_src_cli_and_config_c002():
    result = invoke(['alpha'], default_map={'label': 'alpha'})
    expect_error(result, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed.")


@rule('label_src', 'source-pair', 'c003')
def test_label_src_cli_and_default_c003():
    result = invoke(['alpha'], defaults={'label': 'alpha'})
    expect_error(result, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed.")


@rule('label_length_max', 'max-n-1', 'c004')
@rule('label_length_min', 'min-n', 'c004')
def test_label_length_max_max_2_chars_c004():
    result = invoke(['ab'])
    expect_ok(result, ["label='ab'", 'name=None'])


@rule('label_length_max', 'max-n', 'c005')
@rule('label_length_min', 'min-n+1', 'c005')
def test_label_length_max_max_3_chars_c005():
    result = invoke(['abc'])
    expect_ok(result, ["label='abc'", 'name=None'])


@rule('label_length_max', 'max-n+1', 'c006')
def test_label_length_max_max_4_chars_c006():
    result = invoke(['abcd'])
    expect_error(result, "Error: Invalid value for 'LABEL': got 4 characters or items, but at most 3 are allowed.")


@rule('label_length_min', 'min-n-1', 'c007')
def test_label_length_min_min_1_chars_c007():
    result = invoke(['a'])
    expect_error(result, "Error: Invalid value for 'LABEL': got 1 characters or items, but at least 2 are required.")


@rule('label_src', 'guard', 'c008')
def test_guard_label_src_without_keyword_cli_only_c008():
    result = invoke(['alpha'], plain=True)
    expect_ok(result, ["label='alpha'", 'name=None'])


@rule('label_src', 'guard', 'c009')
def test_guard_label_src_without_keyword_cli_and_config_c009():
    result = invoke(['alpha'], default_map={'label': 'alpha'}, plain=True)
    expect_ok(result, ["label='alpha'", 'name=None'])


@rule('label_src', 'guard', 'c010')
def test_guard_label_src_without_keyword_cli_and_default_c010():
    result = invoke(['alpha'], defaults={'label': 'alpha'}, plain=True)
    expect_ok(result, ["label='alpha'", 'name=None'])


@rule('help_names', 'help', 'h001')
def test_help_label_plain_h001():
    cli = make_cli()
    ctx = click.Context(cli)
    param = cli.params[0]
    assert param.get_help_record(ctx) == ('LABEL', 'The label.  [unit: seconds]')


@rule('help_names', 'help-direct', 'h001')
def test_help_label_plain_h001_direct():
    ctx = click.Context(click.Command('cli'))
    assert click.Argument(['label'], help='The label.', max_chars=3, min_chars=2, units_label='seconds').get_help_record(ctx) == ('LABEL', 'The label.  [unit: seconds]')


@rule('help_names', 'help', 'h002')
def test_help_name_plain_h002():
    cli = make_cli()
    ctx = click.Context(cli)
    param = cli.params[1]
    assert param.get_help_record(ctx) == ('--name TEXT', '')


@rule('help_names', 'help-direct', 'h002')
def test_help_name_plain_h002_direct():
    ctx = click.Context(click.Command('cli'))
    assert click.Option(['--name']).get_help_record(ctx) == ('--name TEXT', '')


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    (['alpha', '--name', 'alpha'], {}, {'label': 'alpha'}, {}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['alpha'], {}, {'name': 'alpha'}, {'label': 'alpha'}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['--name', 'alpha', 'alpha'], {}, {}, {}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['alpha'], {}, {'label': 'alpha'}, {}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['alpha'], {}, {}, {}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['alpha'], {}, {}, {'name': 'alpha'}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['alpha'], {}, {'name': 'alpha'}, {}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['alpha'], {}, {'label': 'alpha'}, {'label': 'alpha'}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['--name', 'alpha', 'alpha'], {}, {'name': 'alpha'}, {'name': 'alpha'}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['alpha', '--name', 'alpha'], {}, {}, {}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['alpha'], {}, {'name': 'alpha'}, {'name': 'alpha'}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['alpha'], {}, {'name': 'alpha', 'label': 'alpha'}, {'label': 'alpha'}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['alpha', '--name', 'alpha'], {}, {'name': 'alpha'}, {'name': 'alpha'}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['--name', 'alpha', 'alpha'], {}, {'label': 'alpha'}, {}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['alpha', '--name', 'alpha'], {}, {}, {'label': 'alpha', 'name': 'alpha'}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['alpha', '--name', 'alpha'], {}, {}, {'label': 'alpha'}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['alpha', '--name', 'alpha'], {}, {'name': 'alpha'}, {'label': 'alpha'}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['alpha'], {}, {'name': 'alpha'}, {'label': 'alpha', 'name': 'alpha'}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['alpha'], {}, {'label': 'alpha'}, {'name': 'alpha'}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['--name', 'alpha', 'alpha'], {}, {'name': 'alpha'}, {'label': 'alpha'}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['--name', 'alpha', 'alpha'], {}, {}, {'name': 'alpha'}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['--name', 'alpha', 'alpha'], {}, {'name': 'alpha', 'label': 'alpha'}, {}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['--name', 'alpha', 'alpha'], {}, {'name': 'alpha'}, {}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['alpha', '--name', 'alpha'], {}, {}, {'name': 'alpha'}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['alpha'], {}, {}, {'label': 'alpha'}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['alpha'], {}, {'name': 'alpha', 'label': 'alpha'}, {}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['alpha'], {}, {'name': 'alpha', 'label': 'alpha'}, {'name': 'alpha'}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['--name', 'alpha', 'alpha'], {}, {'name': 'alpha'}, {'name': 'alpha', 'label': 'alpha'}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['alpha', '--name', 'alpha'], {}, {'label': 'alpha'}, {'label': 'alpha'}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['alpha'], {}, {}, {'name': 'alpha', 'label': 'alpha'}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['alpha', '--name', 'alpha'], {}, {'name': 'alpha'}, {}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['--name', 'alpha', 'alpha'], {}, {'name': 'alpha', 'label': 'alpha'}, {'name': 'alpha'}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['--name', 'alpha', 'alpha'], {}, {'label': 'alpha'}, {'name': 'alpha'}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['alpha'], {}, {'name': 'alpha', 'label': 'alpha'}, {'name': 'alpha', 'label': 'alpha'}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['alpha'], {}, {'label': 'alpha'}, {'label': 'alpha', 'name': 'alpha'}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['--name', 'alpha', 'alpha'], {}, {'label': 'alpha'}, {'name': 'alpha', 'label': 'alpha'}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['--name', 'alpha', 'alpha'], {}, {'label': 'alpha'}, {'label': 'alpha'}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['--name', 'alpha', 'alpha'], {}, {}, {'label': 'alpha'}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['--name', 'alpha', 'alpha'], {}, {'name': 'alpha', 'label': 'alpha'}, {'label': 'alpha'}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
    (['alpha', '--name', 'alpha'], {}, {'label': 'alpha', 'name': 'alpha'}, {}, "Error: Invalid value for 'LABEL': got 5 characters or items, but at most 3 are allowed."),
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
