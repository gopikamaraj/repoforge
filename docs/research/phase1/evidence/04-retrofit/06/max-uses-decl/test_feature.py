"""Feature tests for max-uses-decl, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ('APP_TAGS',)


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.option('-t', '--tag', multiple=True, envvar='APP_TAGS', **_default(defaults, 'tag', None), **({} if plain else {'max_uses': 3, 'min_uses': 2}))
    @click.option('--name', **_default(defaults, 'name', None))
    def cli(tag, name):
        click.echo(f"tag={tag!r}")
        click.echo(f"name={name!r}")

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
    assert not any(out.startswith(('tag=', 'name=')) for out in result.output.splitlines())


@rule('tag_src', 'single-source', 'c001')
@rule('tag_min', 'min-n-1', 'c001')
def test_tag_src_cli_only_c001():
    result = invoke(['--tag', 'alpha'])
    expect_error(result, "Error: Invalid value for '-t' / '--tag': got 1 values, but at least 2 are required.")


@rule('tag_src', 'single-source', 'c002')
def test_tag_src_env_only_c002():
    result = invoke([], env={'APP_TAGS': 'alpha'})
    expect_error(result, "Error: Invalid value for '-t' / '--tag': got 1 values, but at least 2 are required.")


@rule('tag_src', 'single-source', 'c003')
def test_tag_src_config_only_c003():
    result = invoke([], default_map={'tag': ('alpha',)})
    expect_error(result, "Error: Invalid value for '-t' / '--tag': got 1 values, but at least 2 are required.")


@rule('tag_src', 'source-pair', 'c004')
def test_tag_src_cli_and_env_c004():
    result = invoke(['--tag', 'alpha'], env={'APP_TAGS': 'alpha'})
    expect_error(result, "Error: Invalid value for '-t' / '--tag': got 1 values, but at least 2 are required.")


@rule('tag_src', 'source-pair', 'c005')
def test_tag_src_cli_and_config_c005():
    result = invoke(['--tag', 'alpha'], default_map={'tag': ('alpha',)})
    expect_error(result, "Error: Invalid value for '-t' / '--tag': got 1 values, but at least 2 are required.")


@rule('tag_src', 'source-pair', 'c006')
def test_tag_src_cli_and_default_c006():
    result = invoke(['--tag', 'alpha'], defaults={'tag': ('alpha',)})
    expect_error(result, "Error: Invalid value for '-t' / '--tag': got 1 values, but at least 2 are required.")


@rule('tag_src', 'source-pair', 'c007')
def test_tag_src_env_and_config_c007():
    result = invoke([], env={'APP_TAGS': 'alpha'}, default_map={'tag': ('alpha',)})
    expect_error(result, "Error: Invalid value for '-t' / '--tag': got 1 values, but at least 2 are required.")


@rule('tag_src', 'source-pair', 'c008')
def test_tag_src_env_and_default_c008():
    result = invoke([], env={'APP_TAGS': 'alpha'}, defaults={'tag': ('alpha',)})
    expect_error(result, "Error: Invalid value for '-t' / '--tag': got 1 values, but at least 2 are required.")


@rule('tag_src', 'source-pair', 'c009')
def test_tag_src_config_and_default_c009():
    result = invoke([], default_map={'tag': ('alpha',)}, defaults={'tag': ('alpha',)})
    expect_error(result, "Error: Invalid value for '-t' / '--tag': got 1 values, but at least 2 are required.")


@rule('tag_uses', 'max-1', 'c010')
@rule('tag_min', 'min-n', 'c010')
def test_tag_uses_2_uses_c010():
    result = invoke(['--tag', 'alpha', '--tag', 'alpha'])
    expect_ok(result, ["tag=('alpha', 'alpha')", 'name=None'])


@rule('tag_uses', 'env-uses', 'c011')
def test_tag_uses_2_uses_from_env_c011():
    result = invoke([], env={'APP_TAGS': 'alpha alpha'})
    expect_ok(result, ["tag=('alpha', 'alpha')", 'name=None'])


@rule('tag_uses', 'max', 'c012')
@rule('tag_min', 'min-n+1', 'c012')
def test_tag_uses_3_uses_c012():
    result = invoke(['--tag', 'alpha', '--tag', 'alpha', '--tag', 'alpha'])
    expect_ok(result, ["tag=('alpha', 'alpha', 'alpha')", 'name=None'])


@rule('tag_uses', 'env-uses', 'c013')
def test_tag_uses_3_uses_from_env_c013():
    result = invoke([], env={'APP_TAGS': 'alpha alpha alpha'})
    expect_ok(result, ["tag=('alpha', 'alpha', 'alpha')", 'name=None'])


@rule('tag_uses', 'max+1', 'c014')
def test_tag_uses_4_uses_c014():
    result = invoke(['--tag', 'alpha', '--tag', 'alpha', '--tag', 'alpha', '--tag', 'alpha'])
    expect_error(result, "Error: Option '-t' / '--tag' was used 4 times; at most 3 are allowed.")


@rule('tag_uses', 'env-uses', 'c015')
def test_tag_uses_4_uses_from_env_c015():
    result = invoke([], env={'APP_TAGS': 'alpha alpha alpha alpha'})
    expect_error(result, "Error: Option '-t' / '--tag' was used 4 times; at most 3 are allowed.")


@rule('tag_src', 'guard', 'c016')
def test_guard_tag_src_without_keyword_cli_only_c016():
    result = invoke(['--tag', 'alpha'], plain=True)
    expect_ok(result, ["tag=('alpha',)", 'name=None'])


@rule('tag_src', 'guard', 'c017')
def test_guard_tag_src_without_keyword_env_only_c017():
    result = invoke([], env={'APP_TAGS': 'alpha'}, plain=True)
    expect_ok(result, ["tag=('alpha',)", 'name=None'])


@rule('tag_src', 'guard', 'c018')
def test_guard_tag_src_without_keyword_config_only_c018():
    result = invoke([], default_map={'tag': ('alpha',)}, plain=True)
    expect_ok(result, ["tag=('alpha',)", 'name=None'])


@rule('max_uses_positive', 'declaration', 'd001')
def test_declaration_max_uses_positive_violates_d001():
    with pytest.raises(ValueError) as exc:
        click.Option(['--opt'], multiple=True, max_uses=0)
    assert str(exc.value) == 'max_uses must be at least 1, got 0.'


@rule('max_uses_positive', 'declaration', 'd002')
def test_declaration_max_uses_positive_without_max_uses_d002():
    click.Option(['--opt'], multiple=True, max_uses=1)


@rule('min_not_above_max', 'declaration', 'd003')
def test_declaration_min_not_above_max_violates_d003():
    with pytest.raises(ValueError) as exc:
        click.Option(['--opt'], multiple=True, max_uses=1, min_uses=2)
    assert str(exc.value) == 'min_uses (2) cannot be greater than max_uses (1).'


@rule('min_not_above_max', 'declaration', 'd004')
def test_declaration_min_not_above_max_without_min_uses_d004():
    click.Option(['--opt'], multiple=True, max_uses=1, min_uses=1)


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {'APP_TAGS': 'alpha'}, {'tag': ('alpha', 'alpha')}, {}, "Error: Invalid value for '-t' / '--tag': got 1 values, but at least 2 are required."),
    (['--name', 'alpha', '--tag', 'alpha', '--tag', 'alpha'], {}, {}, {'name': 'alpha'}, ["tag=('alpha', 'alpha')", "name='alpha'"]),
    (['--tag', 'alpha'], {'APP_TAGS': 'alpha alpha'}, {}, {'tag': ('alpha', 'alpha', 'alpha')}, "Error: Invalid value for '-t' / '--tag': got 1 values, but at least 2 are required."),
    (['--tag', 'alpha', '--tag', 'alpha', '--tag', 'alpha', '--name', 'alpha'], {}, {'name': 'alpha'}, {}, ["tag=('alpha', 'alpha', 'alpha')", "name='alpha'"]),
    ([], {}, {'name': 'alpha'}, {}, "Error: Invalid value for '-t' / '--tag': got 0 values, but at least 2 are required."),
    (['--name', 'alpha'], {}, {'tag': ('alpha', 'alpha', 'alpha')}, {'name': 'alpha'}, ["tag=('alpha', 'alpha', 'alpha')", "name='alpha'"]),
    ([], {}, {'tag': ('alpha', 'alpha', 'alpha')}, {'name': 'alpha'}, ["tag=('alpha', 'alpha', 'alpha')", "name='alpha'"]),
    (['--name', 'alpha'], {}, {}, {}, "Error: Invalid value for '-t' / '--tag': got 0 values, but at least 2 are required."),
    ([], {}, {}, {}, "Error: Invalid value for '-t' / '--tag': got 0 values, but at least 2 are required."),
    ([], {}, {'tag': ('alpha', 'alpha', 'alpha')}, {'tag': ('alpha', 'alpha'), 'name': 'alpha'}, ["tag=('alpha', 'alpha', 'alpha')", "name='alpha'"]),
    (['--name', 'alpha'], {}, {'name': 'alpha'}, {}, "Error: Invalid value for '-t' / '--tag': got 0 values, but at least 2 are required."),
    (['--tag', 'alpha', '--tag', 'alpha'], {}, {'tag': ('alpha', 'alpha', 'alpha'), 'name': 'alpha'}, {}, ["tag=('alpha', 'alpha')", "name='alpha'"]),
    ([], {}, {'tag': ('alpha', 'alpha', 'alpha'), 'name': 'alpha'}, {}, ["tag=('alpha', 'alpha', 'alpha')", "name='alpha'"]),
    (['--tag', 'alpha', '--tag', 'alpha', '--name', 'alpha'], {}, {}, {}, ["tag=('alpha', 'alpha')", "name='alpha'"]),
    (['--name', 'alpha', '--tag', 'alpha', '--tag', 'alpha', '--tag', 'alpha'], {'APP_TAGS': 'alpha alpha'}, {'name': 'alpha', 'tag': ('alpha',)}, {'name': 'alpha'}, ["tag=('alpha', 'alpha', 'alpha')", "name='alpha'"]),
    (['--tag', 'alpha', '--tag', 'alpha'], {}, {}, {'name': 'alpha'}, ["tag=('alpha', 'alpha')", "name='alpha'"]),
    (['--name', 'alpha'], {}, {}, {'name': 'alpha'}, "Error: Invalid value for '-t' / '--tag': got 0 values, but at least 2 are required."),
    (['--name', 'alpha'], {}, {}, {'tag': ('alpha', 'alpha', 'alpha')}, ["tag=('alpha', 'alpha', 'alpha')", "name='alpha'"]),
    (['--tag', 'alpha', '--tag', 'alpha', '--tag', 'alpha'], {}, {'tag': ('alpha', 'alpha', 'alpha')}, {}, ["tag=('alpha', 'alpha', 'alpha')", 'name=None']),
    (['--tag', 'alpha', '--tag', 'alpha'], {'APP_TAGS': 'alpha'}, {'name': 'alpha'}, {}, ["tag=('alpha', 'alpha')", "name='alpha'"]),
    ([], {'APP_TAGS': 'alpha alpha'}, {}, {'name': 'alpha'}, ["tag=('alpha', 'alpha')", "name='alpha'"]),
    ([], {'APP_TAGS': 'alpha alpha alpha'}, {'tag': ('alpha', 'alpha')}, {'tag': ('alpha', 'alpha', 'alpha')}, ["tag=('alpha', 'alpha', 'alpha')", 'name=None']),
    (['--tag', 'alpha', '--tag', 'alpha', '--tag', 'alpha'], {}, {}, {}, ["tag=('alpha', 'alpha', 'alpha')", 'name=None']),
    (['--tag', 'alpha'], {'APP_TAGS': 'alpha'}, {}, {'name': 'alpha'}, "Error: Invalid value for '-t' / '--tag': got 1 values, but at least 2 are required."),
    (['--tag', 'alpha'], {}, {}, {'name': 'alpha'}, "Error: Invalid value for '-t' / '--tag': got 1 values, but at least 2 are required."),
    (['--tag', 'alpha', '--name', 'alpha'], {}, {'name': 'alpha'}, {}, "Error: Invalid value for '-t' / '--tag': got 1 values, but at least 2 are required."),
    (['--tag', 'alpha', '--tag', 'alpha', '--tag', 'alpha'], {}, {'name': 'alpha'}, {'tag': ('alpha',)}, ["tag=('alpha', 'alpha', 'alpha')", "name='alpha'"]),
    ([], {'APP_TAGS': 'alpha alpha alpha'}, {'name': 'alpha'}, {}, ["tag=('alpha', 'alpha', 'alpha')", "name='alpha'"]),
    (['--tag', 'alpha', '--name', 'alpha'], {}, {}, {}, "Error: Invalid value for '-t' / '--tag': got 1 values, but at least 2 are required."),
    (['--name', 'alpha', '--tag', 'alpha', '--tag', 'alpha', '--tag', 'alpha'], {'APP_TAGS': 'alpha'}, {}, {}, ["tag=('alpha', 'alpha', 'alpha')", "name='alpha'"]),
    (['--name', 'alpha', '--tag', 'alpha', '--tag', 'alpha', '--tag', 'alpha'], {}, {'name': 'alpha'}, {'tag': ('alpha', 'alpha', 'alpha')}, ["tag=('alpha', 'alpha', 'alpha')", "name='alpha'"]),
    ([], {}, {'tag': ('alpha', 'alpha')}, {}, ["tag=('alpha', 'alpha')", 'name=None']),
    (['--tag', 'alpha', '--tag', 'alpha'], {}, {}, {}, ["tag=('alpha', 'alpha')", 'name=None']),
    (['--tag', 'alpha'], {}, {'tag': ('alpha', 'alpha')}, {}, "Error: Invalid value for '-t' / '--tag': got 1 values, but at least 2 are required."),
    (['--name', 'alpha'], {'APP_TAGS': 'alpha alpha alpha'}, {}, {'tag': ('alpha',)}, ["tag=('alpha', 'alpha', 'alpha')", "name='alpha'"]),
    (['--name', 'alpha'], {}, {}, {'tag': ('alpha', 'alpha')}, ["tag=('alpha', 'alpha')", "name='alpha'"]),
    ([], {}, {}, {'tag': ('alpha', 'alpha', 'alpha')}, ["tag=('alpha', 'alpha', 'alpha')", 'name=None']),
    (['--tag', 'alpha', '--name', 'alpha'], {}, {}, {'name': 'alpha'}, "Error: Invalid value for '-t' / '--tag': got 1 values, but at least 2 are required."),
    (['--tag', 'alpha', '--tag', 'alpha', '--tag', 'alpha'], {'APP_TAGS': 'alpha alpha'}, {'name': 'alpha'}, {'name': 'alpha'}, ["tag=('alpha', 'alpha', 'alpha')", "name='alpha'"]),
    ([], {}, {'name': 'alpha'}, {'tag': ('alpha', 'alpha')}, ["tag=('alpha', 'alpha')", "name='alpha'"]),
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
