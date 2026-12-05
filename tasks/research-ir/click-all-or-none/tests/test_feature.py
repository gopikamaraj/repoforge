"""Feature tests for all-or-none, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ('APP_CERT', 'APP_KEY', 'APP_PROXY_HOST')


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli', **({} if plain else {'all_or_none': [['cert', 'key'], ['proxy_host', 'proxy_port', 'proxy_user']]}))
    @click.option('-v', '--verbose', is_flag=True, **_default(defaults, 'verbose', None))
    @click.option('--cert', envvar='APP_CERT', **_default(defaults, 'cert', None))
    @click.option('--key', envvar='APP_KEY', **_default(defaults, 'key', None))
    @click.option('--proxy-host', envvar='APP_PROXY_HOST', **_default(defaults, 'proxy_host', None))
    @click.option('--proxy-port', **_default(defaults, 'proxy_port', None))
    @click.option('--proxy-user', **_default(defaults, 'proxy_user', None))
    def cli(verbose, cert, key, proxy_host, proxy_port, proxy_user):
        click.echo(f"verbose={verbose!r}")
        click.echo(f"cert={cert!r}")
        click.echo(f"key={key!r}")
        click.echo(f"proxy_host={proxy_host!r}")
        click.echo(f"proxy_port={proxy_port!r}")
        click.echo(f"proxy_user={proxy_user!r}")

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
    assert not any(out.startswith(('verbose=', 'cert=', 'key=', 'proxy_host=', 'proxy_port=', 'proxy_user=')) for out in result.output.splitlines())


@rule('tls_group', 'none', 'c001')
@rule('proxy_group', 'none', 'c001')
def test_tls_group_none_given_c001():
    result = invoke([])
    expect_ok(result, ['verbose=False', 'cert=None', 'key=None', 'proxy_host=None', 'proxy_port=None', 'proxy_user=None'])


@rule('tls_group', 'all', 'c002')
def test_tls_group_all_given_c002():
    result = invoke(['--cert', 'alpha', '--key', 'alpha'])
    expect_ok(result, ['verbose=False', "cert='alpha'", "key='alpha'", 'proxy_host=None', 'proxy_port=None', 'proxy_user=None'])


@rule('tls_group', 'all', 'c003')
def test_tls_group_all_given_reversed_c003():
    result = invoke(['--key', 'alpha', '--cert', 'alpha'])
    expect_ok(result, ['verbose=False', "cert='alpha'", "key='alpha'", 'proxy_host=None', 'proxy_port=None', 'proxy_user=None'])


@rule('tls_group', 'alone', 'c004')
@rule('tls_group', 'missing', 'c004')
def test_tls_group_only_cert_c004():
    result = invoke(['--cert', 'alpha'])
    expect_error(result, "Error: Option '--key' is required when option '--cert' is used.")


@rule('tls_group', 'missing', 'c005')
@rule('tls_group', 'alone', 'c005')
def test_tls_group_all_but_cert_c005():
    result = invoke(['--key', 'alpha'])
    expect_error(result, "Error: Option '--cert' is required when option '--key' is used.")


@rule('tls_group', 'mixed-source', 'c006')
def test_tls_group_cert_from_env_c006():
    result = invoke(['--key', 'alpha'], env={'APP_CERT': 'alpha'})
    expect_ok(result, ['verbose=False', "cert='alpha'", "key='alpha'", 'proxy_host=None', 'proxy_port=None', 'proxy_user=None'])


@rule('tls_group', 'non-explicit', 'c007')
def test_tls_group_cert_from_config_c007():
    result = invoke(['--key', 'alpha'], default_map={'cert': 'alpha'})
    expect_error(result, "Error: Option '--cert' is required when option '--key' is used.")


@rule('tls_group', 'non-explicit', 'c008')
def test_tls_group_cert_from_default_c008():
    result = invoke(['--key', 'alpha'], defaults={'cert': 'alpha'})
    expect_error(result, "Error: Option '--cert' is required when option '--key' is used.")


@rule('tls_group', 'mixed-source', 'c009')
def test_tls_group_key_from_env_c009():
    result = invoke(['--cert', 'alpha'], env={'APP_KEY': 'alpha'})
    expect_ok(result, ['verbose=False', "cert='alpha'", "key='alpha'", 'proxy_host=None', 'proxy_port=None', 'proxy_user=None'])


@rule('tls_group', 'non-explicit', 'c010')
def test_tls_group_key_from_config_c010():
    result = invoke(['--cert', 'alpha'], default_map={'key': 'alpha'})
    expect_error(result, "Error: Option '--key' is required when option '--cert' is used.")


@rule('tls_group', 'non-explicit', 'c011')
def test_tls_group_key_from_default_c011():
    result = invoke(['--cert', 'alpha'], defaults={'key': 'alpha'})
    expect_error(result, "Error: Option '--key' is required when option '--cert' is used.")


@rule('proxy_group', 'all', 'c012')
def test_proxy_group_all_given_c012():
    result = invoke(['--proxy-host', 'alpha', '--proxy-port', 'alpha', '--proxy-user', 'alpha'])
    expect_ok(result, ['verbose=False', 'cert=None', 'key=None', "proxy_host='alpha'", "proxy_port='alpha'", "proxy_user='alpha'"])


@rule('proxy_group', 'all', 'c013')
def test_proxy_group_all_given_reversed_c013():
    result = invoke(['--proxy-user', 'alpha', '--proxy-port', 'alpha', '--proxy-host', 'alpha'])
    expect_ok(result, ['verbose=False', 'cert=None', 'key=None', "proxy_host='alpha'", "proxy_port='alpha'", "proxy_user='alpha'"])


@rule('proxy_group', 'alone', 'c014')
def test_proxy_group_only_proxy_host_c014():
    result = invoke(['--proxy-host', 'alpha'])
    expect_error(result, "Error: Option '--proxy-port' is required when option '--proxy-host' is used.")


@rule('proxy_group', 'missing', 'c015')
def test_proxy_group_all_but_proxy_host_c015():
    result = invoke(['--proxy-port', 'alpha', '--proxy-user', 'alpha'])
    expect_error(result, "Error: Option '--proxy-host' is required when option '--proxy-port' is used.")


@rule('proxy_group', 'mixed-source', 'c016')
def test_proxy_group_proxy_host_from_env_c016():
    result = invoke(['--proxy-port', 'alpha', '--proxy-user', 'alpha'], env={'APP_PROXY_HOST': 'alpha'})
    expect_ok(result, ['verbose=False', 'cert=None', 'key=None', "proxy_host='alpha'", "proxy_port='alpha'", "proxy_user='alpha'"])


@rule('proxy_group', 'non-explicit', 'c017')
def test_proxy_group_proxy_host_from_config_c017():
    result = invoke(['--proxy-port', 'alpha', '--proxy-user', 'alpha'], default_map={'proxy_host': 'alpha'})
    expect_error(result, "Error: Option '--proxy-host' is required when option '--proxy-port' is used.")


@rule('proxy_group', 'non-explicit', 'c018')
def test_proxy_group_proxy_host_from_default_c018():
    result = invoke(['--proxy-port', 'alpha', '--proxy-user', 'alpha'], defaults={'proxy_host': 'alpha'})
    expect_error(result, "Error: Option '--proxy-host' is required when option '--proxy-port' is used.")


@rule('proxy_group', 'alone', 'c019')
def test_proxy_group_only_proxy_port_c019():
    result = invoke(['--proxy-port', 'alpha'])
    expect_error(result, "Error: Option '--proxy-host' is required when option '--proxy-port' is used.")


@rule('proxy_group', 'missing', 'c020')
def test_proxy_group_all_but_proxy_port_c020():
    result = invoke(['--proxy-host', 'alpha', '--proxy-user', 'alpha'])
    expect_error(result, "Error: Option '--proxy-port' is required when option '--proxy-host' is used.")


@rule('proxy_group', 'non-explicit', 'c021')
def test_proxy_group_proxy_port_from_config_c021():
    result = invoke(['--proxy-host', 'alpha', '--proxy-user', 'alpha'], default_map={'proxy_port': 'alpha'})
    expect_error(result, "Error: Option '--proxy-port' is required when option '--proxy-host' is used.")


@rule('proxy_group', 'non-explicit', 'c022')
def test_proxy_group_proxy_port_from_default_c022():
    result = invoke(['--proxy-host', 'alpha', '--proxy-user', 'alpha'], defaults={'proxy_port': 'alpha'})
    expect_error(result, "Error: Option '--proxy-port' is required when option '--proxy-host' is used.")


@rule('proxy_group', 'alone', 'c023')
def test_proxy_group_only_proxy_user_c023():
    result = invoke(['--proxy-user', 'alpha'])
    expect_error(result, "Error: Option '--proxy-host' is required when option '--proxy-user' is used.")


@rule('proxy_group', 'missing', 'c024')
def test_proxy_group_all_but_proxy_user_c024():
    result = invoke(['--proxy-host', 'alpha', '--proxy-port', 'alpha'])
    expect_error(result, "Error: Option '--proxy-user' is required when option '--proxy-host' is used.")


@rule('proxy_group', 'non-explicit', 'c025')
def test_proxy_group_proxy_user_from_config_c025():
    result = invoke(['--proxy-host', 'alpha', '--proxy-port', 'alpha'], default_map={'proxy_user': 'alpha'})
    expect_error(result, "Error: Option '--proxy-user' is required when option '--proxy-host' is used.")


@rule('proxy_group', 'non-explicit', 'c026')
def test_proxy_group_proxy_user_from_default_c026():
    result = invoke(['--proxy-host', 'alpha', '--proxy-port', 'alpha'], defaults={'proxy_user': 'alpha'})
    expect_error(result, "Error: Option '--proxy-user' is required when option '--proxy-host' is used.")


@rule('tls_group', 'guard', 'c027')
def test_guard_tls_group_without_keyword_only_cert_c027():
    result = invoke(['--cert', 'alpha'], plain=True)
    expect_ok(result, ['verbose=False', "cert='alpha'", 'key=None', 'proxy_host=None', 'proxy_port=None', 'proxy_user=None'])


@rule('tls_group', 'guard', 'c028')
def test_guard_tls_group_without_keyword_all_but_cert_c028():
    result = invoke(['--key', 'alpha'], plain=True)
    expect_ok(result, ['verbose=False', 'cert=None', "key='alpha'", 'proxy_host=None', 'proxy_port=None', 'proxy_user=None'])


@rule('tls_group', 'guard', 'c029')
def test_guard_tls_group_without_keyword_cert_from_config_c029():
    result = invoke(['--key', 'alpha'], default_map={'cert': 'alpha'}, plain=True)
    expect_ok(result, ['verbose=False', "cert='alpha'", "key='alpha'", 'proxy_host=None', 'proxy_port=None', 'proxy_user=None'])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    (['--key', 'alpha', '--proxy-port', 'alpha'], {'APP_PROXY_HOST': 'alpha', 'APP_CERT': 'alpha'}, {'key': 'alpha'}, {}, "Error: Option '--proxy-user' is required when option '--proxy-host' is used."),
    (['--proxy-host', 'alpha', '--proxy-user', 'alpha', '--cert', 'alpha', '--proxy-port', 'alpha'], {'APP_PROXY_HOST': 'alpha', 'APP_CERT': 'alpha'}, {'proxy_host': 'alpha', 'key': 'alpha', 'proxy_port': 'alpha'}, {'key': 'alpha'}, "Error: Option '--key' is required when option '--cert' is used."),
    (['--proxy-user', 'alpha', '--key', 'alpha'], {}, {'proxy_host': 'alpha', 'proxy_user': 'alpha', 'proxy_port': 'alpha', 'key': 'alpha', 'verbose': False}, {'verbose': False, 'cert': 'alpha'}, "Error: Option '--cert' is required when option '--key' is used."),
    (['--proxy-host', 'alpha', '--key', 'alpha'], {}, {'verbose': False, 'key': 'alpha'}, {}, "Error: Option '--cert' is required when option '--key' is used."),
    (['--proxy-user', 'alpha', '--proxy-host', 'alpha', '--cert', 'alpha'], {}, {'proxy_host': 'alpha'}, {'proxy_port': 'alpha'}, "Error: Option '--key' is required when option '--cert' is used."),
    (['--key', 'alpha', '--cert', 'alpha'], {}, {'verbose': False, 'proxy_port': 'alpha'}, {'key': 'alpha', 'verbose': True}, ['verbose=False', "cert='alpha'", "key='alpha'", 'proxy_host=None', "proxy_port='alpha'", 'proxy_user=None']),
    (['--cert', 'alpha', '--verbose', '--proxy-host', 'alpha'], {'APP_CERT': 'alpha'}, {'cert': 'alpha', 'proxy_host': 'alpha'}, {'proxy_port': 'alpha', 'proxy_user': 'alpha'}, "Error: Option '--key' is required when option '--cert' is used."),
    (['--proxy-host', 'alpha', '--proxy-port', 'alpha'], {'APP_CERT': 'alpha'}, {}, {'proxy_port': 'alpha', 'verbose': False, 'key': 'alpha'}, "Error: Option '--key' is required when option '--cert' is used."),
    (['--proxy-user', 'alpha', '--proxy-host', 'alpha', '--verbose', '--key', 'alpha'], {'APP_KEY': 'alpha'}, {}, {'proxy_host': 'alpha', 'key': 'alpha'}, "Error: Option '--cert' is required when option '--key' is used."),
    (['--proxy-port', 'alpha', '--proxy-host', 'alpha', '--verbose'], {'APP_KEY': 'alpha', 'APP_PROXY_HOST': 'alpha', 'APP_CERT': 'alpha'}, {'proxy_user': 'alpha'}, {'proxy_port': 'alpha', 'verbose': True}, "Error: Option '--proxy-user' is required when option '--proxy-host' is used."),
    (['--cert', 'alpha', '--proxy-port', 'alpha', '--verbose'], {'APP_PROXY_HOST': 'alpha', 'APP_CERT': 'alpha'}, {}, {'cert': 'alpha'}, "Error: Option '--key' is required when option '--cert' is used."),
    (['--proxy-host', 'alpha', '--proxy-user', 'alpha', '--proxy-port', 'alpha'], {}, {}, {'verbose': True, 'proxy_port': 'alpha', 'cert': 'alpha'}, ['verbose=True', "cert='alpha'", 'key=None', "proxy_host='alpha'", "proxy_port='alpha'", "proxy_user='alpha'"]),
    (['--proxy-host', 'alpha', '--verbose', '--cert', 'alpha', '--proxy-user', 'alpha', '--proxy-port', 'alpha'], {'APP_CERT': 'alpha'}, {'proxy_host': 'alpha'}, {'verbose': False, 'cert': 'alpha', 'key': 'alpha'}, "Error: Option '--key' is required when option '--cert' is used."),
    (['--verbose', '--proxy-port', 'alpha', '--cert', 'alpha', '--key', 'alpha'], {}, {'proxy_user': 'alpha', 'verbose': True, 'key': 'alpha'}, {'proxy_port': 'alpha', 'cert': 'alpha'}, "Error: Option '--proxy-host' is required when option '--proxy-port' is used."),
    (['--proxy-user', 'alpha', '--proxy-host', 'alpha'], {'APP_PROXY_HOST': 'alpha'}, {'proxy_host': 'alpha'}, {'proxy_port': 'alpha'}, "Error: Option '--proxy-port' is required when option '--proxy-host' is used."),
    (['--proxy-user', 'alpha', '--verbose'], {'APP_CERT': 'alpha'}, {'verbose': True}, {'proxy_port': 'alpha'}, "Error: Option '--key' is required when option '--cert' is used."),
    (['--verbose', '--key', 'alpha', '--proxy-port', 'alpha'], {}, {}, {'proxy_port': 'alpha'}, "Error: Option '--cert' is required when option '--key' is used."),
    ([], {}, {'cert': 'alpha', 'verbose': False}, {'proxy_port': 'alpha', 'verbose': True}, ['verbose=False', "cert='alpha'", 'key=None', 'proxy_host=None', "proxy_port='alpha'", 'proxy_user=None']),
    (['--proxy-host', 'alpha', '--verbose'], {}, {'proxy_port': 'alpha', 'proxy_user': 'alpha'}, {'proxy_port': 'alpha', 'key': 'alpha', 'proxy_user': 'alpha'}, "Error: Option '--proxy-port' is required when option '--proxy-host' is used."),
    (['--proxy-host', 'alpha', '--key', 'alpha', '--verbose', '--proxy-user', 'alpha'], {'APP_PROXY_HOST': 'alpha'}, {'key': 'alpha'}, {'proxy_port': 'alpha', 'verbose': True, 'proxy_user': 'alpha'}, "Error: Option '--cert' is required when option '--key' is used."),
    (['--proxy-user', 'alpha', '--verbose', '--cert', 'alpha', '--key', 'alpha'], {'APP_CERT': 'alpha'}, {'proxy_user': 'alpha', 'proxy_host': 'alpha'}, {'proxy_user': 'alpha'}, "Error: Option '--proxy-host' is required when option '--proxy-user' is used."),
    (['--verbose', '--proxy-port', 'alpha', '--key', 'alpha'], {'APP_CERT': 'alpha'}, {'verbose': False}, {'proxy_user': 'alpha', 'key': 'alpha'}, "Error: Option '--proxy-host' is required when option '--proxy-port' is used."),
    (['--verbose', '--proxy-host', 'alpha'], {'APP_KEY': 'alpha'}, {'proxy_port': 'alpha', 'proxy_user': 'alpha', 'verbose': True, 'cert': 'alpha'}, {'cert': 'alpha', 'proxy_host': 'alpha'}, "Error: Option '--cert' is required when option '--key' is used."),
    (['--proxy-port', 'alpha', '--cert', 'alpha', '--key', 'alpha', '--proxy-host', 'alpha', '--verbose'], {'APP_KEY': 'alpha', 'APP_PROXY_HOST': 'alpha'}, {'proxy_user': 'alpha'}, {'proxy_port': 'alpha', 'cert': 'alpha'}, "Error: Option '--proxy-user' is required when option '--proxy-host' is used."),
    ([], {'APP_CERT': 'alpha', 'APP_PROXY_HOST': 'alpha'}, {'cert': 'alpha', 'key': 'alpha'}, {'verbose': True, 'proxy_user': 'alpha'}, "Error: Option '--key' is required when option '--cert' is used."),
    (['--proxy-host', 'alpha', '--key', 'alpha'], {}, {'proxy_user': 'alpha', 'proxy_port': 'alpha', 'verbose': True}, {'verbose': True}, "Error: Option '--cert' is required when option '--key' is used."),
    (['--proxy-user', 'alpha', '--verbose'], {'APP_PROXY_HOST': 'alpha', 'APP_KEY': 'alpha'}, {'key': 'alpha', 'proxy_user': 'alpha'}, {'proxy_user': 'alpha'}, "Error: Option '--cert' is required when option '--key' is used."),
    (['--proxy-user', 'alpha'], {'APP_CERT': 'alpha'}, {'proxy_user': 'alpha', 'cert': 'alpha'}, {'verbose': True, 'proxy_user': 'alpha', 'key': 'alpha'}, "Error: Option '--key' is required when option '--cert' is used."),
    (['--key', 'alpha'], {'APP_PROXY_HOST': 'alpha', 'APP_CERT': 'alpha'}, {'verbose': True}, {'key': 'alpha'}, "Error: Option '--proxy-port' is required when option '--proxy-host' is used."),
    (['--verbose', '--cert', 'alpha', '--proxy-host', 'alpha'], {}, {'verbose': False, 'cert': 'alpha', 'proxy_host': 'alpha', 'proxy_port': 'alpha'}, {'key': 'alpha'}, "Error: Option '--key' is required when option '--cert' is used."),
    (['--proxy-user', 'alpha', '--proxy-port', 'alpha'], {'APP_KEY': 'alpha'}, {'cert': 'alpha', 'proxy_port': 'alpha', 'proxy_host': 'alpha'}, {'cert': 'alpha', 'key': 'alpha', 'proxy_port': 'alpha'}, "Error: Option '--cert' is required when option '--key' is used."),
    (['--key', 'alpha', '--proxy-port', 'alpha'], {}, {'proxy_user': 'alpha'}, {}, "Error: Option '--cert' is required when option '--key' is used."),
    (['--verbose', '--cert', 'alpha', '--proxy-port', 'alpha'], {'APP_CERT': 'alpha', 'APP_PROXY_HOST': 'alpha'}, {'proxy_port': 'alpha'}, {'key': 'alpha', 'verbose': False}, "Error: Option '--key' is required when option '--cert' is used."),
    (['--key', 'alpha', '--proxy-user', 'alpha', '--verbose', '--proxy-port', 'alpha', '--cert', 'alpha'], {}, {'proxy_user': 'alpha', 'proxy_port': 'alpha', 'cert': 'alpha'}, {'proxy_port': 'alpha'}, "Error: Option '--proxy-host' is required when option '--proxy-port' is used."),
    (['--verbose', '--proxy-user', 'alpha'], {}, {}, {}, "Error: Option '--proxy-host' is required when option '--proxy-user' is used."),
    (['--proxy-host', 'alpha', '--proxy-user', 'alpha', '--verbose', '--proxy-port', 'alpha', '--key', 'alpha'], {'APP_KEY': 'alpha'}, {'proxy_user': 'alpha', 'verbose': True}, {'proxy_user': 'alpha', 'proxy_port': 'alpha', 'key': 'alpha'}, "Error: Option '--cert' is required when option '--key' is used."),
    (['--proxy-port', 'alpha', '--cert', 'alpha', '--key', 'alpha'], {}, {'key': 'alpha', 'proxy_user': 'alpha'}, {'key': 'alpha'}, "Error: Option '--proxy-host' is required when option '--proxy-port' is used."),
    (['--proxy-port', 'alpha', '--verbose'], {'APP_CERT': 'alpha'}, {}, {'proxy_port': 'alpha'}, "Error: Option '--key' is required when option '--cert' is used."),
    (['--proxy-user', 'alpha', '--verbose', '--proxy-host', 'alpha'], {}, {}, {'verbose': False, 'proxy_host': 'alpha'}, "Error: Option '--proxy-port' is required when option '--proxy-host' is used."),
    (['--proxy-port', 'alpha', '--proxy-user', 'alpha', '--key', 'alpha', '--cert', 'alpha'], {}, {'verbose': False, 'cert': 'alpha'}, {'key': 'alpha'}, "Error: Option '--proxy-host' is required when option '--proxy-port' is used."),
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
