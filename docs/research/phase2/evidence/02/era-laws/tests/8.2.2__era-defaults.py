"""Era law probe era-defaults at click 8.2.2 (era 8.2.2).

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


ENVVARS = ('NAME', 'LEVEL')


_UNSET = object()


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is _UNSET else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.option('--quiet', is_flag=True, **_default(defaults, 'quiet', None))
    @click.option('--name', envvar='NAME', **_default(defaults, 'name', None))
    @click.option('--tag', multiple=True, **_default(defaults, 'tag', None))
    @click.option('--level', envvar='LEVEL', **_default(defaults, 'level', _UNSET))
    def cli(quiet, name, tag, level):
        click.echo(f"quiet={quiet!r}")
        click.echo(f"name={name!r}")
        click.echo(f"tag={tag!r}")
        click.echo(f"level={level!r}")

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
    assert not any(out.startswith(('quiet=', 'name=', 'tag=', 'level=')) for out in result.output.splitlines())


@rule('quiet_act', 'activation', 'c001')
def test_quiet_act_nothing_given_c001():
    result = invoke([])
    expect_ok(result, ['quiet=False', 'name=None', 'tag=()', 'level=None'])


@rule('quiet_act', 'activation', 'c002')
def test_quiet_act_given_c002():
    result = invoke(['--quiet'])
    expect_ok(result, ['quiet=True', 'name=None', 'tag=()', 'level=None'])


@rule('name_src', 'single-source', 'c003')
def test_name_src_cli_only_c003():
    result = invoke(['--name', 'alpha'])
    expect_ok(result, ['quiet=False', "name='alpha'", 'tag=()', 'level=None'])


@rule('name_src', 'single-source', 'c004')
def test_name_src_env_only_c004():
    result = invoke([], env={'NAME': 'beta'})
    expect_ok(result, ['quiet=False', "name='beta'", 'tag=()', 'level=None'])


@rule('name_src', 'single-source', 'c005')
def test_name_src_config_only_c005():
    result = invoke([], default_map={'name': 'gamma'})
    expect_ok(result, ['quiet=False', "name='gamma'", 'tag=()', 'level=None'])


@rule('name_src', 'single-source', 'c006')
def test_name_src_default_only_c006():
    result = invoke([], defaults={'name': 'delta'})
    expect_ok(result, ['quiet=False', "name='delta'", 'tag=()', 'level=None'])


@rule('name_src', 'source-pair', 'c007')
def test_name_src_cli_and_env_c007():
    result = invoke(['--name', 'alpha'], env={'NAME': 'beta'})
    expect_ok(result, ['quiet=False', "name='alpha'", 'tag=()', 'level=None'])


@rule('name_src', 'source-pair', 'c008')
def test_name_src_cli_and_config_c008():
    result = invoke(['--name', 'alpha'], default_map={'name': 'gamma'})
    expect_ok(result, ['quiet=False', "name='alpha'", 'tag=()', 'level=None'])


@rule('name_src', 'source-pair', 'c009')
def test_name_src_cli_and_default_c009():
    result = invoke(['--name', 'alpha'], defaults={'name': 'delta'})
    expect_ok(result, ['quiet=False', "name='alpha'", 'tag=()', 'level=None'])


@rule('name_src', 'source-pair', 'c010')
def test_name_src_env_and_config_c010():
    result = invoke([], env={'NAME': 'beta'}, default_map={'name': 'gamma'})
    expect_ok(result, ['quiet=False', "name='beta'", 'tag=()', 'level=None'])


@rule('name_src', 'source-pair', 'c011')
def test_name_src_env_and_default_c011():
    result = invoke([], env={'NAME': 'beta'}, defaults={'name': 'delta'})
    expect_ok(result, ['quiet=False', "name='beta'", 'tag=()', 'level=None'])


@rule('name_src', 'source-pair', 'c012')
def test_name_src_config_and_default_c012():
    result = invoke([], default_map={'name': 'gamma'}, defaults={'name': 'delta'})
    expect_ok(result, ['quiet=False', "name='gamma'", 'tag=()', 'level=None'])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    (['--name', 'beta'], {'NAME': 'delta', 'LEVEL': 'alpha'}, {'name': 'alpha'}, {'quiet': False, 'name': 'gamma', 'level': 'beta'}, ['quiet=False', "name='beta'", 'tag=()', "level='alpha'"]),
    (['--name', 'alpha', '--tag', 'alpha', '--tag', 'gamma', '--tag', 'beta'], {}, {'quiet': True}, {}, ['quiet=True', "name='alpha'", "tag=('alpha', 'gamma', 'beta')", 'level=None']),
    (['--name', 'alpha', '--tag', 'alpha', '--tag', 'beta', '--tag', 'alpha'], {}, {'level': 'beta'}, {}, ['quiet=False', "name='alpha'", "tag=('alpha', 'beta', 'alpha')", "level='beta'"]),
    (['--level', 'alpha'], {'NAME': 'delta'}, {'level': 'beta'}, {}, ['quiet=False', "name='delta'", 'tag=()', "level='alpha'"]),
    (['--level', 'delta', '--tag', 'alpha', '--tag', 'delta', '--tag', 'beta', '--quiet'], {'LEVEL': 'delta'}, {}, {'level': 'gamma'}, ['quiet=True', 'name=None', "tag=('alpha', 'delta', 'beta')", "level='delta'"]),
    (['--name', 'alpha', '--level', 'gamma', '--quiet'], {}, {'tag': ('alpha', 'beta', 'beta')}, {'tag': ('beta',)}, ['quiet=True', "name='alpha'", "tag=('alpha', 'beta', 'beta')", "level='gamma'"]),
    (['--quiet', '--level', 'delta'], {}, {}, {'quiet': False}, ['quiet=True', 'name=None', 'tag=()', "level='delta'"]),
    (['--tag', 'delta', '--tag', 'delta', '--level', 'delta', '--name', 'delta'], {}, {'quiet': False, 'name': 'beta'}, {'tag': ('alpha',)}, ['quiet=False', "name='delta'", "tag=('delta', 'delta')", "level='delta'"]),
    (['--quiet', '--tag', 'beta', '--tag', 'delta', '--tag', 'alpha'], {'NAME': 'delta'}, {'level': 'gamma'}, {'level': 'delta'}, ['quiet=True', "name='delta'", "tag=('beta', 'delta', 'alpha')", "level='gamma'"]),
    (['--name', 'delta', '--level', 'beta'], {}, {'level': 'delta'}, {'quiet': True}, ['quiet=True', "name='delta'", 'tag=()', "level='beta'"]),
    (['--level', 'alpha', '--quiet', '--name', 'beta'], {}, {'quiet': True, 'name': 'gamma'}, {'tag': ('alpha', 'gamma')}, ['quiet=True', "name='beta'", "tag=('alpha', 'gamma')", "level='alpha'"]),
    (['--tag', 'gamma', '--tag', 'delta', '--tag', 'beta', '--level', 'alpha'], {'NAME': 'gamma'}, {'name': 'delta', 'level': 'alpha'}, {'quiet': False, 'level': 'beta'}, ['quiet=False', "name='gamma'", "tag=('gamma', 'delta', 'beta')", "level='alpha'"]),
    ([], {'NAME': 'beta'}, {}, {'level': 'beta', 'quiet': False}, ['quiet=False', "name='beta'", 'tag=()', "level='beta'"]),
    (['--level', 'alpha'], {'LEVEL': 'gamma'}, {'quiet': True}, {'quiet': True, 'tag': ('beta', 'delta')}, ['quiet=True', 'name=None', "tag=('beta', 'delta')", "level='alpha'"]),
    (['--level', 'delta', '--name', 'delta', '--tag', 'beta', '--tag', 'alpha', '--tag', 'delta'], {'LEVEL': 'delta', 'NAME': 'alpha'}, {}, {'name': 'alpha'}, ['quiet=False', "name='delta'", "tag=('beta', 'alpha', 'delta')", "level='delta'"]),
    (['--level', 'gamma', '--name', 'delta'], {}, {'quiet': True}, {'tag': ('gamma', 'delta'), 'name': 'beta'}, ['quiet=True', "name='delta'", "tag=('gamma', 'delta')", "level='gamma'"]),
    (['--quiet'], {}, {}, {'level': 'gamma'}, ['quiet=True', 'name=None', 'tag=()', "level='gamma'"]),
    (['--tag', 'alpha', '--tag', 'gamma', '--tag', 'beta'], {'NAME': 'alpha'}, {}, {'tag': ('beta',), 'level': 'gamma'}, ['quiet=False', "name='alpha'", "tag=('alpha', 'gamma', 'beta')", "level='gamma'"]),
    (['--name', 'beta', '--level', 'delta', '--tag', 'delta'], {'LEVEL': 'gamma'}, {'quiet': False}, {}, ['quiet=False', "name='beta'", "tag=('delta',)", "level='delta'"]),
    (['--level', 'gamma', '--quiet'], {}, {}, {'quiet': True}, ['quiet=True', 'name=None', 'tag=()', "level='gamma'"]),
    (['--quiet'], {}, {'name': 'beta'}, {'quiet': False, 'tag': ('alpha',)}, ['quiet=True', "name='beta'", "tag=('alpha',)", 'level=None']),
    ([], {}, {'tag': ('beta', 'alpha', 'delta'), 'quiet': False}, {'level': 'delta', 'name': 'alpha', 'quiet': True}, ['quiet=False', "name='alpha'", "tag=('beta', 'alpha', 'delta')", "level='delta'"]),
    (['--tag', 'gamma'], {}, {'quiet': True, 'tag': ('gamma', 'delta', 'gamma'), 'name': 'delta'}, {'name': 'delta'}, ['quiet=True', "name='delta'", "tag=('gamma',)", 'level=None']),
    (['--tag', 'gamma', '--tag', 'gamma', '--tag', 'gamma'], {'LEVEL': 'gamma'}, {'quiet': True}, {'quiet': False}, ['quiet=True', 'name=None', "tag=('gamma', 'gamma', 'gamma')", "level='gamma'"]),
    (['--name', 'beta', '--quiet'], {'LEVEL': 'alpha'}, {'tag': ('gamma', 'beta', 'alpha'), 'level': 'alpha'}, {}, ['quiet=True', "name='beta'", "tag=('gamma', 'beta', 'alpha')", "level='alpha'"]),
    ([], {}, {'quiet': False}, {'level': 'beta', 'quiet': True, 'tag': ('gamma',)}, ['quiet=False', 'name=None', "tag=('gamma',)", "level='beta'"]),
    (['--quiet'], {}, {}, {'level': 'delta', 'tag': ('beta', 'alpha', 'gamma')}, ['quiet=True', 'name=None', "tag=('beta', 'alpha', 'gamma')", "level='delta'"]),
    (['--level', 'beta'], {}, {'name': 'beta', 'tag': ('alpha', 'gamma', 'delta')}, {'quiet': True, 'level': 'delta'}, ['quiet=True', "name='beta'", "tag=('alpha', 'gamma', 'delta')", "level='beta'"]),
    (['--name', 'alpha', '--level', 'gamma', '--tag', 'alpha', '--tag', 'delta', '--tag', 'delta'], {}, {}, {}, ['quiet=False', "name='alpha'", "tag=('alpha', 'delta', 'delta')", "level='gamma'"]),
    (['--name', 'beta'], {'NAME': 'alpha'}, {'tag': ('gamma',)}, {'name': 'beta'}, ['quiet=False', "name='beta'", "tag=('gamma',)", 'level=None']),
    (['--quiet'], {'LEVEL': 'alpha'}, {}, {'name': 'beta'}, ['quiet=True', "name='beta'", 'tag=()', "level='alpha'"]),
    (['--tag', 'gamma', '--tag', 'delta', '--level', 'alpha', '--name', 'delta'], {'NAME': 'delta'}, {'quiet': False}, {'tag': ('gamma', 'alpha', 'gamma'), 'quiet': False, 'name': 'alpha'}, ['quiet=False', "name='delta'", "tag=('gamma', 'delta')", "level='alpha'"]),
    (['--quiet'], {}, {'quiet': True}, {'name': 'delta'}, ['quiet=True', "name='delta'", 'tag=()', 'level=None']),
    (['--level', 'alpha', '--quiet'], {'NAME': 'delta'}, {'tag': ('alpha',), 'level': 'gamma'}, {'tag': ('beta',)}, ['quiet=True', "name='delta'", "tag=('alpha',)", "level='alpha'"]),
    (['--level', 'beta'], {'NAME': 'beta'}, {'level': 'alpha'}, {'tag': ('gamma', 'delta', 'gamma')}, ['quiet=False', "name='beta'", "tag=('gamma', 'delta', 'gamma')", "level='beta'"]),
    (['--level', 'beta', '--tag', 'alpha', '--tag', 'gamma', '--quiet'], {}, {'name': 'beta', 'tag': ('beta', 'beta')}, {'name': 'beta'}, ['quiet=True', "name='beta'", "tag=('alpha', 'gamma')", "level='beta'"]),
    (['--tag', 'delta'], {}, {}, {'tag': ('alpha',)}, ['quiet=False', 'name=None', "tag=('delta',)", 'level=None']),
    (['--name', 'delta', '--tag', 'beta', '--tag', 'gamma', '--level', 'delta'], {}, {}, {'name': 'beta'}, ['quiet=False', "name='delta'", "tag=('beta', 'gamma')", "level='delta'"]),
    (['--name', 'beta', '--tag', 'delta'], {}, {}, {'quiet': False}, ['quiet=False', "name='beta'", "tag=('delta',)", 'level=None']),
    (['--quiet'], {'LEVEL': 'gamma'}, {'tag': ('gamma',), 'name': 'alpha'}, {'tag': ('alpha',)}, ['quiet=True', "name='alpha'", "tag=('gamma',)", "level='gamma'"]),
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
