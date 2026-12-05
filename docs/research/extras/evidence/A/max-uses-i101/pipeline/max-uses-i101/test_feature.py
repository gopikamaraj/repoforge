"""Feature tests for max-uses-i101, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ('APP_PATH_FILE',)


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.option('-p', '--path-file', multiple=True, envvar='APP_PATH_FILE', **_default(defaults, 'path_file', None), **({} if plain else {'max_size': 5, 'size_floor': 4}))
    @click.option('--name', **_default(defaults, 'name', None))
    def cli(path_file, name):
        click.echo(f"path_file={path_file!r}")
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
    assert not any(out.startswith(('path_file=', 'name=')) for out in result.output.splitlines())


@rule('path_file_src', 'single-source', 'c001')
def test_path_file_src_cli_only_c001():
    result = invoke(['--path-file', 'alpha'])
    expect_error(result, "Error: Invalid value for '-p' / '--path-file': got 1 characters or items, but at least 4 are required.")


@rule('path_file_src', 'single-source', 'c002')
def test_path_file_src_env_only_c002():
    result = invoke([], env={'APP_PATH_FILE': 'alpha'})
    expect_error(result, "Error: Invalid value for '-p' / '--path-file': got 1 characters or items, but at least 4 are required.")


@rule('path_file_src', 'single-source', 'c003')
def test_path_file_src_config_only_c003():
    result = invoke([], default_map={'path_file': ('alpha',)})
    expect_error(result, "Error: Invalid value for '-p' / '--path-file': got 1 characters or items, but at least 4 are required.")


@rule('path_file_src', 'source-pair', 'c004')
def test_path_file_src_cli_and_env_c004():
    result = invoke(['--path-file', 'alpha'], env={'APP_PATH_FILE': 'alpha'})
    expect_error(result, "Error: Invalid value for '-p' / '--path-file': got 1 characters or items, but at least 4 are required.")


@rule('path_file_src', 'source-pair', 'c005')
def test_path_file_src_cli_and_config_c005():
    result = invoke(['--path-file', 'alpha'], default_map={'path_file': ('alpha',)})
    expect_error(result, "Error: Invalid value for '-p' / '--path-file': got 1 characters or items, but at least 4 are required.")


@rule('path_file_src', 'source-pair', 'c006')
def test_path_file_src_cli_and_default_c006():
    result = invoke(['--path-file', 'alpha'], defaults={'path_file': ('alpha',)})
    expect_error(result, "Error: Invalid value for '-p' / '--path-file': got 1 characters or items, but at least 4 are required.")


@rule('path_file_src', 'source-pair', 'c007')
def test_path_file_src_env_and_config_c007():
    result = invoke([], env={'APP_PATH_FILE': 'alpha'}, default_map={'path_file': ('alpha',)})
    expect_error(result, "Error: Invalid value for '-p' / '--path-file': got 1 characters or items, but at least 4 are required.")


@rule('path_file_src', 'source-pair', 'c008')
def test_path_file_src_env_and_default_c008():
    result = invoke([], env={'APP_PATH_FILE': 'alpha'}, defaults={'path_file': ('alpha',)})
    expect_error(result, "Error: Invalid value for '-p' / '--path-file': got 1 characters or items, but at least 4 are required.")


@rule('path_file_src', 'source-pair', 'c009')
def test_path_file_src_config_and_default_c009():
    result = invoke([], default_map={'path_file': ('alpha',)}, defaults={'path_file': ('alpha',)})
    expect_error(result, "Error: Invalid value for '-p' / '--path-file': got 1 characters or items, but at least 4 are required.")


@rule('path_file_uses', 'max-1', 'c010')
@rule('path_file_min', 'min-n', 'c010')
def test_path_file_uses_4_uses_c010():
    result = invoke(['--path-file', 'alpha', '--path-file', 'alpha', '--path-file', 'alpha', '--path-file', 'alpha'])
    expect_ok(result, ["path_file=('alpha', 'alpha', 'alpha', 'alpha')", 'name=None'])


@rule('path_file_uses', 'env-uses', 'c011')
def test_path_file_uses_4_uses_from_env_c011():
    result = invoke([], env={'APP_PATH_FILE': 'alpha alpha alpha alpha'})
    expect_ok(result, ["path_file=('alpha', 'alpha', 'alpha', 'alpha')", 'name=None'])


@rule('path_file_uses', 'max', 'c012')
@rule('path_file_min', 'min-n+1', 'c012')
def test_path_file_uses_5_uses_c012():
    result = invoke(['--path-file', 'alpha', '--path-file', 'alpha', '--path-file', 'alpha', '--path-file', 'alpha', '--path-file', 'alpha'])
    expect_ok(result, ["path_file=('alpha', 'alpha', 'alpha', 'alpha', 'alpha')", 'name=None'])


@rule('path_file_uses', 'env-uses', 'c013')
def test_path_file_uses_5_uses_from_env_c013():
    result = invoke([], env={'APP_PATH_FILE': 'alpha alpha alpha alpha alpha'})
    expect_ok(result, ["path_file=('alpha', 'alpha', 'alpha', 'alpha', 'alpha')", 'name=None'])


@rule('path_file_uses', 'max+1', 'c014')
def test_path_file_uses_6_uses_c014():
    result = invoke(['--path-file', 'alpha', '--path-file', 'alpha', '--path-file', 'alpha', '--path-file', 'alpha', '--path-file', 'alpha', '--path-file', 'alpha'])
    expect_error(result, 'Error: got 6 characters or items, but at most 5 are allowed.')


@rule('path_file_uses', 'env-uses', 'c015')
def test_path_file_uses_6_uses_from_env_c015():
    result = invoke([], env={'APP_PATH_FILE': 'alpha alpha alpha alpha alpha alpha'})
    expect_error(result, 'Error: got 6 characters or items, but at most 5 are allowed.')


@rule('path_file_min', 'min-n-1', 'c016')
def test_path_file_min_min_3_items_c016():
    result = invoke(['--path-file', 'alpha', '--path-file', 'alpha', '--path-file', 'alpha'])
    expect_error(result, "Error: Invalid value for '-p' / '--path-file': got 3 characters or items, but at least 4 are required.")


@rule('path_file_src', 'guard', 'c017')
def test_guard_path_file_src_without_keyword_cli_only_c017():
    result = invoke(['--path-file', 'alpha'], plain=True)
    expect_ok(result, ["path_file=('alpha',)", 'name=None'])


@rule('path_file_src', 'guard', 'c018')
def test_guard_path_file_src_without_keyword_env_only_c018():
    result = invoke([], env={'APP_PATH_FILE': 'alpha'}, plain=True)
    expect_ok(result, ["path_file=('alpha',)", 'name=None'])


@rule('path_file_src', 'guard', 'c019')
def test_guard_path_file_src_without_keyword_config_only_c019():
    result = invoke([], default_map={'path_file': ('alpha',)}, plain=True)
    expect_ok(result, ["path_file=('alpha',)", 'name=None'])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {'APP_PATH_FILE': 'alpha'}, {'path_file': ('alpha', 'alpha')}, {}, "Error: Invalid value for '-p' / '--path-file': got 1 characters or items, but at least 4 are required."),
    (['--name', 'alpha', '--path-file', 'alpha', '--path-file', 'alpha'], {}, {}, {'name': 'alpha'}, "Error: Invalid value for '-p' / '--path-file': got 2 characters or items, but at least 4 are required."),
    (['--path-file', 'alpha'], {'APP_PATH_FILE': 'alpha alpha'}, {}, {'path_file': ('alpha', 'alpha', 'alpha')}, "Error: Invalid value for '-p' / '--path-file': got 1 characters or items, but at least 4 are required."),
    (['--path-file', 'alpha', '--path-file', 'alpha', '--path-file', 'alpha', '--name', 'alpha'], {}, {'name': 'alpha'}, {}, "Error: Invalid value for '-p' / '--path-file': got 3 characters or items, but at least 4 are required."),
    ([], {}, {'name': 'alpha'}, {}, "Error: Invalid value for '-p' / '--path-file': got 0 characters or items, but at least 4 are required."),
    (['--name', 'alpha'], {}, {'path_file': ('alpha', 'alpha', 'alpha')}, {'name': 'alpha'}, "Error: Invalid value for '-p' / '--path-file': got 3 characters or items, but at least 4 are required."),
    ([], {}, {'path_file': ('alpha', 'alpha', 'alpha')}, {'name': 'alpha'}, "Error: Invalid value for '-p' / '--path-file': got 3 characters or items, but at least 4 are required."),
    (['--name', 'alpha'], {}, {}, {}, "Error: Invalid value for '-p' / '--path-file': got 0 characters or items, but at least 4 are required."),
    ([], {}, {}, {}, "Error: Invalid value for '-p' / '--path-file': got 0 characters or items, but at least 4 are required."),
    ([], {}, {'path_file': ('alpha', 'alpha', 'alpha')}, {'path_file': ('alpha', 'alpha'), 'name': 'alpha'}, "Error: Invalid value for '-p' / '--path-file': got 3 characters or items, but at least 4 are required."),
    (['--name', 'alpha'], {}, {'name': 'alpha'}, {}, "Error: Invalid value for '-p' / '--path-file': got 0 characters or items, but at least 4 are required."),
    (['--path-file', 'alpha', '--path-file', 'alpha'], {}, {'path_file': ('alpha', 'alpha', 'alpha'), 'name': 'alpha'}, {}, "Error: Invalid value for '-p' / '--path-file': got 2 characters or items, but at least 4 are required."),
    ([], {}, {'path_file': ('alpha', 'alpha', 'alpha'), 'name': 'alpha'}, {}, "Error: Invalid value for '-p' / '--path-file': got 3 characters or items, but at least 4 are required."),
    (['--path-file', 'alpha', '--path-file', 'alpha', '--name', 'alpha'], {}, {}, {}, "Error: Invalid value for '-p' / '--path-file': got 2 characters or items, but at least 4 are required."),
    (['--name', 'alpha', '--path-file', 'alpha', '--path-file', 'alpha', '--path-file', 'alpha'], {'APP_PATH_FILE': 'alpha alpha'}, {'name': 'alpha', 'path_file': ('alpha',)}, {'name': 'alpha'}, "Error: Invalid value for '-p' / '--path-file': got 3 characters or items, but at least 4 are required."),
    (['--path-file', 'alpha', '--path-file', 'alpha'], {}, {}, {'name': 'alpha'}, "Error: Invalid value for '-p' / '--path-file': got 2 characters or items, but at least 4 are required."),
    (['--name', 'alpha'], {}, {}, {'name': 'alpha'}, "Error: Invalid value for '-p' / '--path-file': got 0 characters or items, but at least 4 are required."),
    (['--name', 'alpha'], {}, {}, {'path_file': ('alpha', 'alpha', 'alpha')}, "Error: Invalid value for '-p' / '--path-file': got 3 characters or items, but at least 4 are required."),
    (['--path-file', 'alpha', '--path-file', 'alpha', '--path-file', 'alpha'], {}, {'path_file': ('alpha', 'alpha', 'alpha')}, {}, "Error: Invalid value for '-p' / '--path-file': got 3 characters or items, but at least 4 are required."),
    (['--path-file', 'alpha', '--path-file', 'alpha'], {'APP_PATH_FILE': 'alpha'}, {'name': 'alpha'}, {}, "Error: Invalid value for '-p' / '--path-file': got 2 characters or items, but at least 4 are required."),
    ([], {'APP_PATH_FILE': 'alpha alpha'}, {}, {'name': 'alpha'}, "Error: Invalid value for '-p' / '--path-file': got 2 characters or items, but at least 4 are required."),
    ([], {'APP_PATH_FILE': 'alpha alpha alpha'}, {'path_file': ('alpha', 'alpha')}, {'path_file': ('alpha', 'alpha', 'alpha')}, "Error: Invalid value for '-p' / '--path-file': got 3 characters or items, but at least 4 are required."),
    (['--path-file', 'alpha', '--path-file', 'alpha', '--path-file', 'alpha'], {}, {}, {}, "Error: Invalid value for '-p' / '--path-file': got 3 characters or items, but at least 4 are required."),
    (['--path-file', 'alpha'], {'APP_PATH_FILE': 'alpha'}, {}, {'name': 'alpha'}, "Error: Invalid value for '-p' / '--path-file': got 1 characters or items, but at least 4 are required."),
    (['--path-file', 'alpha'], {}, {}, {'name': 'alpha'}, "Error: Invalid value for '-p' / '--path-file': got 1 characters or items, but at least 4 are required."),
    (['--path-file', 'alpha', '--name', 'alpha'], {}, {'name': 'alpha'}, {}, "Error: Invalid value for '-p' / '--path-file': got 1 characters or items, but at least 4 are required."),
    (['--path-file', 'alpha', '--path-file', 'alpha', '--path-file', 'alpha'], {}, {'name': 'alpha'}, {'path_file': ('alpha',)}, "Error: Invalid value for '-p' / '--path-file': got 3 characters or items, but at least 4 are required."),
    ([], {'APP_PATH_FILE': 'alpha alpha alpha'}, {'name': 'alpha'}, {}, "Error: Invalid value for '-p' / '--path-file': got 3 characters or items, but at least 4 are required."),
    (['--path-file', 'alpha', '--name', 'alpha'], {}, {}, {}, "Error: Invalid value for '-p' / '--path-file': got 1 characters or items, but at least 4 are required."),
    (['--name', 'alpha', '--path-file', 'alpha', '--path-file', 'alpha', '--path-file', 'alpha'], {'APP_PATH_FILE': 'alpha'}, {}, {}, "Error: Invalid value for '-p' / '--path-file': got 3 characters or items, but at least 4 are required."),
    (['--name', 'alpha', '--path-file', 'alpha', '--path-file', 'alpha', '--path-file', 'alpha'], {}, {'name': 'alpha'}, {'path_file': ('alpha', 'alpha', 'alpha')}, "Error: Invalid value for '-p' / '--path-file': got 3 characters or items, but at least 4 are required."),
    ([], {}, {'path_file': ('alpha', 'alpha')}, {}, "Error: Invalid value for '-p' / '--path-file': got 2 characters or items, but at least 4 are required."),
    (['--path-file', 'alpha', '--path-file', 'alpha'], {}, {}, {}, "Error: Invalid value for '-p' / '--path-file': got 2 characters or items, but at least 4 are required."),
    (['--path-file', 'alpha'], {}, {'path_file': ('alpha', 'alpha')}, {}, "Error: Invalid value for '-p' / '--path-file': got 1 characters or items, but at least 4 are required."),
    (['--name', 'alpha'], {'APP_PATH_FILE': 'alpha alpha alpha'}, {}, {'path_file': ('alpha',)}, "Error: Invalid value for '-p' / '--path-file': got 3 characters or items, but at least 4 are required."),
    (['--name', 'alpha'], {}, {}, {'path_file': ('alpha', 'alpha')}, "Error: Invalid value for '-p' / '--path-file': got 2 characters or items, but at least 4 are required."),
    ([], {}, {}, {'path_file': ('alpha', 'alpha', 'alpha')}, "Error: Invalid value for '-p' / '--path-file': got 3 characters or items, but at least 4 are required."),
    (['--path-file', 'alpha', '--name', 'alpha'], {}, {}, {'name': 'alpha'}, "Error: Invalid value for '-p' / '--path-file': got 1 characters or items, but at least 4 are required."),
    (['--path-file', 'alpha', '--path-file', 'alpha', '--path-file', 'alpha'], {'APP_PATH_FILE': 'alpha alpha'}, {'name': 'alpha'}, {'name': 'alpha'}, "Error: Invalid value for '-p' / '--path-file': got 3 characters or items, but at least 4 are required."),
    ([], {}, {'name': 'alpha'}, {'path_file': ('alpha', 'alpha')}, "Error: Invalid value for '-p' / '--path-file': got 2 characters or items, but at least 4 are required."),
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
