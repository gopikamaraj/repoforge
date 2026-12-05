"""Feature tests for r-1b0e19f5, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ('BAR', 'BAZ')


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.option('--foo', required=True, show_envvar=True, **_default(defaults, 'foo', None))
    @click.option('--bar', required=True, show_envvar=True, envvar='BAR', **_default(defaults, 'bar', None))
    @click.option('--baz', required=True, envvar='BAZ', **_default(defaults, 'baz', None))
    def cli(foo, bar, baz):
        click.echo(f"foo={foo!r}")
        click.echo(f"bar={bar!r}")
        click.echo(f"baz={baz!r}")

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
    assert not any(out.startswith(('foo=', 'bar=', 'baz=')) for out in result.output.splitlines())


@rule('foo_src', 'single-source', 'c001')
def test_foo_src_cli_only_c001():
    result = invoke(['--foo', 'alpha'])
    expect_error(result, "Error: Missing option '--bar' (env var: 'BAR').")


@rule('foo_src', 'single-source', 'c002')
def test_foo_src_config_only_c002():
    result = invoke([], default_map={'foo': 'alpha'})
    expect_error(result, "Error: Missing option '--bar' (env var: 'BAR').")


@rule('foo_src', 'single-source', 'c003')
def test_foo_src_default_only_c003():
    result = invoke([], defaults={'foo': 'alpha'})
    expect_error(result, "Error: Missing option '--bar' (env var: 'BAR').")


@rule('foo_src', 'source-pair', 'c004')
def test_foo_src_cli_and_config_c004():
    result = invoke(['--foo', 'alpha'], default_map={'foo': 'alpha'})
    expect_error(result, "Error: Missing option '--bar' (env var: 'BAR').")


@rule('foo_src', 'source-pair', 'c005')
def test_foo_src_cli_and_default_c005():
    result = invoke(['--foo', 'alpha'], defaults={'foo': 'alpha'})
    expect_error(result, "Error: Missing option '--bar' (env var: 'BAR').")


@rule('foo_src', 'source-pair', 'c006')
def test_foo_src_config_and_default_c006():
    result = invoke([], default_map={'foo': 'alpha'}, defaults={'foo': 'alpha'})
    expect_error(result, "Error: Missing option '--bar' (env var: 'BAR').")


@rule('bar_src', 'single-source', 'c007')
def test_bar_src_cli_only_c007():
    result = invoke(['--bar', 'alpha'])
    expect_error(result, "Error: Missing option '--foo'.")


@rule('bar_src', 'single-source', 'c008')
def test_bar_src_env_only_c008():
    result = invoke([], env={'BAR': 'alpha'})
    expect_error(result, "Error: Missing option '--foo'.")


@rule('bar_src', 'single-source', 'c009')
def test_bar_src_config_only_c009():
    result = invoke([], default_map={'bar': 'alpha'})
    expect_error(result, "Error: Missing option '--foo'.")


@rule('bar_src', 'single-source', 'c010')
def test_bar_src_default_only_c010():
    result = invoke([], defaults={'bar': 'alpha'})
    expect_error(result, "Error: Missing option '--foo'.")


@rule('bar_src', 'source-pair', 'c011')
def test_bar_src_cli_and_env_c011():
    result = invoke(['--bar', 'alpha'], env={'BAR': 'alpha'})
    expect_error(result, "Error: Missing option '--foo'.")


@rule('bar_src', 'source-pair', 'c012')
def test_bar_src_cli_and_config_c012():
    result = invoke(['--bar', 'alpha'], default_map={'bar': 'alpha'})
    expect_error(result, "Error: Missing option '--foo'.")


@rule('bar_src', 'source-pair', 'c013')
def test_bar_src_cli_and_default_c013():
    result = invoke(['--bar', 'alpha'], defaults={'bar': 'alpha'})
    expect_error(result, "Error: Missing option '--foo'.")


@rule('bar_src', 'source-pair', 'c014')
def test_bar_src_env_and_config_c014():
    result = invoke([], env={'BAR': 'alpha'}, default_map={'bar': 'alpha'})
    expect_error(result, "Error: Missing option '--foo'.")


@rule('bar_src', 'source-pair', 'c015')
def test_bar_src_env_and_default_c015():
    result = invoke([], env={'BAR': 'alpha'}, defaults={'bar': 'alpha'})
    expect_error(result, "Error: Missing option '--foo'.")


@rule('bar_src', 'source-pair', 'c016')
def test_bar_src_config_and_default_c016():
    result = invoke([], default_map={'bar': 'alpha'}, defaults={'bar': 'alpha'})
    expect_error(result, "Error: Missing option '--foo'.")


@rule('baz_src', 'single-source', 'c017')
def test_baz_src_cli_only_c017():
    result = invoke(['--baz', 'alpha'])
    expect_error(result, "Error: Missing option '--foo'.")


@rule('baz_src', 'single-source', 'c018')
def test_baz_src_env_only_c018():
    result = invoke([], env={'BAZ': 'alpha'})
    expect_error(result, "Error: Missing option '--foo'.")


@rule('baz_src', 'single-source', 'c019')
def test_baz_src_config_only_c019():
    result = invoke([], default_map={'baz': 'alpha'})
    expect_error(result, "Error: Missing option '--foo'.")


@rule('baz_src', 'single-source', 'c020')
def test_baz_src_default_only_c020():
    result = invoke([], defaults={'baz': 'alpha'})
    expect_error(result, "Error: Missing option '--foo'.")


@rule('baz_src', 'source-pair', 'c021')
def test_baz_src_cli_and_env_c021():
    result = invoke(['--baz', 'alpha'], env={'BAZ': 'alpha'})
    expect_error(result, "Error: Missing option '--foo'.")


@rule('baz_src', 'source-pair', 'c022')
def test_baz_src_cli_and_config_c022():
    result = invoke(['--baz', 'alpha'], default_map={'baz': 'alpha'})
    expect_error(result, "Error: Missing option '--foo'.")


@rule('baz_src', 'source-pair', 'c023')
def test_baz_src_cli_and_default_c023():
    result = invoke(['--baz', 'alpha'], defaults={'baz': 'alpha'})
    expect_error(result, "Error: Missing option '--foo'.")


@rule('baz_src', 'source-pair', 'c024')
def test_baz_src_env_and_config_c024():
    result = invoke([], env={'BAZ': 'alpha'}, default_map={'baz': 'alpha'})
    expect_error(result, "Error: Missing option '--foo'.")


@rule('baz_src', 'source-pair', 'c025')
def test_baz_src_env_and_default_c025():
    result = invoke([], env={'BAZ': 'alpha'}, defaults={'baz': 'alpha'})
    expect_error(result, "Error: Missing option '--foo'.")


@rule('baz_src', 'source-pair', 'c026')
def test_baz_src_config_and_default_c026():
    result = invoke([], default_map={'baz': 'alpha'}, defaults={'baz': 'alpha'})
    expect_error(result, "Error: Missing option '--foo'.")


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {'BAR': 'alpha'}, {'baz': 'alpha'}, {'foo': 'alpha', 'bar': 'alpha'}, ["foo='alpha'", "bar='alpha'", "baz='alpha'"]),
    (['--baz', 'alpha'], {}, {}, {'baz': 'alpha', 'foo': 'alpha', 'bar': 'alpha'}, ["foo='alpha'", "bar='alpha'", "baz='alpha'"]),
    (['--foo', 'alpha', '--bar', 'alpha'], {'BAZ': 'alpha'}, {'baz': 'alpha'}, {}, ["foo='alpha'", "bar='alpha'", "baz='alpha'"]),
    (['--bar', 'alpha', '--foo', 'alpha'], {}, {'baz': 'alpha', 'foo': 'alpha'}, {'baz': 'alpha'}, ["foo='alpha'", "bar='alpha'", "baz='alpha'"]),
    (['--foo', 'alpha'], {'BAR': 'alpha'}, {'baz': 'alpha', 'foo': 'alpha'}, {'bar': 'alpha'}, ["foo='alpha'", "bar='alpha'", "baz='alpha'"]),
    (['--baz', 'alpha', '--bar', 'alpha'], {}, {'foo': 'alpha'}, {}, ["foo='alpha'", "bar='alpha'", "baz='alpha'"]),
    (['--bar', 'alpha'], {}, {}, {}, "Error: Missing option '--foo'."),
    ([], {}, {}, {'baz': 'alpha'}, "Error: Missing option '--foo'."),
    (['--baz', 'alpha'], {'BAZ': 'alpha'}, {}, {'foo': 'alpha'}, "Error: Missing option '--bar' (env var: 'BAR')."),
    (['--baz', 'alpha'], {}, {'bar': 'alpha'}, {'baz': 'alpha', 'bar': 'alpha'}, "Error: Missing option '--foo'."),
    (['--baz', 'alpha'], {}, {'baz': 'alpha'}, {}, "Error: Missing option '--foo'."),
    (['--baz', 'alpha', '--foo', 'alpha'], {}, {'foo': 'alpha'}, {}, "Error: Missing option '--bar' (env var: 'BAR')."),
    ([], {'BAZ': 'alpha'}, {}, {}, "Error: Missing option '--foo'."),
    ([], {}, {}, {'bar': 'alpha'}, "Error: Missing option '--foo'."),
    ([], {'BAZ': 'alpha'}, {'foo': 'alpha'}, {}, "Error: Missing option '--bar' (env var: 'BAR')."),
    (['--foo', 'alpha', '--bar', 'alpha'], {}, {}, {'foo': 'alpha'}, "Error: Missing option '--baz'."),
    (['--foo', 'alpha'], {'BAR': 'alpha'}, {'bar': 'alpha'}, {}, "Error: Missing option '--baz'."),
    (['--foo', 'alpha'], {'BAZ': 'alpha'}, {}, {'baz': 'alpha'}, "Error: Missing option '--bar' (env var: 'BAR')."),
    (['--foo', 'alpha', '--bar', 'alpha', '--baz', 'alpha'], {}, {}, {}, ["foo='alpha'", "bar='alpha'", "baz='alpha'"]),
    (['--foo', 'alpha'], {'BAZ': 'alpha'}, {'bar': 'alpha'}, {'baz': 'alpha'}, ["foo='alpha'", "bar='alpha'", "baz='alpha'"]),
    (['--baz', 'alpha', '--foo', 'alpha', '--bar', 'alpha'], {'BAZ': 'alpha'}, {'baz': 'alpha', 'bar': 'alpha'}, {'baz': 'alpha', 'foo': 'alpha'}, ["foo='alpha'", "bar='alpha'", "baz='alpha'"]),
    ([], {'BAR': 'alpha', 'BAZ': 'alpha'}, {'baz': 'alpha'}, {'bar': 'alpha'}, "Error: Missing option '--foo'."),
    ([], {}, {}, {'baz': 'alpha', 'bar': 'alpha'}, "Error: Missing option '--foo'."),
    ([], {'BAR': 'alpha'}, {'baz': 'alpha'}, {}, "Error: Missing option '--foo'."),
    (['--foo', 'alpha', '--bar', 'alpha'], {}, {}, {'baz': 'alpha'}, ["foo='alpha'", "bar='alpha'", "baz='alpha'"]),
    (['--baz', 'alpha', '--foo', 'alpha', '--bar', 'alpha'], {}, {}, {}, ["foo='alpha'", "bar='alpha'", "baz='alpha'"]),
    (['--foo', 'alpha', '--baz', 'alpha'], {'BAZ': 'alpha', 'BAR': 'alpha'}, {}, {'foo': 'alpha'}, ["foo='alpha'", "bar='alpha'", "baz='alpha'"]),
    (['--foo', 'alpha'], {'BAR': 'alpha'}, {}, {}, "Error: Missing option '--baz'."),
    (['--baz', 'alpha', '--bar', 'alpha'], {'BAZ': 'alpha', 'BAR': 'alpha'}, {'foo': 'alpha'}, {}, ["foo='alpha'", "bar='alpha'", "baz='alpha'"]),
    (['--foo', 'alpha'], {'BAZ': 'alpha'}, {'bar': 'alpha', 'foo': 'alpha'}, {}, ["foo='alpha'", "bar='alpha'", "baz='alpha'"]),
    ([], {'BAR': 'alpha', 'BAZ': 'alpha'}, {'foo': 'alpha', 'bar': 'alpha'}, {'foo': 'alpha', 'bar': 'alpha'}, ["foo='alpha'", "bar='alpha'", "baz='alpha'"]),
    ([], {}, {}, {'foo': 'alpha'}, "Error: Missing option '--bar' (env var: 'BAR')."),
    (['--baz', 'alpha'], {}, {}, {'foo': 'alpha'}, "Error: Missing option '--bar' (env var: 'BAR')."),
    ([], {'BAZ': 'alpha'}, {}, {'baz': 'alpha', 'foo': 'alpha'}, "Error: Missing option '--bar' (env var: 'BAR')."),
    ([], {'BAZ': 'alpha'}, {}, {'bar': 'alpha'}, "Error: Missing option '--foo'."),
    (['--foo', 'alpha', '--bar', 'alpha'], {}, {}, {'bar': 'alpha'}, "Error: Missing option '--baz'."),
    (['--baz', 'alpha'], {}, {'foo': 'alpha', 'bar': 'alpha'}, {'bar': 'alpha'}, ["foo='alpha'", "bar='alpha'", "baz='alpha'"]),
    ([], {'BAR': 'alpha'}, {'foo': 'alpha', 'bar': 'alpha'}, {}, "Error: Missing option '--baz'."),
    (['--foo', 'alpha', '--bar', 'alpha'], {'BAZ': 'alpha'}, {'foo': 'alpha'}, {'foo': 'alpha'}, ["foo='alpha'", "bar='alpha'", "baz='alpha'"]),
    (['--baz', 'alpha', '--bar', 'alpha'], {'BAR': 'alpha'}, {'foo': 'alpha'}, {'bar': 'alpha'}, ["foo='alpha'", "bar='alpha'", "baz='alpha'"]),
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
