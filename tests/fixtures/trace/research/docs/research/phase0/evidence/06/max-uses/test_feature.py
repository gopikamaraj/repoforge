"""Feature tests for max-uses, generated from its IR by RepoForge (Phase 0).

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
    result = invoke([], de
…[trimmed for the fixture]
