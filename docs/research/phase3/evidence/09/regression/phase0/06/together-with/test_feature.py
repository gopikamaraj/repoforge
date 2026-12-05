"""Feature tests for together-with, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ('APP_USER', 'APP_PASSWORD', 'APP_HOST')


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.option('-u', '--user', envvar='APP_USER', **_default(defaults, 'user', None), **({} if plain else {'together_with': ['password']}))
    @click.option('--password', envvar='APP_PASSWORD', **_default(defaults, 'password', None))
    @click.option('--host', envvar='APP_HOST', **_default(defaults, 'host', None), **({} if plain else {'together_with': ['port']}))
    @click.option('--port', **_default(defaults, 'port', None))
    def cli(user, password, host, port):
        click.echo(f"user={user!r}")
        click.echo(f"password={password!r}")
        click.echo(f"host={host!r}")
        click.echo(f"port={port!r}")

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
    assert not any(out.startswith(('user=', 'password=', 'host=', 'port=')) for out in result.output.splitlines())


@rule('login_pair', 'none', 'c001')
@rule('address_pair', 'none', 'c001')
def test_login_pair_none_given_c001():
    result = invoke([])
    expect_ok(result, ['user=None', 'password=None', 'host=None', 'port=None'])


@rule('login_pair', 'all', 'c002')
def test_login_pair_all_given_c002():
    result = invoke(['--user', 'alpha', '--password', 'alpha'])
    expect_ok(result, ["user='alpha'", "password='alpha'", 'host=None', 'port=None'])


@rule('login_pair', 'all', 'c003')
def test_login_pair_all_given_reversed_c003():
    result = invoke(['--password', 'alpha', '--user', 'alpha'])
    expect_ok(result, ["user='alpha'", "password='alpha'", 'host=None', 'port=None'])


@rule('login_pair', 'alone', 'c004')
@rule('login_pair', 'missing', 'c004')
def test_login_pair_only_user_c004():
    result = invoke(['--user', 'alpha'])
    expect_error(result, "Error: Option '-u' / '--user' cannot be used without option '--password'.")


@rule('login_pair', 'missing', 'c005')
@rule('login_pair', 'alone', 'c005')
def test_login_pair_all_but_user_c005():
    result = invoke(['--password', 'alpha'])
    expect_error(result, "Error: Option '--password' cannot be used without option '-u' / '--user'.")


@rule('login_pair', 'mixed-source', 'c006')
def test_login_pair_user_from_env_c006():
    result = invoke(['--password', 'alpha'], env={'APP_USER': 'alpha'})
    expect_ok(result, ["user='alpha'", "password='alpha'", 'host=None', 'port=None'])


@rule('login_pair', 'non-explicit', 'c007')
def test_login_pair_user_from_config_c007():
    result = invoke(['--password', 'alpha'], default_map={'user': 'alpha'})
    expect_error(result, "Error: Option '--password' cannot be used without option '-u' / '--user'.")


@rule('login_pair', 'non-explicit', 'c008')
def test_login_pair_user_from_default_c008():
    result = invoke(['--password', 'alpha'], defaults={'user': 'alpha'})
    expect_error(result, "Error: Option '--password' cannot be used without option '-u' / '--user'.")


@rule('login_pair', 'mixed-source', 'c009')
def test_login_pair_password_from_env_c009():
    result = invoke(['--user', 'alpha'], env={'APP_PASSWORD': 'alpha'})
    expect_ok(result, ["user='alpha'", "password='alpha'", 'host=None', 'port=None'])


@rule('login_pair', 'non-explicit', 'c010')
def test_login_pair_password_from_config_c010():
    result = invoke(['--user', 'alpha'], default_map={'password': 'alpha'})
    expect_error(result, "Error: Option '-u' / '--user' cannot be used without option '--password'.")


@rule('login_pair', 'non-explicit', 'c011')
def test_login_pair_password_from_default_c011():
    result = invoke(['--user', 'alpha'], defaults={'password': 'alpha'})
    expect_error(result, "Error: Option '-u' / '--user' cannot be used without option '--password'.")


@rule('address_pair', 'all', 'c012')
def test_address_pair_all_given_c012():
    result = invoke(['--host', 'alpha', '--port', 'alpha'])
    expect_ok(result, ['user=None', 'password=None', "host='alpha'", "port='alpha'"])


@rule('address_pair', 'all', 'c013')
def test_address_pair_all_given_reversed_c013():
    result = invoke(['--port', 'alpha', '--host', 'alpha'])
    expect_ok(result, ['user=None', 'password=None', "host='alpha'", "port='alpha'"])


@rule('address_pair', 'alone', 'c014')
@rule('address_pair', 'missing', 'c014')
def test_address_pair_only_host_c014():
    result = invoke(['--host', 'alpha'])
    expect_error(result, "Error: Option '--host' cannot be used without option '--port'.")


@rule('address_pair', 'missing', 'c015')
@rule('address_pair', 'alone', 'c015')
def test_address_pair_all_but_host_c015():
    result = invoke(['--port', 'alpha'])
    expect_error(result, "Error: Option '--port' cannot be used without option '--host'.")


@rule('address_pair', 'mixed-source', 'c016')
def test_address_pair_host_from_env_c016():
    result = invoke(['--port', 'alpha'], env={'APP_HOST': 'alpha'})
    expect_ok(result, ['user=None', 'password=None', "host='alpha'", "port='alpha'"])


@rule('address_pair', 'non-explicit', 'c017')
def test_address_pair_host_from_config_c017():
    result = invoke(['--port', 'alpha'], default_map={'host': 'alpha'})
    expect_error(result, "Error: Option '--port' cannot be used without option '--host'.")


@rule('address_pair', 'non-explicit', 'c018')
def test_address_pair_host_from_default_c018():
    result = invoke(['--port', 'alpha'], defaults={'host': 'alpha'})
    expect_error(result, "Error: Option '--port' cannot be used without option '--host'.")


@rule('address_pair', 'non-explicit', 'c019')
def test_address_pair_port_from_config_c019():
    result = invoke(['--host', 'alpha'], default_map={'port': 'alpha'})
    expect_error(result, "Error: Option '--host' cannot be used without option '--port'.")


@rule('address_pair', 'non-explicit', 'c020')
def test_address_pair_port_from_default_c020():
    result = invoke(['--host', 'alpha'], defaults={'port': 'alpha'})
    expect_error(result, "Error: Option '--host' cannot be used without option '--port'.")


@rule('login_pair', 'guard', 'c021')
def test_guard_login_pair_without_keyword_only_user_c021():
    result = invoke(['--user', 'alpha'], plain=True)
    expect_ok(result, ["user='alpha'", 'password=None', 'host=None', 'port=None'])


@rule('login_pair', 'guard', 'c022')
def test_guard_login_pair_without_keyword_all_but_user_c022():
    result = invoke(['--password', 'alpha'], plain=True)
    expect_ok(result, ['user=None', "password='alpha'", 'host=None', 'port=None'])


@rule('login_pair', 'guard', 'c023')
def test_guard_login_pair_without_keyword_user_from_config_c023():
    result = invoke(['--password', 'alpha'], default_map={'user': 'alpha'}, plain=True)
    expect_ok(result, ["user='alpha'", "password='alpha'", 'host=None', 'port=None'])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    (['--password', 'alpha', '--port', 'alpha'], {'APP_HOST': 'alpha'}, {'user': 'alpha', 'password': 'alpha'}, {}, "Error: Option '--password' cannot be used without option '-u' / '--user'."),
    (['--host', 'alpha'], {'APP_HOST': 'alpha'}, {'password': 'alpha', 'port': 'alpha'}, {'port': 'alpha', 'host': 'alpha'}, "Error: Option '--host' cannot be used without option '--port'."),
    (['--password', 'alpha'], {'APP_PASSWORD': 'alpha'}, {'password': 'alpha', 'port': 'alpha', 'user': 'alpha'}, {'password': 'alpha'}, "Error: Option '--password' cannot be used without option '-u' / '--user'."),
    (['--password', 'alpha', '--host', 'alpha'], {'APP_PASSWORD': 'alpha', 'APP_USER': 'alpha'}, {'host': 'alpha'}, {'host': 'alpha'}, "Error: Option '--host' cannot be used without option '--port'."),
    (['--user', 'alpha'], {'APP_HOST': 'alpha'}, {}, {'port': 'alpha'}, "Error: Option '-u' / '--user' cannot be used without option '--password'."),
    (['--password', 'alpha', '--user', 'alpha', '--host', 'alpha'], {'APP_HOST': 'alpha'}, {'password': 'alpha'}, {}, "Error: Option '--host' cannot be used without option '--port'."),
    (['--host', 'alpha', '--password', 'alpha'], {'APP_PASSWORD': 'alpha'}, {}, {'host': 'alpha'}, "Error: Option '--password' cannot be used without option '-u' / '--user'."),
    (['--host', 'alpha', '--port', 'alpha', '--password', 'alpha'], {'APP_USER': 'alpha'}, {'port': 'alpha', 'user': 'alpha'}, {'password': 'alpha'}, ["user='alpha'", "password='alpha'", "host='alpha'", "port='alpha'"]),
    (['--user', 'alpha', '--host', 'alpha'], {'APP_HOST': 'alpha'}, {'user': 'alpha', 'host': 'alpha'}, {'user': 'alpha'}, "Error: Option '-u' / '--user' cannot be used without option '--password'."),
    (['--host', 'alpha'], {'APP_USER': 'alpha'}, {'host': 'alpha', 'user': 'alpha'}, {'port': 'alpha'}, "Error: Option '-u' / '--user' cannot be used without option '--password'."),
    ([], {}, {}, {'password': 'alpha', 'port': 'alpha', 'host': 'alpha'}, ['user=None', "password='alpha'", "host='alpha'", "port='alpha'"]),
    (['--port', 'alpha', '--host', 'alpha', '--password', 'alpha'], {}, {}, {'host': 'alpha'}, "Error: Option '--password' cannot be used without option '-u' / '--user'."),
    (['--user', 'alpha', '--password', 'alpha'], {}, {}, {'password': 'alpha'}, ["user='alpha'", "password='alpha'", 'host=None', 'port=None']),
    (['--password', 'alpha'], {'APP_HOST': 'alpha'}, {'port': 'alpha'}, {}, "Error: Option '--password' cannot be used without option '-u' / '--user'."),
    (['--port', 'alpha', '--user', 'alpha', '--host', 'alpha'], {'APP_USER': 'alpha'}, {}, {'user': 'alpha'}, "Error: Option '-u' / '--user' cannot be used without option '--password'."),
    (['--user', 'alpha', '--host', 'alpha', '--port', 'alpha'], {}, {'password': 'alpha', 'user': 'alpha'}, {}, "Error: Option '-u' / '--user' cannot be used without option '--password'."),
    (['--port', 'alpha', '--password', 'alpha'], {'APP_HOST': 'alpha'}, {}, {'host': 'alpha'}, "Error: Option '--password' cannot be used without option '-u' / '--user'."),
    (['--user', 'alpha', '--password', 'alpha', '--port', 'alpha'], {'APP_USER': 'alpha', 'APP_PASSWORD': 'alpha'}, {'host': 'alpha', 'port': 'alpha'}, {'user': 'alpha', 'host': 'alpha', 'port': 'alpha'}, "Error: Option '--port' cannot be used without option '--host'."),
    (['--port', 'alpha', '--host', 'alpha', '--password', 'alpha', '--user', 'alpha'], {}, {'user': 'alpha'}, {}, ["user='alpha'", "password='alpha'", "host='alpha'", "port='alpha'"]),
    (['--password', 'alpha', '--port', 'alpha'], {'APP_HOST': 'alpha'}, {'password': 'alpha'}, {'host': 'alpha', 'user': 'alpha'}, "Error: Option '--password' cannot be used without option '-u' / '--user'."),
    ([], {'APP_USER': 'alpha', 'APP_PASSWORD': 'alpha'}, {'user': 'alpha', 'password': 'alpha', 'host': 'alpha'}, {}, ["user='alpha'", "password='alpha'", "host='alpha'", 'port=None']),
    (['--host', 'alpha', '--port', 'alpha'], {'APP_USER': 'alpha'}, {}, {}, "Error: Option '-u' / '--user' cannot be used without option '--password'."),
    (['--password', 'alpha'], {'APP_PASSWORD': 'alpha'}, {}, {'user': 'alpha', 'password': 'alpha'}, "Error: Option '--password' cannot be used without option '-u' / '--user'."),
    ([], {}, {'password': 'alpha'}, {}, ['user=None', "password='alpha'", 'host=None', 'port=None']),
    (['--port', 'alpha'], {}, {'password': 'alpha'}, {'port': 'alpha', 'host': 'alpha'}, "Error: Option '--port' cannot be used without option '--host'."),
    (['--password', 'alpha', '--host', 'alpha'], {'APP_PASSWORD': 'alpha', 'APP_HOST': 'alpha'}, {}, {'user': 'alpha'}, "Error: Option '--password' cannot be used without option '-u' / '--user'."),
    (['--port', 'alpha', '--user', 'alpha'], {}, {'host': 'alpha', 'port': 'alpha', 'password': 'alpha'}, {'host': 'alpha', 'password': 'alpha'}, "Error: Option '-u' / '--user' cannot be used without option '--password'."),
    (['--user', 'alpha'], {'APP_PASSWORD': 'alpha', 'APP_USER': 'alpha', 'APP_HOST': 'alpha'}, {'user': 'alpha'}, {'password': 'alpha', 'host': 'alpha'}, "Error: Option '--host' cannot be used without option '--port'."),
    (['--port', 'alpha', '--password', 'alpha'], {'APP_HOST': 'alpha'}, {'host': 'alpha', 'password': 'alpha'}, {'password': 'alpha'}, "Error: Option '--password' cannot be used without option '-u' / '--user'."),
    (['--host', 'alpha'], {'APP_USER': 'alpha'}, {'port': 'alpha'}, {'host': 'alpha'}, "Error: Option '-u' / '--user' cannot be used without option '--password'."),
    (['--password', 'alpha', '--user', 'alpha', '--host', 'alpha'], {}, {'user': 'alpha'}, {}, "Error: Option '--host' cannot be used without option '--port'."),
    (['--port', 'alpha', '--host', 'alpha'], {}, {}, {'port': 'alpha'}, ['user=None', 'password=None', "host='alpha'", "port='alpha'"]),
    (['--user', 'alpha', '--password', 'alpha'], {'APP_HOST': 'alpha'}, {'port': 'alpha', 'password': 'alpha', 'host': 'alpha'}, {}, "Error: Option '--host' cannot be used without option '--port'."),
    (['--port', 'alpha', '--host', 'alpha'], {'APP_PASSWORD': 'alpha'}, {'password': 'alpha'}, {}, "Error: Option '--password' cannot be used without option '-u' / '--user'."),
    (['--port', 'alpha'], {'APP_USER': 'alpha', 'APP_PASSWORD': 'alpha', 'APP_HOST': 'alpha'}, {'user': 'alpha', 'password': 'alpha'}, {}, ["user='alpha'", "password='alpha'", "host='alpha'", "port='alpha'"]),
    (['--password', 'alpha', '--user', 'alpha', '--host', 'alpha'], {}, {}, {}, "Error: Option '--host' cannot be used without option '--port'."),
    (['--user', 'alpha', '--port', 'alpha'], {}, {}, {}, "Error: Option '-u' / '--user' cannot be used without option '--password'."),
    (['--password', 'alpha', '--user', 'alpha', '--host', 'alpha', '--port', 'alpha'], {'APP_USER': 'alpha'}, {'password': 'alpha', 'user': 'alpha', 'host': 'alpha'}, {'host': 'alpha', 'port': 'alpha'}, ["user='alpha'", "password='alpha'", "host='alpha'", "port='alpha'"]),
    (['--host', 'alpha'], {}, {'port': 'alpha'}, {'password': 'alpha'}, "Error: Option '--host' cannot be used without option '--port'."),
    (['--port', 'alpha', '--host', 'alpha'], {'APP_PASSWORD': 'alpha'}, {'port': 'alpha', 'host': 'alpha'}, {'user': 'alpha', 'port': 'alpha'}, "Error: Option '--password' cannot be used without option '-u' / '--user'."),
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
