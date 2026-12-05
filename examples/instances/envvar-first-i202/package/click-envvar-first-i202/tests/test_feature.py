"""Feature tests for envvar-first-i202, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ('APP_CODE_REGION', 'APP_LABEL_REGION')


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.option('--code-region', envvar='APP_CODE_REGION', **_default(defaults, 'code_region', None), **({} if plain else {'envvar_first': True}))
    @click.option('--label-region', envvar='APP_LABEL_REGION', **_default(defaults, 'label_region', None))
    def cli(code_region, label_region):
        click.echo(f"code_region={code_region!r}")
        click.echo(f"label_region={label_region!r}")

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
    assert not any(out.startswith(('code_region=', 'label_region=')) for out in result.output.splitlines())


@rule('code_region_src', 'single-source', 'c001')
def test_code_region_src_env_only_c001():
    result = invoke([], env={'APP_CODE_REGION': 'alpha'})
    expect_ok(result, ["code_region='alpha'", 'label_region=None'])


@rule('code_region_src', 'single-source', 'c002')
def test_code_region_src_cli_only_c002():
    result = invoke(['--code-region', 'beta'])
    expect_ok(result, ["code_region='beta'", 'label_region=None'])


@rule('code_region_src', 'single-source', 'c003')
def test_code_region_src_config_only_c003():
    result = invoke([], default_map={'code_region': 'gamma'})
    expect_ok(result, ["code_region='gamma'", 'label_region=None'])


@rule('code_region_src', 'single-source', 'c004')
def test_code_region_src_default_only_c004():
    result = invoke([], defaults={'code_region': 'delta'})
    expect_ok(result, ["code_region='delta'", 'label_region=None'])


@rule('code_region_src', 'source-pair', 'c005')
def test_code_region_src_env_and_cli_c005():
    result = invoke(['--code-region', 'beta'], env={'APP_CODE_REGION': 'alpha'})
    expect_ok(result, ["code_region='alpha'", 'label_region=None'])


@rule('code_region_src', 'source-pair', 'c006')
def test_code_region_src_env_and_config_c006():
    result = invoke([], env={'APP_CODE_REGION': 'alpha'}, default_map={'code_region': 'gamma'})
    expect_ok(result, ["code_region='alpha'", 'label_region=None'])


@rule('code_region_src', 'source-pair', 'c007')
def test_code_region_src_env_and_default_c007():
    result = invoke([], env={'APP_CODE_REGION': 'alpha'}, defaults={'code_region': 'delta'})
    expect_ok(result, ["code_region='alpha'", 'label_region=None'])


@rule('code_region_src', 'source-pair', 'c008')
def test_code_region_src_cli_and_config_c008():
    result = invoke(['--code-region', 'beta'], default_map={'code_region': 'gamma'})
    expect_ok(result, ["code_region='beta'", 'label_region=None'])


@rule('code_region_src', 'source-pair', 'c009')
def test_code_region_src_cli_and_default_c009():
    result = invoke(['--code-region', 'beta'], defaults={'code_region': 'delta'})
    expect_ok(result, ["code_region='beta'", 'label_region=None'])


@rule('code_region_src', 'source-pair', 'c010')
def test_code_region_src_config_and_default_c010():
    result = invoke([], default_map={'code_region': 'gamma'}, defaults={'code_region': 'delta'})
    expect_ok(result, ["code_region='gamma'", 'label_region=None'])


@rule('label_region_src', 'single-source', 'c011')
def test_label_region_src_cli_only_c011():
    result = invoke(['--label-region', 'alpha'])
    expect_ok(result, ['code_region=None', "label_region='alpha'"])


@rule('label_region_src', 'single-source', 'c012')
def test_label_region_src_env_only_c012():
    result = invoke([], env={'APP_LABEL_REGION': 'beta'})
    expect_ok(result, ['code_region=None', "label_region='beta'"])


@rule('label_region_src', 'single-source', 'c013')
def test_label_region_src_config_only_c013():
    result = invoke([], default_map={'label_region': 'gamma'})
    expect_ok(result, ['code_region=None', "label_region='gamma'"])


@rule('label_region_src', 'single-source', 'c014')
def test_label_region_src_default_only_c014():
    result = invoke([], defaults={'label_region': 'delta'})
    expect_ok(result, ['code_region=None', "label_region='delta'"])


@rule('label_region_src', 'source-pair', 'c015')
def test_label_region_src_cli_and_env_c015():
    result = invoke(['--label-region', 'alpha'], env={'APP_LABEL_REGION': 'beta'})
    expect_ok(result, ['code_region=None', "label_region='alpha'"])


@rule('label_region_src', 'source-pair', 'c016')
def test_label_region_src_cli_and_config_c016():
    result = invoke(['--label-region', 'alpha'], default_map={'label_region': 'gamma'})
    expect_ok(result, ['code_region=None', "label_region='alpha'"])


@rule('label_region_src', 'source-pair', 'c017')
def test_label_region_src_cli_and_default_c017():
    result = invoke(['--label-region', 'alpha'], defaults={'label_region': 'delta'})
    expect_ok(result, ['code_region=None', "label_region='alpha'"])


@rule('label_region_src', 'source-pair', 'c018')
def test_label_region_src_env_and_config_c018():
    result = invoke([], env={'APP_LABEL_REGION': 'beta'}, default_map={'label_region': 'gamma'})
    expect_ok(result, ['code_region=None', "label_region='beta'"])


@rule('label_region_src', 'source-pair', 'c019')
def test_label_region_src_env_and_default_c019():
    result = invoke([], env={'APP_LABEL_REGION': 'beta'}, defaults={'label_region': 'delta'})
    expect_ok(result, ['code_region=None', "label_region='beta'"])


@rule('label_region_src', 'source-pair', 'c020')
def test_label_region_src_config_and_default_c020():
    result = invoke([], default_map={'label_region': 'gamma'}, defaults={'label_region': 'delta'})
    expect_ok(result, ['code_region=None', "label_region='gamma'"])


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
    ([], {'APP_CODE_REGION': 'alpha', 'APP_LABEL_REGION': 'delta'}, {}, {'code_region': 'delta', 'label_region': 'gamma'}, ["code_region='alpha'", "label_region='delta'"]),
    (['--label-region', 'delta'], {}, {}, {'code_region': 'alpha', 'label_region': 'gamma'}, ["code_region='alpha'", "label_region='delta'"]),
    (['--label-region', 'gamma', '--code-region', 'delta'], {'APP_CODE_REGION': 'delta'}, {}, {}, ["code_region='delta'", "label_region='gamma'"]),
    (['--code-region', 'alpha'], {'APP_CODE_REGION': 'delta'}, {}, {}, ["code_region='delta'", 'label_region=None']),
    (['--code-region', 'gamma'], {}, {'label_region': 'alpha'}, {'label_region': 'gamma'}, ["code_region='gamma'", "label_region='alpha'"]),
    ([], {'APP_LABEL_REGION': 'beta'}, {'code_region': 'alpha'}, {}, ["code_region='alpha'", "label_region='beta'"]),
    ([], {'APP_LABEL_REGION': 'alpha'}, {'code_region': 'delta'}, {'label_region': 'alpha'}, ["code_region='delta'", "label_region='alpha'"]),
    ([], {}, {'code_region': 'alpha', 'label_region': 'gamma'}, {'label_region': 'gamma'}, ["code_region='alpha'", "label_region='gamma'"]),
    ([], {'APP_LABEL_REGION': 'alpha'}, {}, {'code_region': 'gamma'}, ["code_region='gamma'", "label_region='alpha'"]),
    ([], {}, {}, {'code_region': 'alpha'}, ["code_region='alpha'", 'label_region=None']),
    (['--label-region', 'gamma', '--code-region', 'beta'], {}, {'label_region': 'delta'}, {}, ["code_region='beta'", "label_region='gamma'"]),
    (['--label-region', 'beta'], {}, {}, {}, ['code_region=None', "label_region='beta'"]),
    (['--label-region', 'beta'], {}, {}, {'label_region': 'beta'}, ['code_region=None', "label_region='beta'"]),
    (['--label-region', 'gamma', '--code-region', 'alpha'], {}, {}, {}, ["code_region='alpha'", "label_region='gamma'"]),
    ([], {}, {'label_region': 'delta'}, {'code_region': 'delta', 'label_region': 'alpha'}, ["code_region='delta'", "label_region='delta'"]),
    (['--code-region', 'beta'], {}, {'code_region': 'gamma'}, {}, ["code_region='beta'", 'label_region=None']),
    ([], {}, {}, {}, ['code_region=None', 'label_region=None']),
    ([], {'APP_CODE_REGION': 'beta'}, {'code_region': 'beta', 'label_region': 'gamma'}, {'label_region': 'delta'}, ["code_region='beta'", "label_region='gamma'"]),
    (['--label-region', 'beta', '--code-region', 'alpha'], {}, {}, {}, ["code_region='alpha'", "label_region='beta'"]),
    (['--code-region', 'gamma'], {'APP_LABEL_REGION': 'delta'}, {}, {}, ["code_region='gamma'", "label_region='delta'"]),
    (['--code-region', 'gamma'], {'APP_LABEL_REGION': 'delta'}, {}, {'code_region': 'gamma'}, ["code_region='gamma'", "label_region='delta'"]),
    (['--label-region', 'delta'], {}, {}, {}, ['code_region=None', "label_region='delta'"]),
    (['--code-region', 'delta'], {'APP_CODE_REGION': 'gamma'}, {}, {}, ["code_region='gamma'", 'label_region=None']),
    (['--code-region', 'delta'], {}, {}, {}, ["code_region='delta'", 'label_region=None']),
    (['--label-region', 'gamma'], {}, {}, {}, ['code_region=None', "label_region='gamma'"]),
    (['--label-region', 'gamma'], {}, {'code_region': 'beta'}, {'code_region': 'gamma'}, ["code_region='beta'", "label_region='gamma'"]),
    ([], {}, {}, {'code_region': 'alpha', 'label_region': 'delta'}, ["code_region='alpha'", "label_region='delta'"]),
    (['--code-region', 'beta'], {}, {'label_region': 'delta'}, {}, ["code_region='beta'", "label_region='delta'"]),
    (['--code-region', 'alpha'], {}, {'label_region': 'beta'}, {}, ["code_region='alpha'", "label_region='beta'"]),
    (['--code-region', 'beta'], {'APP_CODE_REGION': 'delta'}, {'label_region': 'beta'}, {}, ["code_region='delta'", "label_region='beta'"]),
    (['--label-region', 'alpha'], {'APP_CODE_REGION': 'gamma'}, {}, {'code_region': 'gamma'}, ["code_region='gamma'", "label_region='alpha'"]),
    (['--label-region', 'beta'], {'APP_LABEL_REGION': 'gamma'}, {'label_region': 'alpha'}, {}, ['code_region=None', "label_region='beta'"]),
    (['--code-region', 'beta'], {'APP_LABEL_REGION': 'gamma'}, {}, {'label_region': 'gamma'}, ["code_region='beta'", "label_region='gamma'"]),
    (['--label-region', 'alpha'], {}, {'code_region': 'beta'}, {'code_region': 'delta'}, ["code_region='beta'", "label_region='alpha'"]),
    (['--code-region', 'alpha'], {}, {}, {'label_region': 'delta'}, ["code_region='alpha'", "label_region='delta'"]),
    (['--label-region', 'beta'], {'APP_CODE_REGION': 'alpha'}, {}, {'label_region': 'alpha'}, ["code_region='alpha'", "label_region='beta'"]),
    (['--label-region', 'gamma'], {'APP_CODE_REGION': 'beta'}, {}, {}, ["code_region='beta'", "label_region='gamma'"]),
    (['--code-region', 'gamma'], {'APP_LABEL_REGION': 'beta'}, {'code_region': 'gamma'}, {'label_region': 'gamma'}, ["code_region='gamma'", "label_region='beta'"]),
    ([], {}, {}, {'label_region': 'delta'}, ['code_region=None', "label_region='delta'"]),
    (['--code-region', 'delta'], {}, {'code_region': 'gamma', 'label_region': 'beta'}, {'code_region': 'alpha', 'label_region': 'beta'}, ["code_region='delta'", "label_region='beta'"]),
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
