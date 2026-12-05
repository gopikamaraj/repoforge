"""Feature tests for envvar-first-i101, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ('APP_REGION_LABEL', 'APP_REGION_CODE')


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.option('--region-label', envvar='APP_REGION_LABEL', **_default(defaults, 'region_label', None), **({} if plain else {'envvar_first': True}))
    @click.option('--region-code', envvar='APP_REGION_CODE', **_default(defaults, 'region_code', None))
    def cli(region_label, region_code):
        click.echo(f"region_label={region_label!r}")
        click.echo(f"region_code={region_code!r}")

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
    assert not any(out.startswith(('region_label=', 'region_code=')) for out in result.output.splitlines())


@rule('region_label_src', 'single-source', 'c001')
def test_region_label_src_env_only_c001():
    result = invoke([], env={'APP_REGION_LABEL': 'alpha'})
    expect_ok(result, ["region_label='alpha'", 'region_code=None'])


@rule('region_label_src', 'single-source', 'c002')
def test_region_label_src_cli_only_c002():
    result = invoke(['--region-label', 'beta'])
    expect_ok(result, ["region_label='beta'", 'region_code=None'])


@rule('region_label_src', 'single-source', 'c003')
def test_region_label_src_config_only_c003():
    result = invoke([], default_map={'region_label': 'gamma'})
    expect_ok(result, ["region_label='gamma'", 'region_code=None'])


@rule('region_label_src', 'single-source', 'c004')
def test_region_label_src_default_only_c004():
    result = invoke([], defaults={'region_label': 'delta'})
    expect_ok(result, ["region_label='delta'", 'region_code=None'])


@rule('region_label_src', 'source-pair', 'c005')
def test_region_label_src_env_and_cli_c005():
    result = invoke(['--region-label', 'beta'], env={'APP_REGION_LABEL': 'alpha'})
    expect_ok(result, ["region_label='alpha'", 'region_code=None'])


@rule('region_label_src', 'source-pair', 'c006')
def test_region_label_src_env_and_config_c006():
    result = invoke([], env={'APP_REGION_LABEL': 'alpha'}, default_map={'region_label': 'gamma'})
    expect_ok(result, ["region_label='alpha'", 'region_code=None'])


@rule('region_label_src', 'source-pair', 'c007')
def test_region_label_src_env_and_default_c007():
    result = invoke([], env={'APP_REGION_LABEL': 'alpha'}, defaults={'region_label': 'delta'})
    expect_ok(result, ["region_label='alpha'", 'region_code=None'])


@rule('region_label_src', 'source-pair', 'c008')
def test_region_label_src_cli_and_config_c008():
    result = invoke(['--region-label', 'beta'], default_map={'region_label': 'gamma'})
    expect_ok(result, ["region_label='beta'", 'region_code=None'])


@rule('region_label_src', 'source-pair', 'c009')
def test_region_label_src_cli_and_default_c009():
    result = invoke(['--region-label', 'beta'], defaults={'region_label': 'delta'})
    expect_ok(result, ["region_label='beta'", 'region_code=None'])


@rule('region_label_src', 'source-pair', 'c010')
def test_region_label_src_config_and_default_c010():
    result = invoke([], default_map={'region_label': 'gamma'}, defaults={'region_label': 'delta'})
    expect_ok(result, ["region_label='gamma'", 'region_code=None'])


@rule('region_code_src', 'single-source', 'c011')
def test_region_code_src_cli_only_c011():
    result = invoke(['--region-code', 'alpha'])
    expect_ok(result, ['region_label=None', "region_code='alpha'"])


@rule('region_code_src', 'single-source', 'c012')
def test_region_code_src_env_only_c012():
    result = invoke([], env={'APP_REGION_CODE': 'beta'})
    expect_ok(result, ['region_label=None', "region_code='beta'"])


@rule('region_code_src', 'single-source', 'c013')
def test_region_code_src_config_only_c013():
    result = invoke([], default_map={'region_code': 'gamma'})
    expect_ok(result, ['region_label=None', "region_code='gamma'"])


@rule('region_code_src', 'single-source', 'c014')
def test_region_code_src_default_only_c014():
    result = invoke([], defaults={'region_code': 'delta'})
    expect_ok(result, ['region_label=None', "region_code='delta'"])


@rule('region_code_src', 'source-pair', 'c015')
def test_region_code_src_cli_and_env_c015():
    result = invoke(['--region-code', 'alpha'], env={'APP_REGION_CODE': 'beta'})
    expect_ok(result, ['region_label=None', "region_code='alpha'"])


@rule('region_code_src', 'source-pair', 'c016')
def test_region_code_src_cli_and_config_c016():
    result = invoke(['--region-code', 'alpha'], default_map={'region_code': 'gamma'})
    expect_ok(result, ['region_label=None', "region_code='alpha'"])


@rule('region_code_src', 'source-pair', 'c017')
def test_region_code_src_cli_and_default_c017():
    result = invoke(['--region-code', 'alpha'], defaults={'region_code': 'delta'})
    expect_ok(result, ['region_label=None', "region_code='alpha'"])


@rule('region_code_src', 'source-pair', 'c018')
def test_region_code_src_env_and_config_c018():
    result = invoke([], env={'APP_REGION_CODE': 'beta'}, default_map={'region_code': 'gamma'})
    expect_ok(result, ['region_label=None', "region_code='beta'"])


@rule('region_code_src', 'source-pair', 'c019')
def test_region_code_src_env_and_default_c019():
    result = invoke([], env={'APP_REGION_CODE': 'beta'}, defaults={'region_code': 'delta'})
    expect_ok(result, ['region_label=None', "region_code='beta'"])


@rule('region_code_src', 'source-pair', 'c020')
def test_region_code_src_config_and_default_c020():
    result = invoke([], default_map={'region_code': 'gamma'}, defaults={'region_code': 'delta'})
    expect_ok(result, ['region_label=None', "region_code='gamma'"])


@rule('first_needs_envvar', 'declaration', 'd001')
def test_declaration_first_needs_envvar_violates_d001():
    with pytest.raises(TypeError) as exc:
        click.Option(['--opt'], envvar_first=True, envvar=None)
    assert str(exc.value) == "'envvar_first' requires 'envvar' to be set."


@rule('first_needs_envvar', 'declaration', 'd002')
def test_declaration_first_needs_envvar_without_envvar_first_d002():
    click.Option(['--opt'], envvar_first=False, envvar=None)


@rule('first_needs_envvar', 'declaration', 'd003')
def test_declaration_first_needs_envvar_without_envvar_d003():
    click.Option(['--opt'], envvar_first=True, envvar='APP_SET')


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {'APP_REGION_LABEL': 'alpha', 'APP_REGION_CODE': 'delta'}, {}, {'region_label': 'delta', 'region_code': 'gamma'}, ["region_label='alpha'", "region_code='delta'"]),
    (['--region-code', 'delta'], {}, {}, {'region_label': 'alpha', 'region_code': 'gamma'}, ["region_label='alpha'", "region_code='delta'"]),
    (['--region-code', 'gamma', '--region-label', 'delta'], {'APP_REGION_LABEL': 'delta'}, {}, {}, ["region_label='delta'", "region_code='gamma'"]),
    (['--region-label', 'alpha'], {'APP_REGION_LABEL': 'delta'}, {}, {}, ["region_label='delta'", 'region_code=None']),
    (['--region-label', 'gamma'], {}, {'region_code': 'alpha'}, {'region_code': 'gamma'}, ["region_label='gamma'", "region_code='alpha'"]),
    ([], {'APP_REGION_CODE': 'beta'}, {'region_label': 'alpha'}, {}, ["region_label='alpha'", "region_code='beta'"]),
    ([], {'APP_REGION_CODE': 'alpha'}, {'region_label': 'delta'}, {'region_code': 'alpha'}, ["region_label='delta'", "region_code='alpha'"]),
    ([], {}, {'region_label': 'alpha', 'region_code': 'gamma'}, {'region_code': 'gamma'}, ["region_label='alpha'", "region_code='gamma'"]),
    ([], {'APP_REGION_CODE': 'alpha'}, {}, {'region_label': 'gamma'}, ["region_label='gamma'", "region_code='alpha'"]),
    ([], {}, {}, {'region_label': 'alpha'}, ["region_label='alpha'", 'region_code=None']),
    (['--region-code', 'gamma', '--region-label', 'beta'], {}, {'region_code': 'delta'}, {}, ["region_label='beta'", "region_code='gamma'"]),
    (['--region-code', 'beta'], {}, {}, {}, ['region_label=None', "region_code='beta'"]),
    (['--region-code', 'beta'], {}, {}, {'region_code': 'beta'}, ['region_label=None', "region_code='beta'"]),
    (['--region-code', 'gamma', '--region-label', 'alpha'], {}, {}, {}, ["region_label='alpha'", "region_code='gamma'"]),
    ([], {}, {'region_code': 'delta'}, {'region_label': 'delta', 'region_code': 'alpha'}, ["region_label='delta'", "region_code='delta'"]),
    (['--region-label', 'beta'], {}, {'region_label': 'gamma'}, {}, ["region_label='beta'", 'region_code=None']),
    ([], {}, {}, {}, ['region_label=None', 'region_code=None']),
    ([], {'APP_REGION_LABEL': 'beta'}, {'region_label': 'beta', 'region_code': 'gamma'}, {'region_code': 'delta'}, ["region_label='beta'", "region_code='gamma'"]),
    (['--region-code', 'beta', '--region-label', 'alpha'], {}, {}, {}, ["region_label='alpha'", "region_code='beta'"]),
    (['--region-label', 'gamma'], {'APP_REGION_CODE': 'delta'}, {}, {}, ["region_label='gamma'", "region_code='delta'"]),
    (['--region-label', 'gamma'], {'APP_REGION_CODE': 'delta'}, {}, {'region_label': 'gamma'}, ["region_label='gamma'", "region_code='delta'"]),
    (['--region-code', 'delta'], {}, {}, {}, ['region_label=None', "region_code='delta'"]),
    (['--region-label', 'delta'], {'APP_REGION_LABEL': 'gamma'}, {}, {}, ["region_label='gamma'", 'region_code=None']),
    (['--region-label', 'delta'], {}, {}, {}, ["region_label='delta'", 'region_code=None']),
    (['--region-code', 'gamma'], {}, {}, {}, ['region_label=None', "region_code='gamma'"]),
    (['--region-code', 'gamma'], {}, {'region_label': 'beta'}, {'region_label': 'gamma'}, ["region_label='beta'", "region_code='gamma'"]),
    ([], {}, {}, {'region_label': 'alpha', 'region_code': 'delta'}, ["region_label='alpha'", "region_code='delta'"]),
    (['--region-label', 'beta'], {}, {'region_code': 'delta'}, {}, ["region_label='beta'", "region_code='delta'"]),
    (['--region-label', 'alpha'], {}, {'region_code': 'beta'}, {}, ["region_label='alpha'", "region_code='beta'"]),
    (['--region-label', 'beta'], {'APP_REGION_LABEL': 'delta'}, {'region_code': 'beta'}, {}, ["region_label='delta'", "region_code='beta'"]),
    (['--region-code', 'alpha'], {'APP_REGION_LABEL': 'gamma'}, {}, {'region_label': 'gamma'}, ["region_label='gamma'", "region_code='alpha'"]),
    (['--region-code', 'beta'], {'APP_REGION_CODE': 'gamma'}, {'region_code': 'alpha'}, {}, ['region_label=None', "region_code='beta'"]),
    (['--region-label', 'beta'], {'APP_REGION_CODE': 'gamma'}, {}, {'region_code': 'gamma'}, ["region_label='beta'", "region_code='gamma'"]),
    (['--region-code', 'alpha'], {}, {'region_label': 'beta'}, {'region_label': 'delta'}, ["region_label='beta'", "region_code='alpha'"]),
    (['--region-label', 'alpha'], {}, {}, {'region_code': 'delta'}, ["region_label='alpha'", "region_code='delta'"]),
    (['--region-code', 'beta'], {'APP_REGION_LABEL': 'alpha'}, {}, {'region_code': 'alpha'}, ["region_label='alpha'", "region_code='beta'"]),
    (['--region-code', 'gamma'], {'APP_REGION_LABEL': 'beta'}, {}, {}, ["region_label='beta'", "region_code='gamma'"]),
    (['--region-label', 'gamma'], {'APP_REGION_CODE': 'beta'}, {'region_label': 'gamma'}, {'region_code': 'gamma'}, ["region_label='gamma'", "region_code='beta'"]),
    ([], {}, {}, {'region_code': 'delta'}, ['region_label=None', "region_code='delta'"]),
    (['--region-label', 'delta'], {}, {'region_label': 'gamma', 'region_code': 'beta'}, {'region_label': 'alpha', 'region_code': 'beta'}, ["region_label='delta'", "region_code='beta'"]),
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
