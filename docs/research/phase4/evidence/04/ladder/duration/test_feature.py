"""Feature tests for duration, generated from its IR by RepoForge (Phase 0).

Only click's public API is used. Expected outcomes come from the IR interpreter.
"""

from datetime import timedelta

import pytest

import click
from click.testing import CliRunner


def rule(op_id, kind, case_id):
    """RepoForge tag: the IR operation, the boundary kind and the case this test pins."""

    def tag(fn):
        fn.repoforge_rules = getattr(fn, "repoforge_rules", ()) + ((op_id, kind, case_id),)
        return fn

    return tag


ENVVARS = ('APP_TIMEOUT',)


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.option('--timeout', type=click.Duration(min=timedelta(seconds=30), max=timedelta(seconds=3600)), envvar='APP_TIMEOUT', **_default(defaults, 'timeout', None))
    def cli(timeout):
        click.echo(f"timeout={timeout!r}")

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
    assert not any(out.startswith(('timeout=',)) for out in result.output.splitlines())


@rule('t_src', 'single-source', 'c001')
@rule('t_min', 'min-n', 'c001')
def test_t_src_cli_only_c001():
    result = invoke(['--timeout', '30s'])
    expect_ok(result, ['timeout=datetime.timedelta(seconds=30)'])


@rule('t_src', 'single-source', 'c002')
def test_t_src_env_only_c002():
    result = invoke([], env={'APP_TIMEOUT': '1h'})
    expect_ok(result, ['timeout=datetime.timedelta(seconds=3600)'])


@rule('t_src', 'single-source', 'c003')
def test_t_src_config_only_c003():
    result = invoke([], default_map={'timeout': '45s'})
    expect_ok(result, ['timeout=datetime.timedelta(seconds=45)'])


@rule('t_src', 'single-source', 'c004')
def test_t_src_default_only_c004():
    result = invoke([], defaults={'timeout': '1m'})
    expect_ok(result, ['timeout=datetime.timedelta(seconds=60)'])


@rule('t_src', 'source-pair', 'c005')
def test_t_src_cli_and_env_c005():
    result = invoke(['--timeout', '30s'], env={'APP_TIMEOUT': '1h'})
    expect_ok(result, ['timeout=datetime.timedelta(seconds=30)'])


@rule('t_src', 'source-pair', 'c006')
def test_t_src_cli_and_config_c006():
    result = invoke(['--timeout', '30s'], default_map={'timeout': '45s'})
    expect_ok(result, ['timeout=datetime.timedelta(seconds=30)'])


@rule('t_src', 'source-pair', 'c007')
def test_t_src_cli_and_default_c007():
    result = invoke(['--timeout', '30s'], defaults={'timeout': '1m'})
    expect_ok(result, ['timeout=datetime.timedelta(seconds=30)'])


@rule('t_src', 'source-pair', 'c008')
def test_t_src_env_and_config_c008():
    result = invoke([], env={'APP_TIMEOUT': '1h'}, default_map={'timeout': '45s'})
    expect_ok(result, ['timeout=datetime.timedelta(seconds=3600)'])


@rule('t_src', 'source-pair', 'c009')
def test_t_src_env_and_default_c009():
    result = invoke([], env={'APP_TIMEOUT': '1h'}, defaults={'timeout': '1m'})
    expect_ok(result, ['timeout=datetime.timedelta(seconds=3600)'])


@rule('t_src', 'source-pair', 'c010')
def test_t_src_config_and_default_c010():
    result = invoke([], default_map={'timeout': '45s'}, defaults={'timeout': '1m'})
    expect_ok(result, ['timeout=datetime.timedelta(seconds=45)'])


@rule('t_parse', 'valid-unit', 'c011')
def test_t_parse_unit_d_c011():
    result = invoke(['--timeout', '1d'])
    expect_error(result, "Error: Invalid value for '--timeout': 1d is longer than the maximum 1h.")


@rule('t_parse', 'valid-unit', 'c012')
@rule('t_max', 'max-n', 'c012')
def test_t_parse_unit_h_c012():
    result = invoke(['--timeout', '1h'])
    expect_ok(result, ['timeout=datetime.timedelta(seconds=3600)'])


@rule('t_parse', 'valid-unit', 'c013')
def test_t_parse_unit_m_c013():
    result = invoke(['--timeout', '1m'])
    expect_ok(result, ['timeout=datetime.timedelta(seconds=60)'])


@rule('t_parse', 'valid-unit', 'c014')
def test_t_parse_unit_s_c014():
    result = invoke(['--timeout', '1s'])
    expect_error(result, "Error: Invalid value for '--timeout': 1s is shorter than the minimum 30s.")


@rule('t_parse', 'valid-all-units', 'c015')
def test_t_parse_all_units_c015():
    result = invoke(['--timeout', '1d2h3m4s'])
    expect_error(result, "Error: Invalid value for '--timeout': 1d2h3m4s is longer than the maximum 1h.")


@rule('t_parse', 'valid-skip-unit', 'c016')
def test_t_parse_skip_middle_units_c016():
    result = invoke(['--timeout', '1d5s'])
    expect_error(result, "Error: Invalid value for '--timeout': 1d5s is longer than the maximum 1h.")


@rule('t_parse', 'valid-bare', 'c017')
def test_t_parse_bare_number_c017():
    result = invoke(['--timeout', '90'])
    expect_ok(result, ['timeout=datetime.timedelta(seconds=90)'])


@rule('t_parse', 'valid-bare', 'c018')
def test_t_parse_bare_zero_c018():
    result = invoke(['--timeout', '0'])
    expect_error(result, "Error: Invalid value for '--timeout': 0s is shorter than the minimum 30s.")


@rule('t_parse', 'valid-leading-zero', 'c019')
def test_t_parse_leading_zero_c019():
    result = invoke(['--timeout', '007m'])
    expect_ok(result, ['timeout=datetime.timedelta(seconds=420)'])


@rule('t_parse', 'valid-zero', 'c020')
def test_t_parse_zero_c020():
    result = invoke(['--timeout', '0s'])
    expect_error(result, "Error: Invalid value for '--timeout': 0s is shorter than the minimum 30s.")


@rule('t_parse', 'valid-overfull', 'c021')
def test_t_parse_count_exceeds_next_unit_c021():
    result = invoke(['--timeout', '90m'])
    expect_error(result, "Error: Invalid value for '--timeout': 1h30m is longer than the maximum 1h.")


@rule('t_parse', 'valid-whitespace', 'c022')
def test_t_parse_surrounding_whitespace_c022():
    result = invoke(['--timeout', '  1h \t'])
    expect_ok(result, ['timeout=datetime.timedelta(seconds=3600)'])


@rule('t_parse', 'invalid-order', 'c023')
def test_t_parse_units_out_of_order_c023():
    result = invoke(['--timeout', '30m1h'])
    expect_error(result, "Error: Invalid value for '--timeout': '30m1h' is not a valid duration.")


@rule('t_parse', 'invalid-order', 'c024')
def test_t_parse_smallest_first_c024():
    result = invoke(['--timeout', '5s1d'])
    expect_error(result, "Error: Invalid value for '--timeout': '5s1d' is not a valid duration.")


@rule('t_parse', 'invalid-repeat', 'c025')
def test_t_parse_repeated_unit_c025():
    result = invoke(['--timeout', '1h1h'])
    expect_error(result, "Error: Invalid value for '--timeout': '1h1h' is not a valid duration.")


@rule('t_parse', 'invalid-case', 'c026')
def test_t_parse_uppercase_unit_c026():
    result = invoke(['--timeout', '1H'])
    expect_error(result, "Error: Invalid value for '--timeout': '1H' is not a valid duration.")


@rule('t_parse', 'invalid-space', 'c027')
def test_t_parse_internal_whitespace_c027():
    result = invoke(['--timeout', '1d 30m'])
    expect_error(result, "Error: Invalid value for '--timeout': '1d 30m' is not a valid duration.")


@rule('t_parse', 'invalid-sign', 'c028')
def test_t_parse_negative_c028():
    result = invoke(['--timeout', '-5s'])
    expect_error(result, "Error: Invalid value for '--timeout': '-5s' is not a valid duration.")


@rule('t_parse', 'invalid-sign', 'c029')
def test_t_parse_plus_sign_c029():
    result = invoke(['--timeout', '+5s'])
    expect_error(result, "Error: Invalid value for '--timeout': '+5s' is not a valid duration.")


@rule('t_parse', 'invalid-decimal', 'c030')
def test_t_parse_decimal_c030():
    result = invoke(['--timeout', '1.5h'])
    expect_error(result, "Error: Invalid value for '--timeout': '1.5h' is not a valid duration.")


@rule('t_parse', 'invalid-unit', 'c031')
def test_t_parse_unknown_unit_c031():
    result = invoke(['--timeout', '1w'])
    expect_error(result, "Error: Invalid value for '--timeout': '1w' is not a valid duration.")


@rule('t_parse', 'invalid-tail', 'c032')
def test_t_parse_unit_less_tail_c032():
    result = invoke(['--timeout', '1h30'])
    expect_error(result, "Error: Invalid value for '--timeout': '1h30' is not a valid duration.")


@rule('t_parse', 'invalid-tail', 'c033')
def test_t_parse_unit_without_number_c033():
    result = invoke(['--timeout', 'h'])
    expect_error(result, "Error: Invalid value for '--timeout': 'h' is not a valid duration.")


@rule('t_parse', 'invalid-empty', 'c034')
def test_t_parse_empty_c034():
    result = invoke(['--timeout', ''])
    expect_error(result, "Error: Invalid value for '--timeout': '' is not a valid duration.")


@rule('t_parse', 'invalid-empty', 'c035')
def test_t_parse_blank_c035():
    result = invoke(['--timeout', '   '])
    expect_error(result, "Error: Invalid value for '--timeout': '   ' is not a valid duration.")


@rule('t_parse', 'invalid-digits', 'c036')
def test_t_parse_non_ascii_digits_c036():
    result = invoke(['--timeout', '١٢s'])
    expect_error(result, "Error: Invalid value for '--timeout': '١٢s' is not a valid duration.")


@rule('t_parse', 'invalid-overflow', 'c037')
def test_t_parse_too_large_c037():
    result = invoke(['--timeout', '86400000000000'])
    expect_error(result, "Error: Invalid value for '--timeout': '86400000000000' is not a valid duration.")


@rule('t_min', 'min-n-1', 'c038')
def test_t_min_min_29_c038():
    result = invoke(['--timeout', '29s'])
    expect_error(result, "Error: Invalid value for '--timeout': 29s is shorter than the minimum 30s.")


@rule('t_min', 'min-n+1', 'c039')
def test_t_min_min_31_c039():
    result = invoke(['--timeout', '31s'])
    expect_ok(result, ['timeout=datetime.timedelta(seconds=31)'])


@rule('t_max', 'max-n-1', 'c040')
def test_t_max_max_3599_c040():
    result = invoke(['--timeout', '59m59s'])
    expect_ok(result, ['timeout=datetime.timedelta(seconds=3599)'])


@rule('t_max', 'max-n+1', 'c041')
def test_t_max_max_3601_c041():
    result = invoke(['--timeout', '1h1s'])
    expect_error(result, "Error: Invalid value for '--timeout': 1h1s is longer than the maximum 1h.")


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    (['--timeout', '1x'], {'APP_TIMEOUT': '30s'}, {}, {'timeout': '45m'}, "Error: Invalid value for '--timeout': '1x' is not a valid duration."),
    (['--timeout', ''], {}, {}, {}, "Error: Invalid value for '--timeout': '' is not a valid duration."),
    ([], {}, {'timeout': ''}, {}, "Error: Invalid value for '--timeout': '' is not a valid duration."),
    ([], {'APP_TIMEOUT': '10m'}, {}, {}, ['timeout=datetime.timedelta(seconds=600)']),
    (['--timeout', '59s'], {}, {}, {}, ['timeout=datetime.timedelta(seconds=59)']),
    ([], {}, {}, {'timeout': '45m'}, ['timeout=datetime.timedelta(seconds=2700)']),
    (['--timeout', '45m'], {'APP_TIMEOUT': '45m'}, {'timeout': '59s'}, {}, ['timeout=datetime.timedelta(seconds=2700)']),
    (['--timeout', '1h'], {'APP_TIMEOUT': '1x'}, {}, {}, ['timeout=datetime.timedelta(seconds=3600)']),
    ([], {}, {}, {}, ['timeout=None']),
    (['--timeout', ''], {}, {'timeout': '30s'}, {'timeout': '5m'}, "Error: Invalid value for '--timeout': '' is not a valid duration."),
    (['--timeout', '1h'], {'APP_TIMEOUT': '1m'}, {}, {}, ['timeout=datetime.timedelta(seconds=3600)']),
    ([], {}, {'timeout': '1h1s'}, {}, "Error: Invalid value for '--timeout': 1h1s is longer than the maximum 1h."),
    ([], {'APP_TIMEOUT': '59s'}, {'timeout': '2m'}, {}, ['timeout=datetime.timedelta(seconds=59)']),
    (['--timeout', '0'], {}, {'timeout': '1m'}, {'timeout': ''}, "Error: Invalid value for '--timeout': 0s is shorter than the minimum 30s."),
    ([], {'APP_TIMEOUT': ''}, {}, {}, ['timeout=None']),
    ([], {}, {}, {'timeout': '2m'}, ['timeout=datetime.timedelta(seconds=120)']),
    (['--timeout', '5m'], {}, {}, {}, ['timeout=datetime.timedelta(seconds=300)']),
    ([], {'APP_TIMEOUT': '1D'}, {}, {}, "Error: Invalid value for '--timeout': '1D' is not a valid duration."),
    (['--timeout', '0'], {'APP_TIMEOUT': '1D'}, {}, {}, "Error: Invalid value for '--timeout': 0s is shorter than the minimum 30s."),
    ([], {}, {}, {'timeout': '0'}, "Error: Invalid value for '--timeout': 0s is shorter than the minimum 30s."),
    (['--timeout', '1x'], {}, {}, {}, "Error: Invalid value for '--timeout': '1x' is not a valid duration."),
    (['--timeout', '1x'], {'APP_TIMEOUT': '2m'}, {}, {}, "Error: Invalid value for '--timeout': '1x' is not a valid duration."),
    (['--timeout', '5m'], {}, {'timeout': '1x'}, {}, ['timeout=datetime.timedelta(seconds=300)']),
    (['--timeout', '45s'], {}, {}, {'timeout': '10m'}, ['timeout=datetime.timedelta(seconds=45)']),
    ([], {'APP_TIMEOUT': '1m'}, {}, {}, ['timeout=datetime.timedelta(seconds=60)']),
    (['--timeout', '45m'], {}, {}, {}, ['timeout=datetime.timedelta(seconds=2700)']),
    (['--timeout', '10m'], {}, {}, {}, ['timeout=datetime.timedelta(seconds=600)']),
    ([], {'APP_TIMEOUT': '1x'}, {}, {'timeout': '1m'}, "Error: Invalid value for '--timeout': '1x' is not a valid duration."),
    (['--timeout', '0'], {}, {}, {'timeout': '45m'}, "Error: Invalid value for '--timeout': 0s is shorter than the minimum 30s."),
    (['--timeout', ''], {}, {'timeout': '30s'}, {}, "Error: Invalid value for '--timeout': '' is not a valid duration."),
    ([], {'APP_TIMEOUT': '30s'}, {}, {}, ['timeout=datetime.timedelta(seconds=30)']),
    (['--timeout', '45m'], {'APP_TIMEOUT': ''}, {}, {}, ['timeout=datetime.timedelta(seconds=2700)']),
    (['--timeout', '45s'], {'APP_TIMEOUT': '1D'}, {}, {'timeout': '2m'}, ['timeout=datetime.timedelta(seconds=45)']),
    (['--timeout', '0'], {}, {}, {'timeout': '0'}, "Error: Invalid value for '--timeout': 0s is shorter than the minimum 30s."),
    (['--timeout', '1D'], {}, {}, {'timeout': '5m'}, "Error: Invalid value for '--timeout': '1D' is not a valid duration."),
    (['--timeout', '2m'], {}, {}, {}, ['timeout=datetime.timedelta(seconds=120)']),
    (['--timeout', '59s'], {}, {}, {'timeout': '10m'}, ['timeout=datetime.timedelta(seconds=59)']),
    (['--timeout', '1D'], {}, {}, {'timeout': '1h'}, "Error: Invalid value for '--timeout': '1D' is not a valid duration."),
    (['--timeout', '0'], {}, {}, {}, "Error: Invalid value for '--timeout': 0s is shorter than the minimum 30s."),
    ([], {'APP_TIMEOUT': '10m'}, {}, {'timeout': '5m'}, ['timeout=datetime.timedelta(seconds=600)']),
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
