"""Feature tests for window, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ('APP_LIMIT',)


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.option('--limit', type=click.Window(), envvar='APP_LIMIT', **_default(defaults, 'limit', None))
    @click.option('--name', **_default(defaults, 'name', None))
    def cli(limit, name):
        click.echo(f"limit={limit!r}")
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
    assert not any(out.startswith(('limit=', 'name=')) for out in result.output.splitlines())


@rule('limit_src', 'single-source', 'c001')
@rule('limit_units', 'valid-unit', 'c001')
def test_limit_src_cli_only_c001():
    result = invoke(['--limit', '1s'])
    expect_ok(result, ['limit=1', 'name=None'])


@rule('limit_src', 'single-source', 'c002')
def test_limit_src_env_only_c002():
    result = invoke([], env={'APP_LIMIT': '2s'})
    expect_ok(result, ['limit=2', 'name=None'])


@rule('limit_src', 'single-source', 'c003')
def test_limit_src_config_only_c003():
    result = invoke([], default_map={'limit': '5s'})
    expect_ok(result, ['limit=5', 'name=None'])


@rule('limit_src', 'single-source', 'c004')
def test_limit_src_default_only_c004():
    result = invoke([], defaults={'limit': '10s'})
    expect_ok(result, ['limit=10', 'name=None'])


@rule('limit_src', 'source-pair', 'c005')
def test_limit_src_cli_and_env_c005():
    result = invoke(['--limit', '1s'], env={'APP_LIMIT': '2s'})
    expect_ok(result, ['limit=1', 'name=None'])


@rule('limit_src', 'source-pair', 'c006')
def test_limit_src_cli_and_config_c006():
    result = invoke(['--limit', '1s'], default_map={'limit': '5s'})
    expect_ok(result, ['limit=1', 'name=None'])


@rule('limit_src', 'source-pair', 'c007')
def test_limit_src_cli_and_default_c007():
    result = invoke(['--limit', '1s'], defaults={'limit': '10s'})
    expect_ok(result, ['limit=1', 'name=None'])


@rule('limit_src', 'source-pair', 'c008')
def test_limit_src_env_and_config_c008():
    result = invoke([], env={'APP_LIMIT': '2s'}, default_map={'limit': '5s'})
    expect_ok(result, ['limit=2', 'name=None'])


@rule('limit_src', 'source-pair', 'c009')
def test_limit_src_env_and_default_c009():
    result = invoke([], env={'APP_LIMIT': '2s'}, defaults={'limit': '10s'})
    expect_ok(result, ['limit=2', 'name=None'])


@rule('limit_src', 'source-pair', 'c010')
def test_limit_src_config_and_default_c010():
    result = invoke([], default_map={'limit': '5s'}, defaults={'limit': '10s'})
    expect_ok(result, ['limit=5', 'name=None'])


@rule('name_src', 'single-source', 'c011')
def test_name_src_cli_only_c011():
    result = invoke(['--name', 'alpha'])
    expect_ok(result, ['limit=None', "name='alpha'"])


@rule('name_src', 'single-source', 'c012')
def test_name_src_config_only_c012():
    result = invoke([], default_map={'name': 'beta'})
    expect_ok(result, ['limit=None', "name='beta'"])


@rule('name_src', 'single-source', 'c013')
def test_name_src_default_only_c013():
    result = invoke([], defaults={'name': 'gamma'})
    expect_ok(result, ['limit=None', "name='gamma'"])


@rule('name_src', 'source-pair', 'c014')
def test_name_src_cli_and_config_c014():
    result = invoke(['--name', 'alpha'], default_map={'name': 'beta'})
    expect_ok(result, ['limit=None', "name='alpha'"])


@rule('name_src', 'source-pair', 'c015')
def test_name_src_cli_and_default_c015():
    result = invoke(['--name', 'alpha'], defaults={'name': 'gamma'})
    expect_ok(result, ['limit=None', "name='alpha'"])


@rule('name_src', 'source-pair', 'c016')
def test_name_src_config_and_default_c016():
    result = invoke([], default_map={'name': 'beta'}, defaults={'name': 'gamma'})
    expect_ok(result, ['limit=None', "name='beta'"])


@rule('limit_units', 'valid-unit', 'c017')
def test_limit_units_unit_h_c017():
    result = invoke(['--limit', '1h'])
    expect_ok(result, ['limit=3600', 'name=None'])


@rule('limit_units', 'valid-unit', 'c018')
def test_limit_units_unit_m_c018():
    result = invoke(['--limit', '1m'])
    expect_ok(result, ['limit=60', 'name=None'])


@rule('limit_units', 'valid-all-units', 'c019')
def test_limit_units_all_units_c019():
    result = invoke(['--limit', '1h2m3s'])
    expect_ok(result, ['limit=3723', 'name=None'])


@rule('limit_units', 'valid-skip-unit', 'c020')
def test_limit_units_skip_middle_units_c020():
    result = invoke(['--limit', '1h5s'])
    expect_ok(result, ['limit=3605', 'name=None'])


@rule('limit_units', 'valid-bare', 'c021')
def test_limit_units_bare_number_c021():
    result = invoke(['--limit', '90'])
    expect_ok(result, ['limit=90', 'name=None'])


@rule('limit_units', 'valid-bare', 'c022')
def test_limit_units_bare_zero_c022():
    result = invoke(['--limit', '0'])
    expect_ok(result, ['limit=0', 'name=None'])


@rule('limit_units', 'valid-leading-zero', 'c023')
def test_limit_units_leading_zero_c023():
    result = invoke(['--limit', '007m'])
    expect_ok(result, ['limit=420', 'name=None'])


@rule('limit_units', 'valid-zero', 'c024')
def test_limit_units_zero_c024():
    result = invoke(['--limit', '0s'])
    expect_ok(result, ['limit=0', 'name=None'])


@rule('limit_units', 'valid-overfull', 'c025')
def test_limit_units_count_exceeds_next_unit_c025():
    result = invoke(['--limit', '90m'])
    expect_ok(result, ['limit=5400', 'name=None'])


@rule('limit_units', 'valid-whitespace', 'c026')
def test_limit_units_surrounding_whitespace_c026():
    result = invoke(['--limit', '  1m \t'])
    expect_ok(result, ['limit=60', 'name=None'])


@rule('limit_units', 'invalid-order', 'c027')
def test_limit_units_units_out_of_order_c027():
    result = invoke(['--limit', '30m1h'])
    expect_error(result, "Error: Invalid value for '--limit': '30m1h' is not a valid amount.")


@rule('limit_units', 'invalid-order', 'c028')
def test_limit_units_smallest_first_c028():
    result = invoke(['--limit', '5s1h'])
    expect_error(result, "Error: Invalid value for '--limit': '5s1h' is not a valid amount.")


@rule('limit_units', 'invalid-repeat', 'c029')
def test_limit_units_repeated_unit_c029():
    result = invoke(['--limit', '1m1m'])
    expect_error(result, "Error: Invalid value for '--limit': '1m1m' is not a valid amount.")


@rule('limit_units', 'invalid-case', 'c030')
def test_limit_units_uppercase_unit_c030():
    result = invoke(['--limit', '1M'])
    expect_error(result, "Error: Invalid value for '--limit': '1M' is not a valid amount.")


@rule('limit_units', 'invalid-space', 'c031')
def test_limit_units_internal_whitespace_c031():
    result = invoke(['--limit', '1h 30m'])
    expect_error(result, "Error: Invalid value for '--limit': '1h 30m' is not a valid amount.")


@rule('limit_units', 'invalid-sign', 'c032')
def test_limit_units_negative_c032():
    result = invoke(['--limit', '-5s'])
    expect_error(result, "Error: Invalid value for '--limit': '-5s' is not a valid amount.")


@rule('limit_units', 'invalid-sign', 'c033')
def test_limit_units_plus_sign_c033():
    result = invoke(['--limit', '+5s'])
    expect_error(result, "Error: Invalid value for '--limit': '+5s' is not a valid amount.")


@rule('limit_units', 'invalid-decimal', 'c034')
def test_limit_units_decimal_c034():
    result = invoke(['--limit', '1.5m'])
    expect_error(result, "Error: Invalid value for '--limit': '1.5m' is not a valid amount.")


@rule('limit_units', 'invalid-unit', 'c035')
def test_limit_units_unknown_unit_c035():
    result = invoke(['--limit', '1w'])
    expect_error(result, "Error: Invalid value for '--limit': '1w' is not a valid amount.")


@rule('limit_units', 'invalid-tail', 'c036')
def test_limit_units_unit_less_tail_c036():
    result = invoke(['--limit', '1m30'])
    expect_error(result, "Error: Invalid value for '--limit': '1m30' is not a valid amount.")


@rule('limit_units', 'invalid-tail', 'c037')
def test_limit_units_unit_without_number_c037():
    result = invoke(['--limit', 'm'])
    expect_error(result, "Error: Invalid value for '--limit': 'm' is not a valid amount.")


@rule('limit_units', 'invalid-empty', 'c038')
def test_limit_units_empty_c038():
    result = invoke(['--limit', ''])
    expect_error(result, "Error: Invalid value for '--limit': '' is not a valid amount.")


@rule('limit_units', 'invalid-empty', 'c039')
def test_limit_units_blank_c039():
    result = invoke(['--limit', '   '])
    expect_error(result, "Error: Invalid value for '--limit': '   ' is not a valid amount.")


@rule('limit_units', 'invalid-digits', 'c040')
def test_limit_units_non_ascii_digits_c040():
    result = invoke(['--limit', '١٢s'])
    expect_error(result, "Error: Invalid value for '--limit': '١٢s' is not a valid amount.")


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {'APP_LIMIT': '2s'}, {}, {'limit': '1x'}, ['limit=2', 'name=None']),
    ([], {}, {'limit': '1h1s'}, {'name': 'delta'}, ['limit=3601', "name='delta'"]),
    (['--name', 'gamma'], {}, {}, {'name': 'gamma', 'limit': '45h'}, ['limit=162000', "name='gamma'"]),
    (['--limit', '2m', '--name', 'alpha'], {}, {'limit': '1H'}, {}, ['limit=120', "name='alpha'"]),
    ([], {}, {'name': 'alpha'}, {'limit': '59s'}, ['limit=59', "name='alpha'"]),
    ([], {}, {'name': 'delta'}, {}, ['limit=None', "name='delta'"]),
    ([], {}, {'limit': '1H', 'name': 'delta'}, {'limit': '5m'}, "Error: Invalid value for '--limit': '1H' is not a valid amount."),
    (['--limit', '1h'], {}, {}, {'limit': '59s'}, ['limit=3600', 'name=None']),
    (['--limit', '1h1s'], {}, {}, {}, ['limit=3601', 'name=None']),
    ([], {}, {'name': 'gamma'}, {}, ['limit=None', "name='gamma'"]),
    (['--name', 'delta'], {}, {}, {}, ['limit=None', "name='delta'"]),
    ([], {}, {'limit': '59s', 'name': 'delta'}, {}, ['limit=59', "name='delta'"]),
    (['--limit', '1H'], {}, {'limit': '45h'}, {'name': 'gamma'}, "Error: Invalid value for '--limit': '1H' is not a valid amount."),
    (['--name', 'beta'], {}, {}, {'name': 'beta'}, ['limit=None', "name='beta'"]),
    (['--name', 'gamma', '--limit', '1h1s'], {'APP_LIMIT': '1h1s'}, {}, {}, ['limit=3601', "name='gamma'"]),
    ([], {}, {'name': 'delta'}, {'limit': '5h', 'name': 'alpha'}, ['limit=18000', "name='delta'"]),
    (['--limit', '2m'], {}, {'limit': '1h'}, {}, ['limit=120', 'name=None']),
    ([], {}, {}, {}, ['limit=None', 'name=None']),
    (['--name', 'gamma'], {'APP_LIMIT': ''}, {}, {'limit': '5m'}, ['limit=300', "name='gamma'"]),
    (['--name', 'beta', '--limit', '1H'], {'APP_LIMIT': '2s'}, {}, {}, "Error: Invalid value for '--limit': '1H' is not a valid amount."),
    (['--limit', '1h'], {}, {}, {}, ['limit=3600', 'name=None']),
    ([], {}, {}, {'limit': '1x'}, "Error: Invalid value for '--limit': '1x' is not a valid amount."),
    (['--limit', '45h'], {}, {}, {'name': 'delta'}, ['limit=162000', "name='delta'"]),
    (['--limit', '1x'], {}, {}, {}, "Error: Invalid value for '--limit': '1x' is not a valid amount."),
    (['--name', 'gamma'], {}, {}, {}, ['limit=None', "name='gamma'"]),
    (['--name', 'gamma'], {}, {'limit': '1m'}, {'limit': '0'}, ['limit=60', "name='gamma'"]),
    ([], {'APP_LIMIT': '2s'}, {}, {}, ['limit=2', 'name=None']),
    (['--name', 'delta'], {'APP_LIMIT': '1x'}, {}, {}, "Error: Invalid value for '--limit': '1x' is not a valid amount."),
    (['--limit', '59s'], {'APP_LIMIT': '2h'}, {}, {}, ['limit=59', 'name=None']),
    (['--name', 'beta', '--limit', '10h'], {}, {'name': 'alpha'}, {}, ['limit=36000', "name='beta'"]),
    ([], {'APP_LIMIT': '2h'}, {}, {'limit': '5s'}, ['limit=7200', 'name=None']),
    (['--limit', '2s'], {}, {}, {'name': 'alpha'}, ['limit=2', "name='alpha'"]),
    (['--limit', '2m'], {}, {}, {}, ['limit=120', 'name=None']),
    (['--name', 'alpha'], {}, {}, {}, ['limit=None', "name='alpha'"]),
    (['--name', 'beta'], {'APP_LIMIT': '5m'}, {'limit': '2s'}, {}, ['limit=300', "name='beta'"]),
    (['--name', 'alpha'], {}, {'name': 'gamma'}, {}, ['limit=None', "name='alpha'"]),
    (['--limit', '5h', '--name', 'gamma'], {}, {}, {}, ['limit=18000', "name='gamma'"]),
    (['--name', 'gamma'], {'APP_LIMIT': '45m'}, {'name': 'gamma'}, {'limit': '1x'}, ['limit=2700', "name='gamma'"]),
    ([], {}, {'limit': '1h'}, {'limit': '2m'}, ['limit=3600', 'name=None']),
    (['--limit', '45h'], {}, {'name': 'gamma'}, {'name': 'alpha'}, ['limit=162000', "name='gamma'"]),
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
