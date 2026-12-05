"""Feature tests for quantity, generated from its IR by RepoForge (Phase 0).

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
    @click.option('--limit', type=click.Quantity(), envvar='APP_LIMIT', **_default(defaults, 'limit', None))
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
@rule('limit_range_min', 'min-n', 'c001')
def test_limit_src_cli_only_c001():
    result = invoke(['--limit', '1u'])
    expect_ok(result, ['limit=1', 'name=None'])


@rule('limit_src', 'single-source', 'c002')
def test_limit_src_env_only_c002():
    result = invoke([], env={'APP_LIMIT': '10u'})
    expect_ok(result, ['limit=10', 'name=None'])


@rule('limit_src', 'single-source', 'c003')
def test_limit_src_config_only_c003():
    result = invoke([], default_map={'limit': '2u'})
    expect_ok(result, ['limit=2', 'name=None'])


@rule('limit_src', 'single-source', 'c004')
def test_limit_src_default_only_c004():
    result = invoke([], defaults={'limit': '5u'})
    expect_ok(result, ['limit=5', 'name=None'])


@rule('limit_src', 'source-pair', 'c005')
def test_limit_src_cli_and_env_c005():
    result = invoke(['--limit', '1u'], env={'APP_LIMIT': '10u'})
    expect_ok(result, ['limit=1', 'name=None'])


@rule('limit_src', 'source-pair', 'c006')
def test_limit_src_cli_and_config_c006():
    result = invoke(['--limit', '1u'], default_map={'limit': '2u'})
    expect_ok(result, ['limit=1', 'name=None'])


@rule('limit_src', 'source-pair', 'c007')
def test_limit_src_cli_and_default_c007():
    result = invoke(['--limit', '1u'], defaults={'limit': '5u'})
    expect_ok(result, ['limit=1', 'name=None'])


@rule('limit_src', 'source-pair', 'c008')
def test_limit_src_env_and_config_c008():
    result = invoke([], env={'APP_LIMIT': '10u'}, default_map={'limit': '2u'})
    expect_ok(result, ['limit=10', 'name=None'])


@rule('limit_src', 'source-pair', 'c009')
def test_limit_src_env_and_default_c009():
    result = invoke([], env={'APP_LIMIT': '10u'}, defaults={'limit': '5u'})
    expect_ok(result, ['limit=10', 'name=None'])


@rule('limit_src', 'source-pair', 'c010')
def test_limit_src_config_and_default_c010():
    result = invoke([], default_map={'limit': '2u'}, defaults={'limit': '5u'})
    expect_ok(result, ['limit=2', 'name=None'])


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
def test_limit_units_unit_k_c017():
    result = invoke(['--limit', '1k'])
    expect_error(result, "Error: Invalid value for '--limit': must be at most 10, got '1k'.")


@rule('limit_units', 'valid-all-units', 'c018')
def test_limit_units_all_units_c018():
    result = invoke(['--limit', '1k2u'])
    expect_error(result, "Error: Invalid value for '--limit': must be at most 10, got '1k2u'.")


@rule('limit_units', 'valid-bare', 'c019')
def test_limit_units_bare_number_c019():
    result = invoke(['--limit', '90'])
    expect_error(result, "Error: Invalid value for '--limit': must be at most 10, got '90'.")


@rule('limit_units', 'valid-bare', 'c020')
def test_limit_units_bare_zero_c020():
    result = invoke(['--limit', '0'])
    expect_error(result, "Error: Invalid value for '--limit': must be at least 1, got '0'.")


@rule('limit_units', 'valid-leading-zero', 'c021')
def test_limit_units_leading_zero_c021():
    result = invoke(['--limit', '007k'])
    expect_error(result, "Error: Invalid value for '--limit': must be at most 10, got '007k'.")


@rule('limit_units', 'valid-zero', 'c022')
@rule('limit_range_min', 'min-n-1', 'c022')
def test_limit_units_zero_c022():
    result = invoke(['--limit', '0u'])
    expect_error(result, "Error: Invalid value for '--limit': must be at least 1, got '0u'.")


@rule('limit_units', 'valid-overfull', 'c023')
def test_limit_units_count_exceeds_next_unit_c023():
    result = invoke(['--limit', '90k'])
    expect_error(result, "Error: Invalid value for '--limit': must be at most 10, got '90k'.")


@rule('limit_units', 'valid-whitespace', 'c024')
def test_limit_units_surrounding_whitespace_c024():
    result = invoke(['--limit', '  1u \t'])
    expect_ok(result, ['limit=1', 'name=None'])


@rule('limit_units', 'invalid-order', 'c025')
def test_limit_units_units_out_of_order_c025():
    result = invoke(['--limit', '30k1k'])
    expect_error(result, "Error: Invalid value for '--limit': '30k1k' is not a valid amount.")


@rule('limit_units', 'invalid-order', 'c026')
def test_limit_units_smallest_first_c026():
    result = invoke(['--limit', '5u1k'])
    expect_error(result, "Error: Invalid value for '--limit': '5u1k' is not a valid amount.")


@rule('limit_units', 'invalid-repeat', 'c027')
def test_limit_units_repeated_unit_c027():
    result = invoke(['--limit', '1u1u'])
    expect_error(result, "Error: Invalid value for '--limit': '1u1u' is not a valid amount.")


@rule('limit_units', 'invalid-case', 'c028')
def test_limit_units_uppercase_unit_c028():
    result = invoke(['--limit', '1U'])
    expect_error(result, "Error: Invalid value for '--limit': '1U' is not a valid amount.")


@rule('limit_units', 'invalid-space', 'c029')
def test_limit_units_internal_whitespace_c029():
    result = invoke(['--limit', '1k 30k'])
    expect_error(result, "Error: Invalid value for '--limit': '1k 30k' is not a valid amount.")


@rule('limit_units', 'invalid-sign', 'c030')
def test_limit_units_negative_c030():
    result = invoke(['--limit', '-5u'])
    expect_error(result, "Error: Invalid value for '--limit': '-5u' is not a valid amount.")


@rule('limit_units', 'invalid-sign', 'c031')
def test_limit_units_plus_sign_c031():
    result = invoke(['--limit', '+5u'])
    expect_error(result, "Error: Invalid value for '--limit': '+5u' is not a valid amount.")


@rule('limit_units', 'invalid-decimal', 'c032')
def test_limit_units_decimal_c032():
    result = invoke(['--limit', '1.5u'])
    expect_error(result, "Error: Invalid value for '--limit': '1.5u' is not a valid amount.")


@rule('limit_units', 'invalid-unit', 'c033')
def test_limit_units_unknown_unit_c033():
    result = invoke(['--limit', '1w'])
    expect_error(result, "Error: Invalid value for '--limit': '1w' is not a valid amount.")


@rule('limit_units', 'invalid-tail', 'c034')
def test_limit_units_unit_less_tail_c034():
    result = invoke(['--limit', '1u30'])
    expect_error(result, "Error: Invalid value for '--limit': '1u30' is not a valid amount.")


@rule('limit_units', 'invalid-tail', 'c035')
def test_limit_units_unit_without_number_c035():
    result = invoke(['--limit', 'u'])
    expect_error(result, "Error: Invalid value for '--limit': 'u' is not a valid amount.")


@rule('limit_units', 'invalid-empty', 'c036')
def test_limit_units_empty_c036():
    result = invoke(['--limit', ''])
    expect_error(result, "Error: Invalid value for '--limit': '' is not a valid amount.")


@rule('limit_units', 'invalid-empty', 'c037')
def test_limit_units_blank_c037():
    result = invoke(['--limit', '   '])
    expect_error(result, "Error: Invalid value for '--limit': '   ' is not a valid amount.")


@rule('limit_units', 'invalid-digits', 'c038')
def test_limit_units_non_ascii_digits_c038():
    result = invoke(['--limit', '١٢u'])
    expect_error(result, "Error: Invalid value for '--limit': '١٢u' is not a valid amount.")


@rule('limit_range_min', 'min-n+1', 'c039')
def test_limit_range_min_min_2_c039():
    result = invoke(['--limit', '2u'])
    expect_ok(result, ['limit=2', 'name=None'])


@rule('limit_range_max', 'max-n-1', 'c040')
def test_limit_range_max_max_9_c040():
    result = invoke(['--limit', '9u'])
    expect_ok(result, ['limit=9', 'name=None'])


@rule('limit_range_max', 'max-n', 'c041')
def test_limit_range_max_max_10_c041():
    result = invoke(['--limit', '10u'])
    expect_ok(result, ['limit=10', 'name=None'])


@rule('limit_range_max', 'max-n+1', 'c042')
def test_limit_range_max_max_11_c042():
    result = invoke(['--limit', '11u'])
    expect_error(result, "Error: Invalid value for '--limit': must be at most 10, got '11u'.")


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {'APP_LIMIT': '1u'}, {}, {'limit': '59s'}, ['limit=1', 'name=None']),
    ([], {}, {'limit': '1K'}, {'name': 'delta'}, "Error: Invalid value for '--limit': '1K' is not a valid amount."),
    (['--name', 'gamma'], {}, {}, {'name': 'gamma', 'limit': '59s'}, "Error: Invalid value for '--limit': '59s' is not a valid amount."),
    (['--limit', '5u', '--name', 'alpha'], {}, {'limit': '5u'}, {}, ['limit=5', "name='alpha'"]),
    ([], {}, {'name': 'alpha'}, {'limit': '1K'}, "Error: Invalid value for '--limit': '1K' is not a valid amount."),
    ([], {}, {'name': 'delta'}, {}, ['limit=None', "name='delta'"]),
    (['--name', 'gamma'], {}, {'limit': '2u', 'name': 'delta'}, {}, ['limit=2', "name='gamma'"]),
    (['--limit', ''], {}, {}, {'limit': '1K'}, "Error: Invalid value for '--limit': '' is not a valid amount."),
    (['--limit', '1K'], {}, {}, {}, "Error: Invalid value for '--limit': '1K' is not a valid amount."),
    ([], {}, {'name': 'gamma'}, {}, ['limit=None', "name='gamma'"]),
    (['--name', 'delta'], {}, {}, {}, ['limit=None', "name='delta'"]),
    ([], {}, {'limit': '1K', 'name': 'delta'}, {}, "Error: Invalid value for '--limit': '1K' is not a valid amount."),
    (['--limit', '0'], {}, {}, {'name': 'gamma'}, "Error: Invalid value for '--limit': must be at least 1, got '0'."),
    (['--name', 'beta'], {}, {}, {'name': 'beta'}, ['limit=None', "name='beta'"]),
    (['--name', 'gamma', '--limit', '1K'], {'APP_LIMIT': '1K'}, {}, {}, "Error: Invalid value for '--limit': '1K' is not a valid amount."),
    ([], {}, {'name': 'delta'}, {'limit': '0', 'name': 'alpha'}, "Error: Invalid value for '--limit': must be at least 1, got '0'."),
    (['--limit', '5u'], {}, {'limit': ''}, {}, ['limit=5', 'name=None']),
    ([], {}, {}, {}, ['limit=None', 'name=None']),
    (['--name', 'gamma'], {'APP_LIMIT': '1h1s'}, {}, {'limit': '5u'}, "Error: Invalid value for '--limit': '1h1s' is not a valid amount."),
    (['--name', 'beta', '--limit', '10u'], {}, {}, {}, ['limit=10', "name='beta'"]),
    (['--limit', ''], {}, {}, {}, "Error: Invalid value for '--limit': '' is not a valid amount."),
    ([], {}, {}, {'limit': '59s'}, "Error: Invalid value for '--limit': '59s' is not a valid amount."),
    (['--limit', '59s'], {}, {}, {'name': 'delta'}, "Error: Invalid value for '--limit': '59s' is not a valid amount."),
    (['--limit', '59s'], {}, {}, {}, "Error: Invalid value for '--limit': '59s' is not a valid amount."),
    (['--name', 'gamma'], {}, {}, {}, ['limit=None', "name='gamma'"]),
    (['--name', 'gamma'], {}, {'limit': '2u'}, {'limit': '1h1s'}, ['limit=2', "name='gamma'"]),
    ([], {'APP_LIMIT': '1u'}, {}, {}, ['limit=1', 'name=None']),
    (['--name', 'delta'], {'APP_LIMIT': '59s'}, {}, {}, "Error: Invalid value for '--limit': '59s' is not a valid amount."),
    (['--limit', '1K'], {'APP_LIMIT': ''}, {}, {}, "Error: Invalid value for '--limit': '1K' is not a valid amount."),
    (['--name', 'beta', '--limit', '0'], {}, {'name': 'alpha'}, {}, "Error: Invalid value for '--limit': must be at least 1, got '0'."),
    ([], {'APP_LIMIT': ''}, {}, {'limit': '10u'}, ['limit=10', 'name=None']),
    (['--limit', '1u'], {}, {}, {'name': 'alpha'}, ['limit=1', "name='alpha'"]),
    (['--limit', '5u'], {}, {}, {}, ['limit=5', 'name=None']),
    (['--name', 'alpha'], {}, {}, {}, ['limit=None', "name='alpha'"]),
    (['--name', 'beta'], {'APP_LIMIT': '5u'}, {'limit': '1u'}, {}, ['limit=5', "name='beta'"]),
    (['--name', 'alpha'], {}, {'name': 'gamma'}, {}, ['limit=None', "name='alpha'"]),
    (['--limit', '0', '--name', 'gamma'], {}, {}, {}, "Error: Invalid value for '--limit': must be at least 1, got '0'."),
    (['--name', 'gamma'], {'APP_LIMIT': '1x'}, {'name': 'gamma'}, {'limit': '59s'}, "Error: Invalid value for '--limit': '1x' is not a valid amount."),
    ([], {}, {'limit': ''}, {'limit': '5u'}, "Error: Invalid value for '--limit': '' is not a valid amount."),
    (['--limit', '59s'], {}, {'name': 'gamma'}, {'name': 'alpha'}, "Error: Invalid value for '--limit': '59s' is not a valid amount."),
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
