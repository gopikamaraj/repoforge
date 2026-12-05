"""Feature tests for ratio, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ('APP_SPEC',)


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.option('--spec', type=click.Ratio(), multiple=True, envvar='APP_SPEC', **_default(defaults, 'spec', None))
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
def test_spec_src_cli_only_c001():
    result = invoke(['--spec', 'alpha=1'])
    expect_ok(result, ["spec=(('alpha', '1'),)", 'name=None'])


@rule('spec_src', 'single-source', 'c002')
def test_spec_src_env_only_c002():
    result = invoke([], env={'APP_SPEC': 'beta=two'})
    expect_ok(result, ["spec=(('beta', 'two'),)", 'name=None'])


@rule('spec_src', 'single-source', 'c003')
def test_spec_src_config_only_c003():
    result = invoke([], default_map={'spec': ('gamma=3',)})
    expect_ok(result, ["spec=(('gamma', '3'),)", 'name=None'])


@rule('spec_src', 'source-pair', 'c004')
def test_spec_src_cli_and_env_c004():
    result = invoke(['--spec', 'alpha=1'], env={'APP_SPEC': 'beta=two'})
    expect_ok(result, ["spec=(('alpha', '1'),)", 'name=None'])


@rule('spec_src', 'source-pair', 'c005')
def test_spec_src_cli_and_config_c005():
    result = invoke(['--spec', 'alpha=1'], default_map={'spec': ('gamma=3',)})
    expect_ok(result, ["spec=(('alpha', '1'),)", 'name=None'])


@rule('spec_src', 'source-pair', 'c006')
def test_spec_src_cli_and_default_c006():
    result = invoke(['--spec', 'alpha=1'], defaults={'spec': ('alpha=1',)})
    expect_ok(result, ["spec=(('alpha', '1'),)", 'name=None'])


@rule('spec_src', 'source-pair', 'c007')
def test_spec_src_env_and_config_c007():
    result = invoke([], env={'APP_SPEC': 'beta=two'}, default_map={'spec': ('gamma=3',)})
    expect_ok(result, ["spec=(('beta', 'two'),)", 'name=None'])


@rule('spec_src', 'source-pair', 'c008')
def test_spec_src_env_and_default_c008():
    result = invoke([], env={'APP_SPEC': 'beta=two'}, defaults={'spec': ('alpha=1',)})
    expect_ok(result, ["spec=(('beta', 'two'),)", 'name=None'])


@rule('spec_src', 'source-pair', 'c009')
def test_spec_src_config_and_default_c009():
    result = invoke([], default_map={'spec': ('gamma=3',)}, defaults={'spec': ('alpha=1',)})
    expect_ok(result, ["spec=(('gamma', '3'),)", 'name=None'])


@rule('name_src', 'single-source', 'c010')
def test_name_src_cli_only_c010():
    result = invoke(['--name', 'alpha'])
    expect_ok(result, ['spec=()', "name='alpha'"])


@rule('name_src', 'single-source', 'c011')
def test_name_src_config_only_c011():
    result = invoke([], default_map={'name': 'beta'})
    expect_ok(result, ['spec=()', "name='beta'"])


@rule('name_src', 'single-source', 'c012')
def test_name_src_default_only_c012():
    result = invoke([], defaults={'name': 'gamma'})
    expect_ok(result, ['spec=()', "name='gamma'"])


@rule('name_src', 'source-pair', 'c013')
def test_name_src_cli_and_config_c013():
    result = invoke(['--name', 'alpha'], default_map={'name': 'beta'})
    expect_ok(result, ['spec=()', "name='alpha'"])


@rule('name_src', 'source-pair', 'c014')
def test_name_src_cli_and_default_c014():
    result = invoke(['--name', 'alpha'], defaults={'name': 'gamma'})
    expect_ok(result, ['spec=()', "name='alpha'"])


@rule('name_src', 'source-pair', 'c015')
def test_name_src_config_and_default_c015():
    result = invoke([], default_map={'name': 'beta'}, defaults={'name': 'gamma'})
    expect_ok(result, ['spec=()', "name='beta'"])


@rule('spec_key_value', 'valid', 'c016')
def test_spec_key_value_pair_c016():
    result = invoke(['--spec', 'name=value'])
    expect_ok(result, ["spec=(('name', 'value'),)", 'name=None'])


@rule('spec_key_value', 'valid', 'c017')
def test_spec_key_value_empty_value_c017():
    result = invoke(['--spec', 'name='])
    expect_ok(result, ["spec=(('name', ''),)", 'name=None'])


@rule('spec_key_value', 'valid', 'c018')
def test_spec_key_value_separator_in_value_c018():
    result = invoke(['--spec', 'name=a=b'])
    expect_ok(result, ["spec=(('name', 'a=b'),)", 'name=None'])


@rule('spec_key_value', 'valid', 'c019')
def test_spec_key_value_padded_c019():
    result = invoke(['--spec', '  name=value '])
    expect_ok(result, ["spec=(('name', 'value'),)", 'name=None'])


@rule('spec_key_value', 'invalid', 'c020')
def test_spec_key_value_no_separator_c020():
    result = invoke(['--spec', 'novalue'])
    expect_error(result, "Error: Invalid value for '--spec': 'novalue' is not a valid NAME=VALUE pair.")


@rule('spec_key_value', 'invalid', 'c021')
def test_spec_key_value_empty_key_c021():
    result = invoke(['--spec', '=value'])
    expect_error(result, "Error: Invalid value for '--spec': '=value' is not a valid NAME=VALUE pair.")


@rule('spec_key_value', 'invalid', 'c022')
def test_spec_key_value_bad_key_c022():
    result = invoke(['--spec', '1name=value'])
    expect_error(result, "Error: Invalid value for '--spec': '1name=value' is not a valid NAME=VALUE pair.")


@rule('spec_key_value', 'invalid', 'c023')
def test_spec_key_value_empty_c023():
    result = invoke(['--spec', ''])
    expect_error(result, "Error: Invalid value for '--spec': '' is not a valid NAME=VALUE pair.")


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {'APP_SPEC': 'gamma=3'}, {}, {}, ["spec=(('gamma', '3'),)", 'name=None']),
    ([], {}, {'spec': ('beta=two', 'gamma=3', 'gamma=3')}, {}, ["spec=(('beta', 'two'), ('gamma', '3'), ('gamma', '3'))", 'name=None']),
    (['--spec', 'gamma=3', '--spec', 'beta=two', '--name', 'delta'], {'APP_SPEC': 'gamma=3 gamma=3'}, {}, {'name': 'delta'}, ["spec=(('gamma', '3'), ('beta', 'two'))", "name='delta'"]),
    (['--spec', 'alpha=1', '--name', 'gamma'], {'APP_SPEC': 'beta=two gamma=3 gamma=3'}, {'spec': ('gamma=3', 'gamma=3'), 'name': 'alpha'}, {}, ["spec=(('alpha', '1'),)", "name='gamma'"]),
    ([], {}, {'name': 'delta'}, {}, ['spec=()', "name='delta'"]),
    ([], {}, {'spec': ('alpha=1', 'gamma=3', 'alpha=1')}, {}, ["spec=(('alpha', '1'), ('gamma', '3'), ('alpha', '1'))", 'name=None']),
    (['--spec', 'gamma=3', '--spec', 'alpha=1'], {}, {'spec': ('beta=two', 'beta=two', 'gamma=3')}, {'spec': ('gamma=3',)}, ["spec=(('gamma', '3'), ('alpha', '1'))", 'name=None']),
    ([], {}, {'name': 'alpha'}, {}, ['spec=()', "name='alpha'"]),
    (['--name', 'delta'], {}, {}, {}, ['spec=()', "name='delta'"]),
    (['--spec', 'gamma=3', '--spec', 'gamma=3'], {}, {'spec': ('gamma=3', 'alpha=1')}, {}, ["spec=(('gamma', '3'), ('gamma', '3'))", 'name=None']),
    (['--name', 'delta'], {'APP_SPEC': 'alpha=1 beta=two beta=two'}, {}, {}, ["spec=(('alpha', '1'), ('beta', 'two'), ('beta', 'two'))", "name='delta'"]),
    ([], {}, {}, {}, ['spec=()', 'name=None']),
    (['--spec', 'alpha=1', '--spec', 'alpha=1'], {}, {}, {}, ["spec=(('alpha', '1'), ('alpha', '1'))", 'name=None']),
    (['--spec', 'beta=two', '--spec', 'gamma=3'], {}, {}, {'spec': ('alpha=1', 'beta=two', 'gamma=3'), 'name': 'delta'}, ["spec=(('beta', 'two'), ('gamma', '3'))", "name='delta'"]),
    (['--spec', 'gamma=3'], {}, {}, {'spec': ('gamma=3', 'gamma=3')}, ["spec=(('gamma', '3'),)", 'name=None']),
    (['--spec', 'alpha=1'], {'APP_SPEC': 'beta=two beta=two'}, {}, {}, ["spec=(('alpha', '1'),)", 'name=None']),
    (['--spec', 'gamma=3', '--spec', 'beta=two'], {}, {}, {}, ["spec=(('gamma', '3'), ('beta', 'two'))", 'name=None']),
    (['--spec', 'alpha=1', '--spec', 'alpha=1', '--spec', 'alpha=1', '--name', 'gamma'], {}, {}, {}, ["spec=(('alpha', '1'), ('alpha', '1'), ('alpha', '1'))", "name='gamma'"]),
    (['--spec', 'beta=two', '--spec', 'alpha=1', '--name', 'delta'], {}, {}, {}, ["spec=(('beta', 'two'), ('alpha', '1'))", "name='delta'"]),
    (['--spec', 'alpha=1', '--spec', 'beta=two', '--spec', 'beta=two'], {}, {'name': 'beta'}, {'spec': ('beta=two', 'alpha=1', 'gamma=3'), 'name': 'delta'}, ["spec=(('alpha', '1'), ('beta', 'two'), ('beta', 'two'))", "name='beta'"]),
    (['--name', 'gamma', '--spec', 'beta=two', '--spec', 'gamma=3', '--spec', 'gamma=3'], {}, {}, {'name': 'gamma'}, ["spec=(('beta', 'two'), ('gamma', '3'), ('gamma', '3'))", "name='gamma'"]),
    ([], {'APP_SPEC': 'beta=two alpha=1 beta=two'}, {}, {}, ["spec=(('beta', 'two'), ('alpha', '1'), ('beta', 'two'))", 'name=None']),
    ([], {'APP_SPEC': 'beta=two alpha=1 alpha=1'}, {}, {'spec': ('beta=two', 'beta=two', 'beta=two')}, ["spec=(('beta', 'two'), ('alpha', '1'), ('alpha', '1'))", 'name=None']),
    ([], {'APP_SPEC': 'gamma=3 beta=two'}, {}, {'name': 'beta'}, ["spec=(('gamma', '3'), ('beta', 'two'))", "name='beta'"]),
    (['--spec', 'gamma=3', '--name', 'alpha'], {}, {}, {}, ["spec=(('gamma', '3'),)", "name='alpha'"]),
    (['--spec', 'alpha=1', '--spec', 'alpha=1', '--spec', 'beta=two'], {}, {}, {}, ["spec=(('alpha', '1'), ('alpha', '1'), ('beta', 'two'))", 'name=None']),
    (['--spec', 'alpha=1'], {'APP_SPEC': 'alpha=1'}, {}, {'name': 'beta'}, ["spec=(('alpha', '1'),)", "name='beta'"]),
    ([], {}, {'name': 'delta', 'spec': ('beta=two', 'beta=two', 'alpha=1')}, {}, ["spec=(('beta', 'two'), ('beta', 'two'), ('alpha', '1'))", "name='delta'"]),
    (['--spec', 'gamma=3'], {}, {}, {'name': 'alpha'}, ["spec=(('gamma', '3'),)", "name='alpha'"]),
    (['--spec', 'beta=two', '--name', 'gamma'], {}, {'name': 'gamma'}, {}, ["spec=(('beta', 'two'),)", "name='gamma'"]),
    (['--spec', 'gamma=3', '--spec', 'gamma=3', '--spec', 'alpha=1'], {}, {'name': 'beta'}, {}, ["spec=(('gamma', '3'), ('gamma', '3'), ('alpha', '1'))", "name='beta'"]),
    ([], {}, {'spec': ('alpha=1', 'alpha=1', 'alpha=1')}, {}, ["spec=(('alpha', '1'), ('alpha', '1'), ('alpha', '1'))", 'name=None']),
    (['--spec', 'beta=two', '--spec', 'gamma=3', '--spec', 'alpha=1'], {}, {'name': 'alpha'}, {'name': 'alpha', 'spec': ('beta=two', 'beta=two', 'gamma=3')}, ["spec=(('beta', 'two'), ('gamma', '3'), ('alpha', '1'))", "name='alpha'"]),
    (['--name', 'gamma', '--spec', 'alpha=1', '--spec', 'beta=two', '--spec', 'gamma=3'], {}, {}, {'spec': ('beta=two', 'gamma=3')}, ["spec=(('alpha', '1'), ('beta', 'two'), ('gamma', '3'))", "name='gamma'"]),
    (['--name', 'beta', '--spec', 'beta=two', '--spec', 'beta=two', '--spec', 'alpha=1'], {}, {'name': 'gamma'}, {'spec': ('gamma=3', 'gamma=3', 'beta=two')}, ["spec=(('beta', 'two'), ('beta', 'two'), ('alpha', '1'))", "name='beta'"]),
    (['--spec', 'gamma=3'], {}, {'name': 'delta'}, {'name': 'gamma'}, ["spec=(('gamma', '3'),)", "name='delta'"]),
    (['--spec', 'alpha=1', '--spec', 'beta=two'], {}, {}, {}, ["spec=(('alpha', '1'), ('beta', 'two'))", 'name=None']),
    (['--spec', 'alpha=1'], {}, {'spec': ('alpha=1', 'beta=two')}, {}, ["spec=(('alpha', '1'),)", 'name=None']),
    (['--name', 'alpha'], {'APP_SPEC': 'gamma=3 gamma=3 gamma=3'}, {}, {}, ["spec=(('gamma', '3'), ('gamma', '3'), ('gamma', '3'))", "name='alpha'"]),
    (['--name', 'alpha', '--spec', 'gamma=3', '--spec', 'alpha=1'], {}, {}, {}, ["spec=(('gamma', '3'), ('alpha', '1'))", "name='alpha'"]),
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
