"""Feature tests for envvar-first, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ('APP_REGION', 'APP_ZONE')


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.option('--region', envvar='APP_REGION', **_default(defaults, 'region', None), **({} if plain else {'envvar_first': True}))
    @click.option('--zone', envvar='APP_ZONE', **_default(defaults, 'zone', None))
    def cli(region, zone):
        click.echo(f"region={region!r}")
        click.echo(f"zone={zone!r}")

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
    assert not any(out.startswith(('region=', 'zone=')) for out in result.output.splitlines())


@rule('region_src', 'single-source', 'c001')
def test_region_src_env_only_c001():
    result = invoke([], env={'APP_REGION': 'alpha'})
    expect_ok(result, ["region='alpha'", 'zone=None'])


@rule('region_src', 'single-source', 'c002')
def test_region_src_cli_only_c002():
    result = invoke(['--region', 'beta'])
    expect_ok(result, ["region='beta'", 'zone=None'])


@rule('region_src', 'single-source', 'c003')
def test_region_src_config_only_c003():
    result = invoke([], default_map={'region': 'gamma'})
    expect_ok(result, ["region='gamma'", 'zone=None'])


@rule('region_src', 'single-source', 'c004')
def test_region_src_default_only_c004():
    result = invoke([], defaults={'region': 'delta'})
    expect_ok(result, ["region='delta'", 'zone=None'])


@rule('region_src', 'source-pair', 'c005')
def test_region_src_env_and_cli_c005():
    result = invoke(['--region', 'beta'], env={'APP_REGION': 'alpha'})
    expect_ok(result, ["region='alpha'", 'zone=None'])


@rule('region_src', 'source-pair', 'c006')
def test_region_src_env_and_config_c006():
    result = invoke([], env={'APP_REGION': 'alpha'}, default_map={'region': 'gamma'})
    expect_ok(result, ["region='alpha'", 'zone=None'])


@rule('region_src', 'source-pair', 'c007')
def test_region_src_env_and_default_c007():
    result = invoke([], env={'APP_REGION': 'alpha'}, defaults={'region': 'delta'})
    expect_ok(result, ["region='alpha'", 'zone=None'])


@rule('region_src', 'source-pair', 'c008')
def test_region_src_cli_and_config_c008():
    result = invoke(['--region', 'beta'], default_map={'region': 'gamma'})
    expect_ok(result, ["region='beta'", 'zone=None'])


@rule('region_src', 'source-pair', 'c009')
def test_region_src_cli_and_default_c009():
    result = invoke(['--region', 'beta'], defaults={'region': 'delta'})
    expect_ok(result, ["region='beta'", 'zone=None'])


@rule('region_src', 'source-pair', 'c010')
def test_region_src_config_and_default_c010():
    result = invoke([], default_map={'region': 'gamma'}, defaults={'region': 'delta'})
    expect_ok(result, ["region='gamma'", 'zone=None'])


@rule('zone_src', 'single-source', 'c011')
def test_zone_src_cli_only_c011():
    result = invoke(['--zone', 'alpha'])
    expect_ok(result, ['region=None', "zone='alpha'"])


@rule('zone_src', 'single-source', 'c012')
def test_zone_src_env_only_c012():
    result = invoke([], env={'APP_ZONE': 'beta'})
    expect_ok(result, ['region=None', "zone='beta'"])


@rule('zone_src', 'single-source', 'c013')
def test_zone_src_config_only_c013():
    result = invoke([], default_map={'zone': 'gamma'})
    expect_ok(result, ['region=None', "zone='gamma'"])


@rule('zone_src', 'single-source', 'c014')
def test_zone_src_default_only_c014():
    result = invoke([], defaults={'zone': 'delta'})
    expect_ok(result, ['region=None', "zone='delta'"])


@rule('zone_src', 'source-pair', 'c015')
def test_zone_src_cli_and_env_c015():
    result = invoke(['--zone', 'alpha'], env={'APP_ZONE': 'beta'})
    expect_ok(result, ['region=None', "zone='alpha'"])


@rule('zone_src', 'source-pair', 'c016')
def test_zone_src_cli_and_config_c016():
    result = invoke(['--zone', 'alpha'], default_map={'zone': 'gamma'})
    expect_ok(result, ['region=None', "zone='alpha'"])


@rule('zone_src', 'source-pair', 'c017')
def test_zone_src_cli_and_default_c017():
    result = invoke(['--zone', 'alpha'], defaults={'zone': 'delta'})
    expect_ok(result, ['region=None', "zone='alpha'"])


@rule('zone_src', 'source-pair', 'c018')
def test_zone_src_env_and_config_c018():
    result = invoke([], env={'APP_ZONE': 'beta'}, default_map={'zone': 'gamma'})
    expect_ok(result, ['region=None', "zone='beta'"])


@rule('zone_src', 'source-pair', 'c019')
def test_zone_src_env_and_default_c019():
    result = invoke([], env={'APP_ZONE': 'beta'}, defaults={'zone': 'delta'})
    expect_ok(result, ['region=None', "zone='beta'"])


@rule('zone_src', 'source-pair', 'c020')
def test_zone_src_config_and_default_c020():
    result = invoke([], default_map={'zone': 'gamma'}, defaults={'zone': 'delta'})
    expect_ok(result, ['region=None', "zone='gamma'"])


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
    ([], {'APP_REGION': 'alpha', 'APP_ZONE': 'delta'}, {}, {'region': 'delta', 'zone': 'gamma'}, ["region='alpha'", "zone='delta'"]),
    (['--zone', 'delta'], {}, {}, {'region': 'alpha', 'zone': 'gamma'}, ["region='alpha'", "zone='delta'"]),
    (['--zone', 'gamma', '--region', 'delta'], {'APP_REGION': 'delta'}, {}, {}, ["region='delta'", "zone='gamma'"]),
    (['--region', 'alpha'], {'APP_REGION': 'delta'}, {}, {}, ["region='delta'", 'zone=None']),
    (['--region', 'gamma'], {}, {'zone': 'alpha'}, {'zone': 'gamma'}, ["region='gamma'", "zone='alpha'"]),
    ([], {'APP_ZONE': 'beta'}, {'region': 'alpha'}, {}, ["region='alpha'", "zone='beta'"]),
    ([], {'APP_ZONE': 'alpha'}, {'region': 'delta'}, {'zone': 'alpha'}, ["region='delta'", "zone='alpha'"]),
    ([], {}, {'region': 'alpha', 'zone': 'gamma'}, {'zone': 'gamma'}, ["region='alpha'", "zone='gamma'"]),
    ([], {'APP_ZONE': 'alpha'}, {}, {'region': 'gamma'}, ["region='gamma'", "zone='alpha'"]),
    ([], {}, {}, {'region': 'alpha'}, ["region='alpha'", 'zone=None']),
    (['--zone', 'gamma', '--region', 'beta'], {}, {'zone': 'delta'}, {}, ["region='beta'", "zone='gamma'"]),
    (['--zone', 'beta'], {}, {}, {}, ['region=None', "zone='beta'"]),
    (['--zone', 'beta'], {}, {}, {'zone': 'beta'}, ['region=None', "zone='beta'"]),
    (['--zone', 'gamma', '--region', 'alpha'], {}, {}, {}, ["region='alpha'", "zone='gamma'"]),
    ([], {}, {'zone': 'delta'}, {'region': 'delta', 'zone': 'alpha'}, ["region='delta'", "zone='delta'"]),
    (['--region', 'beta'], {}, {'region': 'gamma'}, {}, ["region='beta'", 'zone=None']),
    ([], {}, {}, {}, ['region=None', 'zone=None']),
    ([], {'APP_REGION': 'beta'}, {'region': 'beta', 'zone': 'gamma'}, {'zone': 'delta'}, ["region='beta'", "zone='gamma'"]),
    (['--zone', 'beta', '--region', 'alpha'], {}, {}, {}, ["region='alpha'", "zone='beta'"]),
    (['--region', 'gamma'], {'APP_ZONE': 'delta'}, {}, {}, ["region='gamma'", "zone='delta'"]),
    (['--region', 'gamma'], {'APP_ZONE': 'delta'}, {}, {'region': 'gamma'}, ["region='gamma'", "zone='delta'"]),
    (['--zone', 'delta'], {}, {}, {}, ['region=None', "zone='delta'"]),
    (['--region', 'delta'], {'APP_REGION': 'gamma'}, {}, {}, ["region='gamma'", 'zone=None']),
    (['--region', 'delta'], {}, {}, {}, ["region='delta'", 'zone=None']),
    (['--zone', 'gamma'], {}, {}, {}, ['region=None', "zone='gamma'"]),
    (['--zone', 'gamma'], {}, {'region': 'beta'}, {'region': 'gamma'}, ["region='beta'", "zone='gamma'"]),
    ([], {}, {}, {'region': 'alpha', 'zone': 'delta'}, ["region='alpha'", "zone='delta'"]),
    (['--region', 'beta'], {}, {'zone': 'delta'}, {}, ["region='beta'", "zone='delta'"]),
    (['--region', 'alpha'], {}, {'zone': 'beta'}, {}, ["region='alpha'", "zone='beta'"]),
    (['--region', 'beta'], {'APP_REGION': 'delta'}, {'zone': 'beta'}, {}, ["region='delta'", "zone='beta'"]),
    (['--zone', 'alpha'], {'APP_REGION': 'gamma'}, {}, {'region': 'gamma'}, ["region='gamma'", "zone='alpha'"]),
    (['--zone', 'beta'], {'APP_ZONE': 'gamma'}, {'zone': 'alpha'}, {}, ['region=None', "zone='beta'"]),
    (['--region', 'beta'], {'APP_ZONE': 'gamma'}, {}, {'zone': 'gamma'}, ["region='beta'", "zone='gamma'"]),
    (['--zone', 'alpha'], {}, {'region': 'beta'}, {'region': 'delta'}, ["region='beta'", "zone='alpha'"]),
    (['--region', 'alpha'], {}, {}, {'zone': 'delta'}, ["region='alpha'", "zone='delta'"]),
    (['--zone', 'beta'], {'APP_REGION': 'alpha'}, {}, {'zone': 'alpha'}, ["region='alpha'", "zone='beta'"]),
    (['--zone', 'gamma'], {'APP_REGION': 'beta'}, {}, {}, ["region='beta'", "zone='gamma'"]),
    (['--region', 'gamma'], {'APP_ZONE': 'beta'}, {'region': 'gamma'}, {'zone': 'gamma'}, ["region='gamma'", "zone='beta'"]),
    ([], {}, {}, {'zone': 'delta'}, ['region=None', "zone='delta'"]),
    (['--region', 'delta'], {}, {'region': 'gamma', 'zone': 'beta'}, {'region': 'alpha', 'zone': 'beta'}, ["region='delta'", "zone='beta'"]),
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
