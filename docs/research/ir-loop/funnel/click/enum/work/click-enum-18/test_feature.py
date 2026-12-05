"""Feature tests for units-label-e18, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ('APP_TAG',)


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.argument('tag', help='The tag.', nargs=-1, envvar='APP_TAG', **_default(defaults, 'tag', None), **({} if plain else {'units_label': 'seconds'}))
    def cli(tag):
        click.echo(f"tag={tag!r}")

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
    assert not any(out.startswith(('tag=',)) for out in result.output.splitlines())


@rule('tag_src', 'single-source', 'c001')
@rule('tag_src', 'source-pair', 'c001')
@rule('tag_cli', 'nargs', 'c001')
def test_tag_src_cli_only_c001():
    result = invoke(['alpha'])
    expect_ok(result, ["tag=('alpha',)"])


@rule('tag_src', 'single-source', 'c002')
@rule('tag_src', 'source-pair', 'c002')
def test_tag_src_env_only_c002():
    result = invoke([], env={'APP_TAG': 'alpha alpha'})
    expect_ok(result, ["tag=('alpha', 'alpha')"])


@rule('tag_src', 'single-source', 'c003')
@rule('tag_src', 'source-pair', 'c003')
def test_tag_src_config_only_c003():
    result = invoke([], default_map={'tag': ('alpha', 'beta', 'gamma')})
    expect_ok(result, ["tag=('alpha', 'beta', 'gamma')"])


@rule('tag_src', 'single-source', 'c004')
@rule('tag_cli', 'nargs', 'c004')
def test_tag_src_default_only_c004():
    result = invoke([])
    expect_ok(result, ['tag=()'])


@rule('tag_src', 'source-pair', 'c005')
def test_tag_src_cli_and_env_c005():
    result = invoke(['alpha'], env={'APP_TAG': 'alpha alpha'})
    expect_ok(result, ["tag=('alpha',)"])


@rule('tag_src', 'source-pair', 'c006')
def test_tag_src_cli_and_config_c006():
    result = invoke(['alpha'], default_map={'tag': ('alpha', 'beta', 'gamma')})
    expect_ok(result, ["tag=('alpha',)"])


@rule('tag_src', 'source-pair', 'c007')
def test_tag_src_env_and_config_c007():
    result = invoke([], env={'APP_TAG': 'alpha alpha'}, default_map={'tag': ('alpha', 'beta', 'gamma')})
    expect_ok(result, ["tag=('alpha', 'alpha')"])


@rule('tag_cli', 'nargs', 'c008')
def test_tag_cli_cli_3_values_c008():
    result = invoke(['alpha', 'beta', 'gamma'])
    expect_ok(result, ["tag=('alpha', 'beta', 'gamma')"])


@rule('tag_cli', 'nargs', 'c009')
def test_tag_cli_env_2_values_c009():
    result = invoke([], env={'APP_TAG': 'alpha beta'})
    expect_ok(result, ["tag=('alpha', 'beta')"])


@rule('tag_cli', 'nargs', 'c010')
def test_tag_cli_env_empty_c010():
    result = invoke([], env={'APP_TAG': ''})
    expect_ok(result, ['tag=()'])


@rule('tag_cli', 'nargs', 'c011')
def test_tag_cli_cli_and_env_c011():
    result = invoke(['gamma'], env={'APP_TAG': 'alpha beta'})
    expect_ok(result, ["tag=('gamma',)"])


@rule('help_names', 'help', 'h001')
def test_help_tag_plain_h001():
    cli = make_cli()
    ctx = click.Context(cli)
    param = cli.params[0]
    assert param.get_help_record(ctx) == ('TAG', 'The tag.  [unit: seconds]')


@rule('help_names', 'help-direct', 'h001')
def test_help_tag_plain_h001_direct():
    ctx = click.Context(click.Command('cli'))
    assert click.Argument(['tag'], help='The tag.', nargs=-1, envvar='APP_TAG', units_label='seconds').get_help_record(ctx) == ('TAG', 'The tag.  [unit: seconds]')


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    (['alpha', 'beta', 'gamma'], {'APP_TAG': 'alpha'}, {}, {}, ["tag=('alpha', 'beta', 'gamma')"]),
    (['alpha', 'beta', 'gamma'], {}, {}, {}, ["tag=('alpha', 'beta', 'gamma')"]),
    ([], {}, {'tag': ('alpha', 'beta', 'gamma')}, {}, ["tag=('alpha', 'beta', 'gamma')"]),
    ([], {'APP_TAG': 'alpha alpha'}, {}, {}, ["tag=('alpha', 'alpha')"]),
    ([], {}, {}, {}, ['tag=()']),
    (['alpha', 'alpha'], {'APP_TAG': 'alpha alpha'}, {'tag': ('alpha', 'beta', 'gamma')}, {}, ["tag=('alpha', 'alpha')"]),
    (['alpha'], {'APP_TAG': 'alpha beta gamma'}, {}, {}, ["tag=('alpha',)"]),
    (['alpha', 'beta', 'gamma'], {}, {'tag': ('alpha',)}, {}, ["tag=('alpha', 'beta', 'gamma')"]),
    (['alpha'], {'APP_TAG': 'alpha'}, {}, {}, ["tag=('alpha',)"]),
    (['alpha'], {}, {'tag': ('alpha',)}, {}, ["tag=('alpha',)"]),
    ([], {'APP_TAG': 'alpha'}, {}, {}, ["tag=('alpha',)"]),
    ([], {'APP_TAG': 'alpha beta gamma'}, {}, {}, ["tag=('alpha', 'beta', 'gamma')"]),
    (['alpha'], {}, {'tag': ('alpha', 'beta', 'gamma')}, {}, ["tag=('alpha',)"]),
    (['alpha', 'alpha'], {}, {'tag': ('alpha', 'beta', 'gamma')}, {}, ["tag=('alpha', 'alpha')"]),
    (['alpha', 'beta', 'gamma'], {'APP_TAG': 'alpha alpha'}, {}, {}, ["tag=('alpha', 'beta', 'gamma')"]),
    (['alpha'], {}, {}, {}, ["tag=('alpha',)"]),
    (['alpha', 'alpha'], {}, {}, {}, ["tag=('alpha', 'alpha')"]),
    (['alpha', 'alpha'], {'APP_TAG': 'alpha beta gamma'}, {}, {}, ["tag=('alpha', 'alpha')"]),
    (['alpha'], {'APP_TAG': 'alpha beta gamma'}, {'tag': ('alpha', 'alpha')}, {}, ["tag=('alpha',)"]),
    (['alpha', 'beta', 'gamma'], {}, {'tag': ('alpha', 'alpha')}, {}, ["tag=('alpha', 'beta', 'gamma')"]),
    ([], {}, {'tag': ('alpha', 'alpha')}, {}, ["tag=('alpha', 'alpha')"]),
    (['alpha', 'alpha'], {}, {'tag': ('alpha', 'alpha')}, {}, ["tag=('alpha', 'alpha')"]),
    (['alpha'], {'APP_TAG': 'alpha alpha'}, {}, {}, ["tag=('alpha',)"]),
    (['alpha', 'beta', 'gamma'], {'APP_TAG': 'alpha beta gamma'}, {}, {}, ["tag=('alpha', 'beta', 'gamma')"]),
    (['alpha', 'alpha'], {'APP_TAG': 'alpha'}, {}, {}, ["tag=('alpha', 'alpha')"]),
    (['alpha', 'alpha'], {'APP_TAG': 'alpha'}, {'tag': ('alpha',)}, {}, ["tag=('alpha', 'alpha')"]),
    ([], {}, {'tag': ('alpha',)}, {}, ["tag=('alpha',)"]),
    (['alpha', 'beta', 'gamma'], {'APP_TAG': 'alpha beta gamma'}, {'tag': ('alpha', 'alpha')}, {}, ["tag=('alpha', 'beta', 'gamma')"]),
    (['alpha', 'alpha'], {}, {'tag': ('alpha',)}, {}, ["tag=('alpha', 'alpha')"]),
    ([], {'APP_TAG': 'alpha'}, {'tag': ('alpha',)}, {}, ["tag=('alpha',)"]),
    ([], {'APP_TAG': 'alpha'}, {'tag': ('alpha', 'alpha')}, {}, ["tag=('alpha',)"]),
    (['alpha', 'beta', 'gamma'], {}, {'tag': ('alpha', 'beta', 'gamma')}, {}, ["tag=('alpha', 'beta', 'gamma')"]),
    ([], {'APP_TAG': 'alpha'}, {'tag': ('alpha', 'beta', 'gamma')}, {}, ["tag=('alpha',)"]),
    (['alpha', 'alpha'], {'APP_TAG': 'alpha beta gamma'}, {'tag': ('alpha', 'alpha')}, {}, ["tag=('alpha', 'alpha')"]),
    ([], {'APP_TAG': 'alpha beta gamma'}, {'tag': ('alpha', 'beta', 'gamma')}, {}, ["tag=('alpha', 'beta', 'gamma')"]),
    (['alpha', 'alpha'], {'APP_TAG': 'alpha alpha'}, {}, {}, ["tag=('alpha', 'alpha')"]),
    ([], {'APP_TAG': 'alpha alpha'}, {'tag': ('alpha', 'alpha')}, {}, ["tag=('alpha', 'alpha')"]),
    ([], {'APP_TAG': 'alpha beta gamma'}, {'tag': ('alpha',)}, {}, ["tag=('alpha', 'beta', 'gamma')"]),
    (['alpha', 'alpha'], {'APP_TAG': 'alpha beta gamma'}, {'tag': ('alpha',)}, {}, ["tag=('alpha', 'alpha')"]),
    (['alpha'], {'APP_TAG': 'alpha'}, {'tag': ('alpha', 'beta', 'gamma')}, {}, ["tag=('alpha',)"]),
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
