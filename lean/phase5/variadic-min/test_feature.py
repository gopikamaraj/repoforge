"""Feature tests for variadic-min, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ('APP_FILES',)


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.option('--name', **_default(defaults, 'name', 'anon'))
    @click.argument('files', nargs=-1, envvar='APP_FILES', **_default(defaults, 'files', None), **({} if plain else {'min_values': 2}))
    def cli(name, files):
        click.echo(f"name={name!r}")
        click.echo(f"files={files!r}")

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
    assert not any(out.startswith(('name=', 'files=')) for out in result.output.splitlines())


@rule('files_src', 'single-source', 'c001')
@rule('files_src', 'source-pair', 'c001')
@rule('files_min', 'min-n-1', 'c001')
@rule('files_cli', 'nargs', 'c001')
def test_files_src_cli_only_c001():
    result = invoke(['alpha'])
    expect_error(result, "Error: Invalid value for '[FILES]...': needs at least 2 values, got 1.")


@rule('files_src', 'single-source', 'c002')
@rule('files_src', 'source-pair', 'c002')
def test_files_src_env_only_c002():
    result = invoke([], env={'APP_FILES': 'alpha alpha'})
    expect_ok(result, ["name='anon'", "files=('alpha', 'alpha')"])


@rule('files_src', 'single-source', 'c003')
@rule('files_src', 'source-pair', 'c003')
def test_files_src_config_only_c003():
    result = invoke([], default_map={'files': ('alpha', 'beta', 'gamma')})
    expect_ok(result, ["name='anon'", "files=('alpha', 'beta', 'gamma')"])


@rule('files_src', 'single-source', 'c004')
@rule('files_cli', 'nargs', 'c004')
def test_files_src_default_only_c004():
    result = invoke([])
    expect_error(result, "Error: Invalid value for '[FILES]...': needs at least 2 values, got 0.")


@rule('files_src', 'source-pair', 'c005')
def test_files_src_cli_and_env_c005():
    result = invoke(['alpha'], env={'APP_FILES': 'alpha alpha'})
    expect_error(result, "Error: Invalid value for '[FILES]...': needs at least 2 values, got 1.")


@rule('files_src', 'source-pair', 'c006')
def test_files_src_cli_and_config_c006():
    result = invoke(['alpha'], default_map={'files': ('alpha', 'beta', 'gamma')})
    expect_error(result, "Error: Invalid value for '[FILES]...': needs at least 2 values, got 1.")


@rule('files_src', 'source-pair', 'c007')
def test_files_src_env_and_config_c007():
    result = invoke([], env={'APP_FILES': 'alpha alpha'}, default_map={'files': ('alpha', 'beta', 'gamma')})
    expect_ok(result, ["name='anon'", "files=('alpha', 'alpha')"])


@rule('files_min', 'min-n', 'c008')
def test_files_min_min_2_items_c008():
    result = invoke(['alpha', 'alpha', 'alpha'])
    expect_ok(result, ["name='anon'", "files=('alpha', 'alpha', 'alpha')"])


@rule('files_min', 'min-n+1', 'c009')
def test_files_min_min_3_items_c009():
    result = invoke(['alpha', 'alpha', 'alpha', 'alpha', 'beta', 'gamma'])
    expect_ok(result, ["name='anon'", "files=('alpha', 'alpha', 'alpha', 'alpha', 'beta', 'gamma')"])


@rule('files_cli', 'nargs', 'c010')
def test_files_cli_cli_3_values_c010():
    result = invoke(['alpha', 'beta', 'gamma'])
    expect_ok(result, ["name='anon'", "files=('alpha', 'beta', 'gamma')"])


@rule('files_cli', 'nargs', 'c011')
def test_files_cli_env_2_values_c011():
    result = invoke([], env={'APP_FILES': 'alpha beta'})
    expect_ok(result, ["name='anon'", "files=('alpha', 'beta')"])


@rule('files_cli', 'nargs', 'c012')
def test_files_cli_env_empty_c012():
    result = invoke([], env={'APP_FILES': ''})
    expect_error(result, "Error: Invalid value for '[FILES]...': needs at least 2 values, got 0.")


@rule('files_cli', 'nargs', 'c013')
def test_files_cli_cli_and_env_c013():
    result = invoke(['gamma'], env={'APP_FILES': 'alpha beta'})
    expect_error(result, "Error: Invalid value for '[FILES]...': needs at least 2 values, got 1.")


@rule('files_src', 'guard', 'c014')
def test_guard_files_src_without_keyword_cli_only_c014():
    result = invoke(['alpha'], plain=True)
    expect_ok(result, ["name='anon'", "files=('alpha',)"])


@rule('files_src', 'guard', 'c015')
def test_guard_files_src_without_keyword_default_only_c015():
    result = invoke([], plain=True)
    expect_ok(result, ["name='anon'", 'files=()'])


@rule('files_src', 'guard', 'c016')
def test_guard_files_src_without_keyword_cli_and_env_c016():
    result = invoke(['alpha'], env={'APP_FILES': 'alpha alpha'}, plain=True)
    expect_ok(result, ["name='anon'", "files=('alpha',)"])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {'APP_FILES': 'alpha beta gamma'}, {'name': 'alpha'}, {'name': 'alpha'}, ["name='alpha'", "files=('alpha', 'beta', 'gamma')"]),
    (['alpha', 'alpha', '--name', 'alpha'], {}, {}, {'name': 'alpha'}, ["name='alpha'", "files=('alpha', 'alpha')"]),
    (['--name', 'alpha'], {}, {'files': ('alpha', 'alpha')}, {}, ["name='alpha'", "files=('alpha', 'alpha')"]),
    (['--name', 'alpha'], {}, {'files': ('alpha',)}, {}, "Error: Invalid value for '[FILES]...': needs at least 2 values, got 1."),
    ([], {'APP_FILES': 'alpha'}, {'name': 'alpha'}, {}, "Error: Invalid value for '[FILES]...': needs at least 2 values, got 1."),
    ([], {}, {'name': 'alpha', 'files': ('alpha', 'alpha')}, {}, ["name='alpha'", "files=('alpha', 'alpha')"]),
    ([], {}, {'files': ('alpha',)}, {}, "Error: Invalid value for '[FILES]...': needs at least 2 values, got 1."),
    (['alpha', 'alpha'], {}, {}, {}, ["name='anon'", "files=('alpha', 'alpha')"]),
    ([], {'APP_FILES': 'alpha beta gamma'}, {}, {'name': 'alpha'}, ["name='alpha'", "files=('alpha', 'beta', 'gamma')"]),
    ([], {}, {}, {}, "Error: Invalid value for '[FILES]...': needs at least 2 values, got 0."),
    ([], {}, {}, {'name': 'alpha'}, "Error: Invalid value for '[FILES]...': needs at least 2 values, got 0."),
    (['alpha', 'beta', 'gamma', '--name', 'alpha'], {}, {}, {'name': 'alpha'}, ["name='alpha'", "files=('alpha', 'beta', 'gamma')"]),
    ([], {}, {'files': ('alpha',)}, {'name': 'alpha'}, "Error: Invalid value for '[FILES]...': needs at least 2 values, got 1."),
    (['--name', 'alpha'], {}, {}, {}, "Error: Invalid value for '[FILES]...': needs at least 2 values, got 0."),
    (['alpha'], {}, {'name': 'alpha'}, {}, "Error: Invalid value for '[FILES]...': needs at least 2 values, got 1."),
    ([], {}, {'files': ('alpha', 'alpha')}, {}, ["name='anon'", "files=('alpha', 'alpha')"]),
    (['alpha', '--name', 'alpha'], {}, {}, {}, "Error: Invalid value for '[FILES]...': needs at least 2 values, got 1."),
    (['--name', 'alpha'], {'APP_FILES': 'alpha alpha'}, {}, {}, ["name='alpha'", "files=('alpha', 'alpha')"]),
    (['--name', 'alpha'], {'APP_FILES': 'alpha alpha'}, {}, {'name': 'alpha'}, ["name='alpha'", "files=('alpha', 'alpha')"]),
    (['--name', 'alpha'], {}, {}, {'name': 'alpha'}, "Error: Invalid value for '[FILES]...': needs at least 2 values, got 0."),
    (['alpha', 'alpha', '--name', 'alpha'], {'APP_FILES': 'alpha beta gamma'}, {}, {}, ["name='alpha'", "files=('alpha', 'alpha')"]),
    (['alpha', 'beta', 'gamma'], {}, {}, {}, ["name='anon'", "files=('alpha', 'beta', 'gamma')"]),
    (['alpha', 'beta', 'gamma'], {}, {'name': 'alpha'}, {'name': 'alpha'}, ["name='alpha'", "files=('alpha', 'beta', 'gamma')"]),
    ([], {'APP_FILES': 'alpha beta gamma'}, {'name': 'alpha'}, {}, ["name='alpha'", "files=('alpha', 'beta', 'gamma')"]),
    (['alpha', 'alpha'], {}, {'name': 'alpha', 'files': ('alpha', 'beta', 'gamma')}, {}, ["name='alpha'", "files=('alpha', 'alpha')"]),
    ([], {'APP_FILES': 'alpha alpha'}, {'files': ('alpha',)}, {}, ["name='anon'", "files=('alpha', 'alpha')"]),
    (['alpha', 'beta', 'gamma', '--name', 'alpha'], {}, {}, {}, ["name='alpha'", "files=('alpha', 'beta', 'gamma')"]),
    ([], {'APP_FILES': 'alpha alpha'}, {}, {}, ["name='anon'", "files=('alpha', 'alpha')"]),
    (['--name', 'alpha'], {}, {'name': 'alpha'}, {'name': 'alpha'}, "Error: Invalid value for '[FILES]...': needs at least 2 values, got 0."),
    (['alpha', 'beta', 'gamma', '--name', 'alpha'], {}, {'name': 'alpha'}, {}, ["name='alpha'", "files=('alpha', 'beta', 'gamma')"]),
    (['alpha', 'beta', 'gamma', '--name', 'alpha'], {'APP_FILES': 'alpha beta gamma'}, {'files': ('alpha', 'alpha')}, {}, ["name='alpha'", "files=('alpha', 'beta', 'gamma')"]),
    (['--name', 'alpha', 'alpha'], {}, {'name': 'alpha'}, {'name': 'alpha'}, "Error: Invalid value for '[FILES]...': needs at least 2 values, got 1."),
    (['--name', 'alpha'], {}, {'files': ('alpha', 'alpha'), 'name': 'alpha'}, {'name': 'alpha'}, ["name='alpha'", "files=('alpha', 'alpha')"]),
    (['alpha', 'beta', 'gamma'], {}, {'files': ('alpha', 'beta', 'gamma'), 'name': 'alpha'}, {}, ["name='alpha'", "files=('alpha', 'beta', 'gamma')"]),
    (['alpha', 'beta', 'gamma', '--name', 'alpha'], {'APP_FILES': 'alpha'}, {}, {}, ["name='alpha'", "files=('alpha', 'beta', 'gamma')"]),
    ([], {}, {'files': ('alpha', 'alpha'), 'name': 'alpha'}, {'name': 'alpha'}, ["name='alpha'", "files=('alpha', 'alpha')"]),
    ([], {}, {'files': ('alpha', 'beta', 'gamma')}, {}, ["name='anon'", "files=('alpha', 'beta', 'gamma')"]),
    (['--name', 'alpha', 'alpha', 'beta', 'gamma'], {}, {}, {}, ["name='alpha'", "files=('alpha', 'beta', 'gamma')"]),
    (['--name', 'alpha', 'alpha', 'alpha'], {}, {}, {}, ["name='alpha'", "files=('alpha', 'alpha')"]),
    (['alpha'], {}, {'name': 'alpha'}, {'name': 'alpha'}, "Error: Invalid value for '[FILES]...': needs at least 2 values, got 1."),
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
