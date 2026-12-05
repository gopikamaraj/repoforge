"""Feature tests for percentage, generated from its IR by RepoForge (Phase 0).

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
    @click.argument('spec', type=click.Percentage(), **_default(defaults, 'spec', None))
    @click.option('--name', **_default(defaults, 'name', None))
    def cli(spec, name):
        click.echo(f"spec={spec!r}")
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
    assert not any(out.startswith(('spec=', 'name=')) for out in result.output.splitlines())


@rule('spec_src', 'single-source', 'c001')
@rule('spec_units', 'valid-unit', 'c001')
def test_spec_src_cli_only_c001():
    result = invoke(['1u'])
    expect_ok(result, ['spec=1', 'name=None'])


@rule('spec_src', 'source-pair', 'c002')
def test_spec_src_cli_and_config_c002():
    result = invoke(['1u'], default_map={'spec': '2u'})
    expect_ok(result, ['spec=1', 'name=None'])


@rule('spec_src', 'source-pair', 'c003')
def test_spec_src_cli_and_default_c003():
    result = invoke(['1u'], defaults={'spec': '5u'})
    expect_ok(result, ['spec=1', 'name=None'])


@rule('spec_units', 'valid-unit', 'c004')
def test_spec_units_unit_k_c004():
    result = invoke(['1k'])
    expect_ok(result, ['spec=1000', 'name=None'])


@rule('spec_units', 'valid-all-units', 'c005')
def test_spec_units_all_units_c005():
    result = invoke(['1k2u'])
    expect_ok(result, ['spec=1002', 'name=None'])


@rule('spec_units', 'valid-bare', 'c006')
def test_spec_units_bare_number_c006():
    result = invoke(['90'])
    expect_ok(result, ['spec=90', 'name=None'])


@rule('spec_units', 'valid-bare', 'c007')
def test_spec_units_bare_zero_c007():
    result = invoke(['0'])
    expect_ok(result, ['spec=0', 'name=None'])


@rule('spec_units', 'valid-leading-zero', 'c008')
def test_spec_units_leading_zero_c008():
    result = invoke(['007k'])
    expect_ok(result, ['spec=7000', 'name=None'])


@rule('spec_units', 'valid-zero', 'c009')
def test_spec_units_zero_c009():
    result = invoke(['0u'])
    expect_ok(result, ['spec=0', 'name=None'])


@rule('spec_units', 'valid-overfull', 'c010')
def test_spec_units_count_exceeds_next_unit_c010():
    result = invoke(['90k'])
    expect_ok(result, ['spec=90000', 'name=None'])


@rule('spec_units', 'valid-whitespace', 'c011')
def test_spec_units_surrounding_whitespace_c011():
    result = invoke(['  1u \t'])
    expect_ok(result, ['spec=1', 'name=None'])


@rule('spec_units', 'invalid-order', 'c012')
def test_spec_units_units_out_of_order_c012():
    result = invoke(['30k1k'])
    expect_error(result, "Error: Invalid value for 'SPEC': '30k1k' is not a valid amount.")


@rule('spec_units', 'invalid-order', 'c013')
def test_spec_units_smallest_first_c013():
    result = invoke(['5u1k'])
    expect_error(result, "Error: Invalid value for 'SPEC': '5u1k' is not a valid amount.")


@rule('spec_units', 'invalid-repeat', 'c014')
def test_spec_units_repeated_unit_c014():
    result = invoke(['1u1u'])
    expect_error(result, "Error: Invalid value for 'SPEC': '1u1u' is not a valid amount.")


@rule('spec_units', 'invalid-case', 'c015')
def test_spec_units_uppercase_unit_c015():
    result = invoke(['1U'])
    expect_error(result, "Error: Invalid value for 'SPEC': '1U' is not a valid amount.")


@rule('spec_units', 'invalid-space', 'c016')
def test_spec_units_internal_whitespace_c016():
    result = invoke(['1k 30k'])
    expect_error(result, "Error: Invalid value for 'SPEC': '1k 30k' is not a valid amount.")


@rule('spec_units', 'invalid-sign', 'c017')
def test_spec_units_plus_sign_c017():
    result = invoke(['+5u'])
    expect_error(result, "Error: Invalid value for 'SPEC': '+5u' is not a valid amount.")


@rule('spec_units', 'invalid-decimal', 'c018')
def test_spec_units_decimal_c018():
    result = invoke(['1.5u'])
    expect_error(result, "Error: Invalid value for 'SPEC': '1.5u' is not a valid amount.")


@rule('spec_units', 'invalid-unit', 'c019')
def test_spec_units_unknown_unit_c019():
    result = invoke(['1w'])
    expect_error(result, "Error: Invalid value for 'SPEC': '1w' is not a valid amount.")


@rule('spec_units', 'invalid-tail', 'c020')
def test_spec_units_unit_less_tail_c020():
    result = invoke(['1u30'])
    expect_error(result, "Error: Invalid value for 'SPEC': '1u30' is not a valid amount.")


@rule('spec_units', 'invalid-tail', 'c021')
def test_spec_units_unit_without_number_c021():
    result = invoke(['u'])
    expect_error(result, "Error: Invalid value for 'SPEC': 'u' is not a valid amount.")


@rule('spec_units', 'invalid-empty', 'c022')
def test_spec_units_empty_c022():
    result = invoke([''])
    expect_error(result, "Error: Invalid value for 'SPEC': '' is not a valid amount.")


@rule('spec_units', 'invalid-empty', 'c023')
def test_spec_units_blank_c023():
    result = invoke(['   '])
    expect_error(result, "Error: Invalid value for 'SPEC': '   ' is not a valid amount.")


@rule('spec_units', 'invalid-digits', 'c024')
def test_spec_units_non_ascii_digits_c024():
    result = invoke(['١٢u'])
    expect_error(result, "Error: Invalid value for 'SPEC': '١٢u' is not a valid amount.")


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    (['2k', '--name', 'alpha'], {}, {'spec': '2k'}, {}, ['spec=2000', "name='alpha'"]),
    (['1K'], {}, {'name': 'alpha'}, {'spec': '10u'}, "Error: Invalid value for 'SPEC': '1K' is not a valid amount."),
    (['--name', 'alpha', '5u'], {}, {}, {}, ['spec=5', "name='alpha'"]),
    (['2k'], {}, {'spec': '1x'}, {}, ['spec=2000', 'name=None']),
    (['1x'], {}, {}, {}, "Error: Invalid value for 'SPEC': '1x' is not a valid amount."),
    (['1h1s'], {}, {}, {'name': 'alpha'}, "Error: Invalid value for 'SPEC': '1h1s' is not a valid amount."),
    (['1K'], {}, {}, {}, "Error: Invalid value for 'SPEC': '1K' is not a valid amount."),
    (['2k'], {}, {'name': 'alpha'}, {}, ['spec=2000', "name='alpha'"]),
    (['5u'], {}, {'name': 'alpha'}, {}, ['spec=5', "name='alpha'"]),
    (['2k'], {}, {}, {'name': 'alpha'}, ['spec=2000', "name='alpha'"]),
    (['10k'], {}, {'spec': '2u'}, {'spec': '0'}, ['spec=10000', 'name=None']),
    (['--name', 'alpha', '1x'], {}, {'name': 'alpha'}, {'name': 'alpha'}, "Error: Invalid value for 'SPEC': '1x' is not a valid amount."),
    (['5u', '--name', 'alpha'], {}, {}, {}, ['spec=5', "name='alpha'"]),
    (['2k'], {}, {'name': 'alpha'}, {'name': 'alpha'}, ['spec=2000', "name='alpha'"]),
    (['0'], {}, {'name': 'alpha', 'spec': ''}, {'spec': '2u'}, ['spec=0', "name='alpha'"]),
    (['0'], {}, {}, {'name': 'alpha'}, ['spec=0', "name='alpha'"]),
    (['1k', '--name', 'alpha'], {}, {'name': 'alpha'}, {'name': 'alpha'}, ['spec=1000', "name='alpha'"]),
    (['5u'], {}, {'name': 'alpha'}, {'name': 'alpha'}, ['spec=5', "name='alpha'"]),
    (['1u'], {}, {'spec': '10u'}, {}, ['spec=1', 'name=None']),
    (['--name', 'alpha', ''], {}, {'spec': '2u'}, {}, "Error: Invalid value for 'SPEC': '' is not a valid amount."),
    (['2k'], {}, {'spec': '10u'}, {}, ['spec=2000', 'name=None']),
    (['2k'], {}, {}, {}, ['spec=2000', 'name=None']),
    (['0', '--name', 'alpha'], {}, {}, {'spec': '5u', 'name': 'alpha'}, ['spec=0', "name='alpha'"]),
    (['1K', '--name', 'alpha'], {}, {}, {'spec': '5k'}, "Error: Invalid value for 'SPEC': '1K' is not a valid amount."),
    (['10u'], {}, {}, {'name': 'alpha'}, ['spec=10', "name='alpha'"]),
    (['10u', '--name', 'alpha'], {}, {'name': 'alpha'}, {'spec': '10u'}, ['spec=10', "name='alpha'"]),
    (['5k'], {}, {'name': 'alpha'}, {}, ['spec=5000', "name='alpha'"]),
    (['45u'], {}, {'name': 'alpha'}, {'spec': '1x', 'name': 'alpha'}, ['spec=45', "name='alpha'"]),
    (['0', '--name', 'alpha'], {}, {}, {}, ['spec=0', "name='alpha'"]),
    (['1k'], {}, {}, {'name': 'alpha'}, ['spec=1000', "name='alpha'"]),
    (['45k'], {}, {'spec': ''}, {'name': 'alpha'}, ['spec=45000', "name='alpha'"]),
    (['1x'], {}, {'name': 'alpha'}, {}, "Error: Invalid value for 'SPEC': '1x' is not a valid amount."),
    (['--name', 'alpha', '2u'], {}, {'name': 'alpha'}, {'spec': '1u'}, ['spec=2', "name='alpha'"]),
    (['5k'], {}, {}, {}, ['spec=5000', 'name=None']),
    (['1u'], {}, {}, {}, ['spec=1', 'name=None']),
    (['1x'], {}, {}, {'name': 'alpha'}, "Error: Invalid value for 'SPEC': '1x' is not a valid amount."),
    (['59s', '--name', 'alpha'], {}, {}, {}, "Error: Invalid value for 'SPEC': '59s' is not a valid amount."),
    (['--name', 'alpha', '5u'], {}, {'name': 'alpha'}, {'spec': '1x'}, ['spec=5', "name='alpha'"]),
    (['5u'], {}, {}, {}, ['spec=5', 'name=None']),
    (['--name', 'alpha', '59s'], {}, {}, {'name': 'alpha'}, "Error: Invalid value for 'SPEC': '59s' is not a valid amount."),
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
