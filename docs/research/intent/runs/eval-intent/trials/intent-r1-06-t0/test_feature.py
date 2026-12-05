"""Feature tests for linked-groups, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ('APP_SOURCE', 'APP_SOURCE_KEY', 'APP_SOURCE_USER')


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli', **({} if plain else {'linked_groups': [['source', 'source_key', 'source_user']]}))
    @click.option('--source', envvar='APP_SOURCE', **_default(defaults, 'source', None))
    @click.option('--source-key', envvar='APP_SOURCE_KEY', **_default(defaults, 'source_key', None))
    @click.option('--source-user', envvar='APP_SOURCE_USER', **_default(defaults, 'source_user', None))
    @click.option('--name', **_default(defaults, 'name', None))
    def cli(source, source_key, source_user, name):
        click.echo(f"source={source!r}")
        click.echo(f"source_key={source_key!r}")
        click.echo(f"source_user={source_user!r}")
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
    assert not any(out.startswith(('source=', 'source_key=', 'source_user=', 'name=')) for out in result.output.splitlines())


@rule('source_src', 'single-source', 'c001')
@rule('source_group', 'alone', 'c001')
def test_source_src_cli_only_c001():
    result = invoke(['--source', 'alpha'])
    expect_error(result, "Error: Option '--source-key' is required when option '--source' is used.")


@rule('source_src', 'single-source', 'c002')
def test_source_src_env_only_c002():
    result = invoke([], env={'APP_SOURCE': 'alpha'})
    expect_error(result, "Error: Option '--source-key' is required when option '--source' is used.")


@rule('source_src', 'single-source', 'c003')
def test_source_src_config_only_c003():
    result = invoke([], default_map={'source': 'alpha'})
    expect_ok(result, ["source='alpha'", 'source_key=None', 'source_user=None', 'name=None'])


@rule('source_src', 'single-source', 'c004')
def test_source_src_default_only_c004():
    result = invoke([], defaults={'source': 'alpha'})
    expect_ok(result, ["source='alpha'", 'source_key=None', 'source_user=None', 'name=None'])


@rule('source_src', 'source-pair', 'c005')
def test_source_src_cli_and_env_c005():
    result = invoke(['--source', 'alpha'], env={'APP_SOURCE': 'alpha'})
    expect_error(result, "Error: Option '--source-key' is required when option '--source' is used.")


@rule('source_src', 'source-pair', 'c006')
def test_source_src_cli_and_config_c006():
    result = invoke(['--source', 'alpha'], default_map={'source': 'alpha'})
    expect_error(result, "Error: Option '--source-key' is required when option '--source' is used.")


@rule('source_src', 'source-pair', 'c007')
def test_source_src_cli_and_default_c007():
    result = invoke(['--source', 'alpha'], defaults={'source': 'alpha'})
    expect_error(result, "Error: Option '--source-key' is required when option '--source' is used.")


@rule('source_src', 'source-pair', 'c008')
def test_source_src_env_and_config_c008():
    result = invoke([], env={'APP_SOURCE': 'alpha'}, default_map={'source': 'alpha'})
    expect_error(result, "Error: Option '--source-key' is required when option '--source' is used.")


@rule('source_src', 'source-pair', 'c009')
def test_source_src_env_and_default_c009():
    result = invoke([], env={'APP_SOURCE': 'alpha'}, defaults={'source': 'alpha'})
    expect_error(result, "Error: Option '--source-key' is required when option '--source' is used.")


@rule('source_src', 'source-pair', 'c010')
def test_source_src_config_and_default_c010():
    result = invoke([], default_map={'source': 'alpha'}, defaults={'source': 'alpha'})
    expect_ok(result, ["source='alpha'", 'source_key=None', 'source_user=None', 'name=None'])


@rule('source_key_src', 'single-source', 'c011')
@rule('source_group', 'alone', 'c011')
def test_source_key_src_cli_only_c011():
    result = invoke(['--source-key', 'alpha'])
    expect_error(result, "Error: Option '--source' is required when option '--source-key' is used.")


@rule('source_key_src', 'single-source', 'c012')
def test_source_key_src_env_only_c012():
    result = invoke([], env={'APP_SOURCE_KEY': 'alpha'})
    expect_error(result, "Error: Option '--source' is required when option '--source-key' is used.")


@rule('source_key_src', 'single-source', 'c013')
def test_source_key_src_config_only_c013():
    result = invoke([], default_map={'source_key': 'alpha'})
    expect_ok(result, ['source=None', "source_key='alpha'", 'source_user=None', 'name=None'])


@rule('source_key_src', 'single-source', 'c014')
def test_source_key_src_default_only_c014():
    result = invoke([], defaults={'source_key': 'alpha'})
    expect_ok(result, ['source=None', "source_key='alpha'", 'source_user=None', 'name=None'])


@rule('source_key_src', 'source-pair', 'c015')
def test_source_key_src_cli_and_env_c015():
    result = invoke(['--source-key', 'alpha'], env={'APP_SOURCE_KEY': 'alpha'})
    expect_error(result, "Error: Option '--source' is required when option '--source-key' is used.")


@rule('source_key_src', 'source-pair', 'c016')
def test_source_key_src_cli_and_config_c016():
    result = invoke(['--source-key', 'alpha'], default_map={'source_key': 'alpha'})
    expect_error(result, "Error: Option '--source' is required when option '--source-key' is used.")


@rule('source_key_src', 'source-pair', 'c017')
def test_source_key_src_cli_and_default_c017():
    result = invoke(['--source-key', 'alpha'], defaults={'source_key': 'alpha'})
    expect_error(result, "Error: Option '--source' is required when option '--source-key' is used.")


@rule('source_key_src', 'source-pair', 'c018')
def test_source_key_src_env_and_config_c018():
    result = invoke([], env={'APP_SOURCE_KEY': 'alpha'}, default_map={'source_key': 'alpha'})
    expect_error(result, "Error: Option '--source' is required when option '--source-key' is used.")


@rule('source_key_src', 'source-pair', 'c019')
def test_source_key_src_env_and_default_c019():
    result = invoke([], env={'APP_SOURCE_KEY': 'alpha'}, defaults={'source_key': 'alpha'})
    expect_error(result, "Error: Option '--source' is required when option '--source-key' is used.")


@rule('source_key_src', 'source-pair', 'c020')
def test_source_key_src_config_and_default_c020():
    result = invoke([], default_map={'source_key': 'alpha'}, defaults={'source_key': 'alpha'})
    expect_ok(result, ['source=None', "source_key='alpha'", 'source_user=None', 'name=None'])


@rule('source_user_src', 'single-source', 'c021')
@rule('source_group', 'alone', 'c021')
def test_source_user_src_cli_only_c021():
    result = invoke(['--source-user', 'alpha'])
    expect_error(result, "Error: Option '--source' is required when option '--source-user' is used.")


@rule('source_user_src', 'single-source', 'c022')
def test_source_user_src_env_only_c022():
    result = invoke([], env={'APP_SOURCE_USER': 'alpha'})
    expect_error(result, "Error: Option '--source' is required when option '--source-user' is used.")


@rule('source_user_src', 'single-source', 'c023')
def test_source_user_src_config_only_c023():
    result = invoke([], default_map={'source_user': 'alpha'})
    expect_ok(result, ['source=None', 'source_key=None', "source_user='alpha'", 'name=None'])


@rule('source_user_src', 'single-source', 'c024')
def test_source_user_src_default_only_c024():
    result = invoke([], defaults={'source_user': 'alpha'})
    expect_ok(result, ['source=None', 'source_key=None', "source_user='alpha'", 'name=None'])


@rule('source_user_src', 'source-pair', 'c025')
def test_source_user_src_cli_and_env_c025():
    result = invoke(['--source-user', 'alpha'], env={'APP_SOURCE_USER': 'alpha'})
    expect_error(result, "Error: Option '--source' is required when option '--source-user' is used.")


@rule('source_user_src', 'source-pair', 'c026')
def test_source_user_src_cli_and_config_c026():
    result = invoke(['--source-user', 'alpha'], default_map={'source_user': 'alpha'})
    expect_error(result, "Error: Option '--source' is required when option '--source-user' is used.")


@rule('source_user_src', 'source-pair', 'c027')
def test_source_user_src_cli_and_default_c027():
    result = invoke(['--source-user', 'alpha'], defaults={'source_user': 'alpha'})
    expect_error(result, "Error: Option '--source' is required when option '--source-user' is used.")


@rule('source_user_src', 'source-pair', 'c028')
def test_source_user_src_env_and_config_c028():
    result = invoke([], env={'APP_SOURCE_USER': 'alpha'}, default_map={'source_user': 'alpha'})
    expect_error(result, "Error: Option '--source' is required when option '--source-user' is used.")


@rule('source_user_src', 'source-pair', 'c029')
def test_source_user_src_env_and_default_c029():
    result = invoke([], env={'APP_SOURCE_USER': 'alpha'}, defaults={'source_user': 'alpha'})
    expect_error(result, "Error: Option '--source' is required when option '--source-user' is used.")


@rule('source_user_src', 'source-pair', 'c030')
def test_source_user_src_config_and_default_c030():
    result = invoke([], default_map={'source_user': 'alpha'}, defaults={'source_user': 'alpha'})
    expect_ok(result, ['source=None', 'source_key=None', "source_user='alpha'", 'name=None'])


@rule('name_src', 'single-source', 'c031')
def test_name_src_cli_only_c031():
    result = invoke(['--name', 'alpha'])
    expect_ok(result, ['source=None', 'source_key=None', 'source_user=None', "name='alpha'"])


@rule('name_src', 'single-source', 'c032')
def test_name_src_config_only_c032():
    result = invoke([], default_map={'name': 'beta'})
    expect_ok(result, ['source=None', 'source_key=None', 'source_user=None', "name='beta'"])


@rule('name_src', 'single-source', 'c033')
def test_name_src_default_only_c033():
    result = invoke([], defaults={'name': 'gamma'})
    expect_ok(result, ['source=None', 'source_key=None', 'source_user=None', "name='gamma'"])


@rule('name_src', 'source-pair', 'c034')
def test_name_src_cli_and_config_c034():
    result = invoke(['--name', 'alpha'], default_map={'name': 'beta'})
    expect_ok(result, ['source=None', 'source_key=None', 'source_user=None', "name='alpha'"])


@rule('name_src', 'source-pair', 'c035')
def test_name_src_cli_and_default_c035():
    result = invoke(['--name', 'alpha'], defaults={'name': 'gamma'})
    expect_ok(result, ['source=None', 'source_key=None', 'source_user=None', "name='alpha'"])


@rule('name_src', 'source-pair', 'c036')
def test_name_src_config_and_default_c036():
    result = invoke([], default_map={'name': 'beta'}, defaults={'name': 'gamma'})
    expect_ok(result, ['source=None', 'source_key=None', 'source_user=None', "name='beta'"])


@rule('source_group', 'none', 'c037')
def test_source_group_none_given_c037():
    result = invoke([])
    expect_ok(result, ['source=None', 'source_key=None', 'source_user=None', 'name=None'])


@rule('source_group', 'all', 'c038')
def test_source_group_all_given_c038():
    result = invoke(['--source', 'alpha', '--source-key', 'alpha', '--source-user', 'alpha'])
    expect_ok(result, ["source='alpha'", "source_key='alpha'", "source_user='alpha'", 'name=None'])


@rule('source_group', 'all', 'c039')
def test_source_group_all_given_reversed_c039():
    result = invoke(['--source-user', 'alpha', '--source-key', 'alpha', '--source', 'alpha'])
    expect_ok(result, ["source='alpha'", "source_key='alpha'", "source_user='alpha'", 'name=None'])


@rule('source_group', 'missing', 'c040')
def test_source_group_all_but_source_c040():
    result = invoke(['--source-key', 'alpha', '--source-user', 'alpha'])
    expect_error(result, "Error: Option '--source' is required when option '--source-key' is used.")


@rule('source_group', 'mixed-source', 'c041')
def test_source_group_source_from_env_c041():
    result = invoke(['--source-key', 'alpha', '--source-user', 'alpha'], env={'APP_SOURCE': 'alpha'})
    expect_ok(result, ["source='alpha'", "source_key='alpha'", "source_user='alpha'", 'name=None'])


@rule('source_group', 'non-explicit', 'c042')
def test_source_group_source_from_config_c042():
    result = invoke(['--source-key', 'alpha', '--source-user', 'alpha'], default_map={'source': 'alpha'})
    expect_error(result, "Error: Option '--source' is required when option '--source-key' is used.")


@rule('source_group', 'non-explicit', 'c043')
def test_source_group_source_from_default_c043():
    result = invoke(['--source-key', 'alpha', '--source-user', 'alpha'], defaults={'source': 'alpha'})
    expect_error(result, "Error: Option '--source' is required when option '--source-key' is used.")


@rule('source_group', 'missing', 'c044')
def test_source_group_all_but_source_key_c044():
    result = invoke(['--source', 'alpha', '--source-user', 'alpha'])
    expect_error(result, "Error: Option '--source-key' is required when option '--source' is used.")


@rule('source_group', 'mixed-source', 'c045')
def test_source_group_source_key_from_env_c045():
    result = invoke(['--source', 'alpha', '--source-user', 'alpha'], env={'APP_SOURCE_KEY': 'alpha'})
    expect_ok(result, ["source='alpha'", "source_key='alpha'", "source_user='alpha'", 'name=None'])


@rule('source_group', 'non-explicit', 'c046')
def test_source_group_source_key_from_config_c046():
    result = invoke(['--source', 'alpha', '--source-user', 'alpha'], default_map={'source_key': 'alpha'})
    expect_error(result, "Error: Option '--source-key' is required when option '--source' is used.")


@rule('source_group', 'non-explicit', 'c047')
def test_source_group_source_key_from_default_c047():
    result = invoke(['--source', 'alpha', '--source-user', 'alpha'], defaults={'source_key': 'alpha'})
    expect_error(result, "Error: Option '--source-key' is required when option '--source' is used.")


@rule('source_group', 'missing', 'c048')
def test_source_group_all_but_source_user_c048():
    result = invoke(['--source', 'alpha', '--source-key', 'alpha'])
    expect_error(result, "Error: Option '--source-user' is required when option '--source' is used.")


@rule('source_group', 'mixed-source', 'c049')
def test_source_group_source_user_from_env_c049():
    result = invoke(['--source', 'alpha', '--source-key', 'alpha'], env={'APP_SOURCE_USER': 'alpha'})
    expect_ok(result, ["source='alpha'", "source_key='alpha'", "source_user='alpha'", 'name=None'])


@rule('source_group', 'non-explicit', 'c050')
def test_source_group_source_user_from_config_c050():
    result = invoke(['--source', 'alpha', '--source-key', 'alpha'], default_map={'source_user': 'alpha'})
    expect_error(result, "Error: Option '--source-user' is required when option '--source' is used.")


@rule('source_group', 'non-explicit', 'c051')
def test_source_group_source_user_from_default_c051():
    result = invoke(['--source', 'alpha', '--source-key', 'alpha'], defaults={'source_user': 'alpha'})
    expect_error(result, "Error: Option '--source-user' is required when option '--source' is used.")


@rule('source_src', 'guard', 'c052')
def test_guard_source_src_without_keyword_cli_only_c052():
    result = invoke(['--source', 'alpha'], plain=True)
    expect_ok(result, ["source='alpha'", 'source_key=None', 'source_user=None', 'name=None'])


@rule('source_src', 'guard', 'c053')
def test_guard_source_src_without_keyword_env_only_c053():
    result = invoke([], env={'APP_SOURCE': 'alpha'}, plain=True)
    expect_ok(result, ["source='alpha'", 'source_key=None', 'source_user=None', 'name=None'])


@rule('source_src', 'guard', 'c054')
def test_guard_source_src_without_keyword_cli_and_env_c054():
    result = invoke(['--source', 'alpha'], env={'APP_SOURCE': 'alpha'}, plain=True)
    expect_ok(result, ["source='alpha'", 'source_key=None', 'source_user=None', 'name=None'])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    (['--source-key', 'alpha', '--name', 'alpha'], {'APP_SOURCE_USER': 'alpha'}, {'source': 'alpha', 'source_key': 'alpha'}, {}, "Error: Option '--source' is required when option '--source-key' is used."),
    (['--source-user', 'alpha'], {'APP_SOURCE_USER': 'alpha'}, {'source_key': 'alpha', 'name': 'delta'}, {'name': 'delta', 'source_user': 'alpha'}, "Error: Option '--source' is required when option '--source-user' is used."),
    (['--source-key', 'alpha'], {'APP_SOURCE_KEY': 'alpha'}, {'source_key': 'alpha', 'name': 'delta', 'source': 'alpha'}, {'source_key': 'alpha'}, "Error: Option '--source' is required when option '--source-key' is used."),
    (['--source-key', 'alpha', '--source-user', 'alpha'], {'APP_SOURCE_KEY': 'alpha', 'APP_SOURCE': 'alpha'}, {'source_user': 'alpha'}, {'source_user': 'alpha'}, ["source='alpha'", "source_key='alpha'", "source_user='alpha'", 'name=None']),
    (['--source', 'alpha'], {'APP_SOURCE_USER': 'alpha'}, {}, {'name': 'gamma'}, "Error: Option '--source-key' is required when option '--source' is used."),
    (['--source-key', 'alpha', '--source', 'alpha', '--source-user', 'alpha'], {'APP_SOURCE_USER': 'alpha'}, {'source_key': 'alpha'}, {}, ["source='alpha'", "source_key='alpha'", "source_user='alpha'", 'name=None']),
    (['--source-user', 'alpha', '--source-key', 'alpha'], {'APP_SOURCE_KEY': 'alpha'}, {}, {'source_user': 'alpha'}, "Error: Option '--source' is required when option '--source-key' is used."),
    (['--source-user', 'alpha', '--name', 'beta', '--source-key', 'alpha'], {'APP_SOURCE': 'alpha'}, {'name': 'delta', 'source': 'alpha'}, {'source_key': 'alpha'}, ["source='alpha'", "source_key='alpha'", "source_user='alpha'", "name='beta'"]),
    (['--source', 'alpha', '--source-user', 'alpha'], {'APP_SOURCE_USER': 'alpha'}, {'source': 'alpha', 'source_user': 'alpha'}, {'source': 'alpha'}, "Error: Option '--source-key' is required when option '--source' is used."),
    (['--source-user', 'alpha'], {'APP_SOURCE': 'alpha'}, {'source_user': 'alpha', 'source': 'alpha'}, {'name': 'delta'}, "Error: Option '--source-key' is required when option '--source' is used."),
    ([], {}, {}, {'source_key': 'alpha', 'name': 'delta', 'source_user': 'alpha'}, ['source=None', "source_key='alpha'", "source_user='alpha'", "name='delta'"]),
    (['--name', 'delta', '--source-user', 'alpha', '--source-key', 'alpha'], {}, {}, {'source_user': 'alpha'}, "Error: Option '--source' is required when option '--source-key' is used."),
    (['--source', 'alpha', '--source-key', 'alpha'], {}, {}, {'source_key': 'alpha'}, "Error: Option '--source-user' is required when option '--source' is used."),
    (['--source-key', 'alpha'], {'APP_SOURCE_USER': 'alpha'}, {'name': 'delta'}, {}, "Error: Option '--source' is required when option '--source-key' is used."),
    (['--name', 'alpha', '--source', 'alpha', '--source-user', 'alpha'], {'APP_SOURCE': 'alpha'}, {}, {'source': 'alpha'}, "Error: Option '--source-key' is required when option '--source' is used."),
    (['--source', 'alpha', '--source-user', 'alpha', '--name', 'beta'], {}, {'source_key': 'alpha', 'source': 'alpha'}, {}, "Error: Option '--source-key' is required when option '--source' is used."),
    (['--name', 'beta', '--source-key', 'alpha'], {'APP_SOURCE_USER': 'alpha'}, {}, {'source_user': 'alpha'}, "Error: Option '--source' is required when option '--source-key' is used."),
    (['--source', 'alpha', '--source-key', 'alpha', '--name', 'gamma'], {'APP_SOURCE': 'alpha', 'APP_SOURCE_KEY': 'alpha'}, {'source_user': 'alpha', 'name': 'alpha'}, {'source': 'alpha', 'source_user': 'alpha', 'name': 'delta'}, "Error: Option '--source-user' is required when option '--source' is used."),
    (['--name', 'gamma', '--source-user', 'alpha', '--source-key', 'alpha', '--source', 'alpha'], {}, {'source': 'alpha'}, {}, ["source='alpha'", "source_key='alpha'", "source_user='alpha'", "name='gamma'"]),
    (['--source-key', 'alpha', '--name', 'beta'], {'APP_SOURCE_USER': 'alpha'}, {'source_key': 'alpha'}, {'source_user': 'alpha', 'source': 'alpha'}, "Error: Option '--source' is required when option '--source-key' is used."),
    ([], {'APP_SOURCE': 'alpha', 'APP_SOURCE_KEY': 'alpha'}, {'source': 'alpha', 'source_key': 'alpha', 'source_user': 'alpha'}, {}, "Error: Option '--source-user' is required when option '--source' is used."),
    (['--source-user', 'alpha', '--name', 'gamma'], {'APP_SOURCE': 'alpha'}, {}, {}, "Error: Option '--source-key' is required when option '--source' is used."),
    (['--source-key', 'alpha'], {'APP_SOURCE_KEY': 'alpha'}, {}, {'source': 'alpha', 'source_key': 'alpha'}, "Error: Option '--source' is required when option '--source-key' is used."),
    ([], {}, {'source_key': 'alpha'}, {}, ['source=None', "source_key='alpha'", 'source_user=None', 'name=None']),
    (['--name', 'alpha'], {}, {'source_key': 'alpha'}, {'name': 'beta', 'source_user': 'alpha'}, ['source=None', "source_key='alpha'", "source_user='alpha'", "name='alpha'"]),
    (['--source-key', 'alpha', '--source-user', 'alpha'], {'APP_SOURCE_KEY': 'alpha', 'APP_SOURCE_USER': 'alpha'}, {}, {'source': 'alpha'}, "Error: Option '--source' is required when option '--source-key' is used."),
    (['--name', 'gamma', '--source', 'alpha'], {}, {'source_user': 'alpha', 'name': 'gamma', 'source_key': 'alpha'}, {'source_user': 'alpha', 'source_key': 'alpha'}, "Error: Option '--source-key' is required when option '--source' is used."),
    (['--source', 'alpha'], {'APP_SOURCE_KEY': 'alpha', 'APP_SOURCE': 'alpha', 'APP_SOURCE_USER': 'alpha'}, {'source': 'alpha'}, {'source_key': 'alpha', 'source_user': 'alpha'}, ["source='alpha'", "source_key='alpha'", "source_user='alpha'", 'name=None']),
    (['--name', 'alpha', '--source-key', 'alpha'], {'APP_SOURCE_USER': 'alpha'}, {'source_user': 'alpha', 'source_key': 'alpha'}, {'source_key': 'alpha'}, "Error: Option '--source' is required when option '--source-key' is used."),
    (['--source-user', 'alpha'], {'APP_SOURCE': 'alpha'}, {'name': 'alpha'}, {'source_user': 'alpha'}, "Error: Option '--source-key' is required when option '--source' is used."),
    (['--source-key', 'alpha', '--source', 'alpha', '--source-user', 'alpha'], {}, {'source': 'alpha'}, {}, ["source='alpha'", "source_key='alpha'", "source_user='alpha'", 'name=None']),
    (['--name', 'gamma', '--source-user', 'alpha'], {}, {}, {'name': 'gamma'}, "Error: Option '--source' is required when option '--source-user' is used."),
    (['--source', 'alpha', '--source-key', 'alpha'], {'APP_SOURCE_USER': 'alpha'}, {'name': 'beta', 'source_key': 'alpha', 'source_user': 'alpha'}, {}, ["source='alpha'", "source_key='alpha'", "source_user='alpha'", "name='beta'"]),
    (['--name', 'delta', '--source-user', 'alpha'], {'APP_SOURCE_KEY': 'alpha'}, {'source_key': 'alpha'}, {}, "Error: Option '--source' is required when option '--source-key' is used."),
    (['--name', 'gamma'], {'APP_SOURCE': 'alpha', 'APP_SOURCE_KEY': 'alpha', 'APP_SOURCE_USER': 'alpha'}, {'source': 'alpha', 'source_key': 'alpha'}, {}, ["source='alpha'", "source_key='alpha'", "source_user='alpha'", "name='gamma'"]),
    (['--source-key', 'alpha', '--source', 'alpha', '--source-user', 'alpha'], {}, {}, {}, ["source='alpha'", "source_key='alpha'", "source_user='alpha'", 'name=None']),
    (['--source', 'alpha', '--name', 'beta'], {}, {}, {}, "Error: Option '--source-key' is required when option '--source' is used."),
    (['--source-key', 'alpha', '--source', 'alpha', '--source-user', 'alpha', '--name', 'beta'], {'APP_SOURCE': 'alpha'}, {'source_key': 'alpha', 'source': 'alpha', 'source_user': 'alpha'}, {'source_user': 'alpha', 'name': 'beta'}, ["source='alpha'", "source_key='alpha'", "source_user='alpha'", "name='beta'"]),
    (['--source-user', 'alpha'], {}, {'name': 'alpha'}, {'source_key': 'alpha'}, "Error: Option '--source' is required when option '--source-user' is used."),
    (['--name', 'alpha', '--source-user', 'alpha'], {'APP_SOURCE_KEY': 'alpha'}, {'name': 'beta', 'source_user': 'alpha'}, {'source': 'alpha', 'name': 'delta'}, "Error: Option '--source' is required when option '--source-key' is used."),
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
