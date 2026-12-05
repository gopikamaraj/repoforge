"""Feature tests for interval, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ()


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.argument('limit', type=click.Interval(), **_default(defaults, 'limit', None))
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
@rule('limit_range_max', 'max-n', 'c001')
def test_limit_src_cli_only_c001():
    result = invoke(['10s'])
    expect_ok(result, ['limit=10', 'name=None'])


@rule('limit_src', 'source-pair', 'c002')
def test_limit_src_cli_and_config_c002():
    result = invoke(['10s'], default_map={'limit': '1s'})
    expect_ok(result, ['limit=10', 'name=None'])


@rule('limit_src', 'source-pair', 'c003')
def test_limit_src_cli_and_default_c003():
    result = invoke(['10s'], defaults={'limit': '2s'})
    expect_ok(result, ['limit=10', 'name=None'])


@rule('limit_units', 'valid-unit', 'c004')
def test_limit_units_unit_h_c004():
    result = invoke(['1h'])
    expect_error(result, "Error: Invalid value for 'LIMIT': must be at most 10, got '1h'.")


@rule('limit_units', 'valid-unit', 'c005')
def test_limit_units_unit_m_c005():
    result = invoke(['1m'])
    expect_error(result, "Error: Invalid value for 'LIMIT': must be at most 10, got '1m'.")


@rule('limit_units', 'valid-unit', 'c006')
@rule('limit_range_min', 'min-n', 'c006')
def test_limit_units_unit_s_c006():
    result = invoke(['1s'])
    expect_ok(result, ['limit=1', 'name=None'])


@rule('limit_units', 'valid-all-units', 'c007')
def test_limit_units_all_units_c007():
    result = invoke(['1h2m3s'])
    expect_error(result, "Error: Invalid value for 'LIMIT': must be at most 10, got '1h2m3s'.")


@rule('limit_units', 'valid-skip-unit', 'c008')
def test_limit_units_skip_middle_units_c008():
    result = invoke(['1h5s'])
    expect_error(result, "Error: Invalid value for 'LIMIT': must be at most 10, got '1h5s'.")


@rule('limit_units', 'valid-bare', 'c009')
def test_limit_units_bare_number_c009():
    result = invoke(['90'])
    expect_error(result, "Error: Invalid value for 'LIMIT': must be at most 10, got '90'.")


@rule('limit_units', 'valid-bare', 'c010')
def test_limit_units_bare_zero_c010():
    result = invoke(['0'])
    expect_error(result, "Error: Invalid value for 'LIMIT': must be at least 1, got '0'.")


@rule('limit_units', 'valid-leading-zero', 'c011')
def test_limit_units_leading_zero_c011():
    result = invoke(['007m'])
    expect_error(result, "Error: Invalid value for 'LIMIT': must be at most 10, got '007m'.")


@rule('limit_units', 'valid-zero', 'c012')
@rule('limit_range_min', 'min-n-1', 'c012')
def test_limit_units_zero_c012():
    result = invoke(['0s'])
    expect_error(result, "Error: Invalid value for 'LIMIT': must be at least 1, got '0s'.")


@rule('limit_units', 'valid-overfull', 'c013')
def test_limit_units_count_exceeds_next_unit_c013():
    result = invoke(['90m'])
    expect_error(result, "Error: Invalid value for 'LIMIT': must be at most 10, got '90m'.")


@rule('limit_units', 'valid-whitespace', 'c014')
def test_limit_units_surrounding_whitespace_c014():
    result = invoke(['  1m \t'])
    expect_error(result, "Error: Invalid value for 'LIMIT': must be at most 10, got '  1m \\t'.")


@rule('limit_units', 'invalid-order', 'c015')
def test_limit_units_units_out_of_order_c015():
    result = invoke(['30m1h'])
    expect_error(result, "Error: Invalid value for 'LIMIT': '30m1h' is not a valid amount.")


@rule('limit_units', 'invalid-order', 'c016')
def test_limit_units_smallest_first_c016():
    result = invoke(['5s1h'])
    expect_error(result, "Error: Invalid value for 'LIMIT': '5s1h' is not a valid amount.")


@rule('limit_units', 'invalid-repeat', 'c017')
def test_limit_units_repeated_unit_c017():
    result = invoke(['1m1m'])
    expect_error(result, "Error: Invalid value for 'LIMIT': '1m1m' is not a valid amount.")


@rule('limit_units', 'invalid-case', 'c018')
def test_limit_units_uppercase_unit_c018():
    result = invoke(['1M'])
    expect_error(result, "Error: Invalid value for 'LIMIT': '1M' is not a valid amount.")


@rule('limit_units', 'invalid-space', 'c019')
def test_limit_units_internal_whitespace_c019():
    result = invoke(['1h 30m'])
    expect_error(result, "Error: Invalid value for 'LIMIT': '1h 30m' is not a valid amount.")


@rule('limit_units', 'invalid-sign', 'c020')
def test_limit_units_plus_sign_c020():
    result = invoke(['+5s'])
    expect_error(result, "Error: Invalid value for 'LIMIT': '+5s' is not a valid amount.")


@rule('limit_units', 'invalid-decimal', 'c021')
def test_limit_units_decimal_c021():
    result = invoke(['1.5m'])
    expect_error(result, "Error: Invalid value for 'LIMIT': '1.5m' is not a valid amount.")


@rule('limit_units', 'invalid-unit', 'c022')
def test_limit_units_unknown_unit_c022():
    result = invoke(['1w'])
    expect_error(result, "Error: Invalid value for 'LIMIT': '1w' is not a valid amount.")


@rule('limit_units', 'invalid-tail', 'c023')
def test_limit_units_unit_less_tail_c023():
    result = invoke(['1m30'])
    expect_error(result, "Error: Invalid value for 'LIMIT': '1m30' is not a valid amount.")


@rule('limit_units', 'invalid-tail', 'c024')
def test_limit_units_unit_without_number_c024():
    result = invoke(['m'])
    expect_error(result, "Error: Invalid value for 'LIMIT': 'm' is not a valid amount.")


@rule('limit_units', 'invalid-empty', 'c025')
def test_limit_units_empty_c025():
    result = invoke([''])
    expect_error(result, "Error: Invalid value for 'LIMIT': '' is not a valid amount.")


@rule('limit_units', 'invalid-empty', 'c026')
def test_limit_units_blank_c026():
    result = invoke(['   '])
    expect_error(result, "Error: Invalid value for 'LIMIT': '   ' is not a valid amount.")


@rule('limit_units', 'invalid-digits', 'c027')
def test_limit_units_non_ascii_digits_c027():
    result = invoke(['١٢s'])
    expect_error(result, "Error: Invalid value for 'LIMIT': '١٢s' is not a valid amount.")


@rule('limit_range_max', 'max-n-1', 'c028')
def test_limit_range_max_max_9_c028():
    result = invoke(['9s'])
    expect_ok(result, ['limit=9', 'name=None'])


@rule('limit_range_max', 'max-n+1', 'c029')
def test_limit_range_max_max_11_c029():
    result = invoke(['11s'])
    expect_error(result, "Error: Invalid value for 'LIMIT': must be at most 10, got '11s'.")


@rule('limit_range_min', 'min-n+1', 'c030')
def test_limit_range_min_min_2_c030():
    result = invoke(['2s'])
    expect_ok(result, ['limit=2', 'name=None'])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    (['5s', '--name', 'alpha'], {}, {'limit': '5s'}, {}, ['limit=5', "name='alpha'"]),
    ([''], {}, {}, {'limit': '1H'}, "Error: Invalid value for 'LIMIT': '' is not a valid amount."),
    (['1H'], {}, {}, {}, "Error: Invalid value for 'LIMIT': '1H' is not a valid amount."),
    (['0'], {}, {}, {'name': 'alpha'}, "Error: Invalid value for 'LIMIT': must be at least 1, got '0'."),
    (['--name', 'alpha', '1H'], {}, {}, {}, "Error: Invalid value for 'LIMIT': '1H' is not a valid amount."),
    (['5s'], {}, {'limit': ''}, {}, ['limit=5', 'name=None']),
    (['--name', 'alpha', '1s'], {}, {}, {}, ['limit=1', "name='alpha'"]),
    ([''], {}, {}, {}, "Error: Invalid value for 'LIMIT': '' is not a valid amount."),
    (['59s'], {}, {}, {'name': 'alpha'}, "Error: Invalid value for 'LIMIT': must be at most 10, got '59s'."),
    (['59s'], {}, {}, {}, "Error: Invalid value for 'LIMIT': must be at most 10, got '59s'."),
    (['1h1s'], {}, {'limit': '2s'}, {}, "Error: Invalid value for 'LIMIT': must be at most 10, got '1h1s'."),
    (['2s', '--name', 'alpha'], {}, {}, {'limit': '5s'}, ['limit=2', "name='alpha'"]),
    (['10s'], {}, {}, {'name': 'alpha'}, ['limit=10', "name='alpha'"]),
    (['5s'], {}, {}, {}, ['limit=5', 'name=None']),
    (['1h1s'], {}, {}, {'limit': '1H'}, "Error: Invalid value for 'LIMIT': must be at most 10, got '1h1s'."),
    (['1h1s'], {}, {}, {'limit': '5s', 'name': 'alpha'}, "Error: Invalid value for 'LIMIT': must be at most 10, got '1h1s'."),
    (['--name', 'alpha', '2s'], {}, {'limit': '0'}, {'limit': ''}, ['limit=2', "name='alpha'"]),
    (['1h1s', '--name', 'alpha'], {}, {}, {'limit': '', 'name': 'alpha'}, "Error: Invalid value for 'LIMIT': must be at most 10, got '1h1s'."),
    (['1H'], {}, {}, {'limit': ''}, "Error: Invalid value for 'LIMIT': '1H' is not a valid amount."),
    (['59s', '--name', 'alpha'], {}, {}, {}, "Error: Invalid value for 'LIMIT': must be at most 10, got '59s'."),
    (['1s'], {}, {'name': 'alpha'}, {'name': 'alpha'}, ['limit=1', "name='alpha'"]),
    (['1h1s'], {}, {}, {}, "Error: Invalid value for 'LIMIT': must be at most 10, got '1h1s'."),
    (['--name', 'alpha', ''], {}, {'name': 'alpha'}, {'limit': ''}, "Error: Invalid value for 'LIMIT': '' is not a valid amount."),
    (['1h1s'], {}, {'limit': '59s'}, {}, "Error: Invalid value for 'LIMIT': must be at most 10, got '1h1s'."),
    (['', '--name', 'alpha'], {}, {'limit': '10s'}, {'name': 'alpha'}, "Error: Invalid value for 'LIMIT': '' is not a valid amount."),
    (['2s'], {}, {'name': 'alpha'}, {'limit': '', 'name': 'alpha'}, ['limit=2', "name='alpha'"]),
    (['0', '--name', 'alpha'], {}, {}, {}, "Error: Invalid value for 'LIMIT': must be at least 1, got '0'."),
    (['1h1s'], {}, {'limit': '10s'}, {'limit': '5s'}, "Error: Invalid value for 'LIMIT': must be at most 10, got '1h1s'."),
    ([''], {}, {'name': 'alpha'}, {}, "Error: Invalid value for 'LIMIT': '' is not a valid amount."),
    (['--name', 'alpha', '1h1s'], {}, {'limit': ''}, {'name': 'alpha', 'limit': '10s'}, "Error: Invalid value for 'LIMIT': must be at most 10, got '1h1s'."),
    (['2s'], {}, {'name': 'alpha'}, {}, ['limit=2', "name='alpha'"]),
    (['0'], {}, {}, {'limit': '1H'}, "Error: Invalid value for 'LIMIT': must be at least 1, got '0'."),
    (['--name', 'alpha', ''], {}, {}, {}, "Error: Invalid value for 'LIMIT': '' is not a valid amount."),
    (['--name', 'alpha', '1H'], {}, {}, {'name': 'alpha', 'limit': '1H'}, "Error: Invalid value for 'LIMIT': '1H' is not a valid amount."),
    (['--name', 'alpha', '0'], {}, {}, {}, "Error: Invalid value for 'LIMIT': must be at least 1, got '0'."),
    (['--name', 'alpha', '1h1s'], {}, {}, {'name': 'alpha'}, "Error: Invalid value for 'LIMIT': must be at most 10, got '1h1s'."),
    (['59s'], {}, {'limit': '2s'}, {'limit': '1H'}, "Error: Invalid value for 'LIMIT': must be at most 10, got '59s'."),
    (['0'], {}, {'name': 'alpha'}, {'name': 'alpha'}, "Error: Invalid value for 'LIMIT': must be at least 1, got '0'."),
    (['0'], {}, {}, {'limit': '1s'}, "Error: Invalid value for 'LIMIT': must be at least 1, got '0'."),
    (['59s', '--name', 'alpha'], {}, {'limit': '1s'}, {}, "Error: Invalid value for 'LIMIT': must be at most 10, got '59s'."),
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
