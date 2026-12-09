"""Feature tests for pairtype-extend-default, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ('APP_SETTING',)


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.option('--setting', type=click.PairType(), multiple=True, envvar='APP_SETTING', **_default(defaults, 'setting', ('alpha=1', 'beta=two')), **({} if plain else {'extend_default': True}))
    @click.option('--name', **_default(defaults, 'name', None))
    def cli(setting, name):
        click.echo(f"setting={setting!r}")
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
    assert not any(out.startswith(('setting=', 'name=')) for out in result.output.splitlines())


@rule('setting_src', 'single-source', 'c001')
@rule('setting_default_extend', 'extend-one', 'c001')
@rule('setting_default_extend', 'extend-dup', 'c001')
def test_setting_src_cli_only_c001():
    result = invoke(['--setting', 'alpha=1'])
    expect_ok(result, ["setting=(('alpha', '1'), ('beta', 'two'), ('alpha', '1'))", 'name=None'])


@rule('setting_src', 'single-source', 'c002')
def test_setting_src_env_only_c002():
    result = invoke([], env={'APP_SETTING': 'beta=two'})
    expect_ok(result, ["setting=(('alpha', '1'), ('beta', 'two'), ('beta', 'two'))", 'name=None'])


@rule('setting_src', 'single-source', 'c003')
@rule('setting_default_extend', 'extend-config', 'c003')
def test_setting_src_config_only_c003():
    result = invoke([], default_map={'setting': ('gamma=3',)})
    expect_ok(result, ["setting=(('alpha', '1'), ('beta', 'two'), ('gamma', '3'))", 'name=None'])


@rule('setting_src', 'source-pair', 'c004')
def test_setting_src_cli_and_env_c004():
    result = invoke(['--setting', 'alpha=1'], env={'APP_SETTING': 'beta=two'})
    expect_ok(result, ["setting=(('alpha', '1'), ('beta', 'two'), ('alpha', '1'))", 'name=None'])


@rule('setting_src', 'source-pair', 'c005')
def test_setting_src_cli_and_config_c005():
    result = invoke(['--setting', 'alpha=1'], default_map={'setting': ('gamma=3',)})
    expect_ok(result, ["setting=(('alpha', '1'), ('beta', 'two'), ('alpha', '1'))", 'name=None'])


@rule('setting_src', 'source-pair', 'c006')
def test_setting_src_cli_and_default_c006():
    result = invoke(['--setting', 'alpha=1'], defaults={'setting': ('alpha=1',)})
    expect_ok(result, ["setting=(('alpha', '1'), ('alpha', '1'))", 'name=None'])


@rule('setting_src', 'source-pair', 'c007')
def test_setting_src_env_and_config_c007():
    result = invoke([], env={'APP_SETTING': 'beta=two'}, default_map={'setting': ('gamma=3',)})
    expect_ok(result, ["setting=(('alpha', '1'), ('beta', 'two'), ('beta', 'two'))", 'name=None'])


@rule('setting_src', 'source-pair', 'c008')
def test_setting_src_env_and_default_c008():
    result = invoke([], env={'APP_SETTING': 'beta=two'}, defaults={'setting': ('alpha=1',)})
    expect_ok(result, ["setting=(('alpha', '1'), ('beta', 'two'))", 'name=None'])


@rule('setting_src', 'source-pair', 'c009')
def test_setting_src_config_and_default_c009():
    result = invoke([], default_map={'setting': ('gamma=3',)}, defaults={'setting': ('alpha=1',)})
    expect_ok(result, ["setting=(('alpha', '1'), ('gamma', '3'))", 'name=None'])


@rule('name_src', 'single-source', 'c010')
def test_name_src_cli_only_c010():
    result = invoke(['--name', 'alpha'])
    expect_ok(result, ["setting=(('alpha', '1'), ('beta', 'two'))", "name='alpha'"])


@rule('name_src', 'single-source', 'c011')
def test_name_src_config_only_c011():
    result = invoke([], default_map={'name': 'beta'})
    expect_ok(result, ["setting=(('alpha', '1'), ('beta', 'two'))", "name='beta'"])


@rule('name_src', 'single-source', 'c012')
def test_name_src_default_only_c012():
    result = invoke([], defaults={'name': 'gamma'})
    expect_ok(result, ["setting=(('alpha', '1'), ('beta', 'two'))", "name='gamma'"])


@rule('name_src', 'source-pair', 'c013')
def test_name_src_cli_and_config_c013():
    result = invoke(['--name', 'alpha'], default_map={'name': 'beta'})
    expect_ok(result, ["setting=(('alpha', '1'), ('beta', 'two'))", "name='alpha'"])


@rule('name_src', 'source-pair', 'c014')
def test_name_src_cli_and_default_c014():
    result = invoke(['--name', 'alpha'], defaults={'name': 'gamma'})
    expect_ok(result, ["setting=(('alpha', '1'), ('beta', 'two'))", "name='alpha'"])


@rule('name_src', 'source-pair', 'c015')
def test_name_src_config_and_default_c015():
    result = invoke([], default_map={'name': 'beta'}, defaults={'name': 'gamma'})
    expect_ok(result, ["setting=(('alpha', '1'), ('beta', 'two'))", "name='beta'"])


@rule('setting_key_value', 'valid', 'c016')
def test_setting_key_value_pair_c016():
    result = invoke(['--setting', 'name=value'])
    expect_ok(result, ["setting=(('alpha', '1'), ('beta', 'two'), ('name', 'value'))", 'name=None'])


@rule('setting_key_value', 'valid', 'c017')
def test_setting_key_value_empty_value_c017():
    result = invoke(['--setting', 'name='])
    expect_ok(result, ["setting=(('alpha', '1'), ('beta', 'two'), ('name', ''))", 'name=None'])


@rule('setting_key_value', 'valid', 'c018')
def test_setting_key_value_separator_in_value_c018():
    result = invoke(['--setting', 'name=a=b'])
    expect_ok(result, ["setting=(('alpha', '1'), ('beta', 'two'), ('name', 'a=b'))", 'name=None'])


@rule('setting_key_value', 'valid', 'c019')
def test_setting_key_value_padded_c019():
    result = invoke(['--setting', '  name=value '])
    expect_ok(result, ["setting=(('alpha', '1'), ('beta', 'two'), ('name', 'value'))", 'name=None'])


@rule('setting_key_value', 'invalid', 'c020')
def test_setting_key_value_no_separator_c020():
    result = invoke(['--setting', 'novalue'])
    expect_error(result, "Error: Invalid value for '--setting': 'novalue' is not a valid NAME=VALUE pair.")


@rule('setting_key_value', 'invalid', 'c021')
def test_setting_key_value_empty_key_c021():
    result = invoke(['--setting', '=value'])
    expect_error(result, "Error: Invalid value for '--setting': '=value' is not a valid NAME=VALUE pair.")


@rule('setting_key_value', 'invalid', 'c022')
def test_setting_key_value_bad_key_c022():
    result = invoke(['--setting', '1name=value'])
    expect_error(result, "Error: Invalid value for '--setting': '1name=value' is not a valid NAME=VALUE pair.")


@rule('setting_key_value', 'invalid', 'c023')
def test_setting_key_value_empty_c023():
    result = invoke(['--setting', ''])
    expect_error(result, "Error: Invalid value for '--setting': '' is not a valid NAME=VALUE pair.")


@rule('setting_default_extend', 'extend-none', 'c024')
def test_setting_default_extend_nothing_given_c024():
    result = invoke([])
    expect_ok(result, ["setting=(('alpha', '1'), ('beta', 'two'))", 'name=None'])


@rule('setting_default_extend', 'extend-many', 'c025')
def test_setting_default_extend_three_given_c025():
    result = invoke(['--setting', 'alpha=1', '--setting', 'beta=two', '--setting', 'gamma=3'])
    expect_ok(result, ["setting=(('alpha', '1'), ('beta', 'two'), ('alpha', '1'), ('beta', 'two'), ('gamma', '3'))", 'name=None'])


@rule('setting_default_extend', 'extend-env', 'c026')
def test_setting_default_extend_given_from_env_c026():
    result = invoke([], env={'APP_SETTING': "['beta=two', 'alpha=1']"})
    expect_error(result, 'Error: Invalid value for \'--setting\': "[\'beta=two\'," is not a valid NAME=VALUE pair.')


@rule('setting_default_extend', 'extend-override', 'c027')
def test_setting_default_extend_default_override_and_given_c027():
    result = invoke(['--setting', 'alpha=1'], defaults={'setting': ('beta=two',)})
    expect_ok(result, ["setting=(('beta', 'two'), ('alpha', '1'))", 'name=None'])


@rule('setting_default_extend', 'guard', 'c028')
def test_guard_setting_default_extend_without_keyword_given_from_env_c028():
    result = invoke([], env={'APP_SETTING': "['beta=two', 'alpha=1']"}, plain=True)
    expect_error(result, 'Error: Invalid value for \'--setting\': "[\'beta=two\'," is not a valid NAME=VALUE pair.')


@rule('setting_default_extend', 'guard', 'c029')
def test_guard_setting_default_extend_without_keyword_one_given_c029():
    result = invoke(['--setting', 'alpha=1'], plain=True)
    expect_ok(result, ["setting=(('alpha', '1'),)", 'name=None'])


@rule('setting_key_value', 'boundary', 'x001')
def test_setting_key_value_extra_1_x001():
    result = invoke(['--setting', ' name=value '])
    expect_ok(result, ["setting=(('alpha', '1'), ('beta', 'two'), ('name', 'value'))", 'name=None'])


@rule('setting_key_value', 'boundary', 'x002')
def test_setting_key_value_extra_2_x002():
    result = invoke([], default_map={'setting': (' name=value ',)})
    expect_ok(result, ["setting=(('alpha', '1'), ('beta', 'two'), ('name', 'value'))", 'name=None'])


@rule('setting_key_value', 'boundary', 'x003')
def test_setting_key_value_extra_3_x003():
    result = invoke(['--setting', '1name=v'])
    expect_error(result, "Error: Invalid value for '--setting': '1name=v' is not a valid NAME=VALUE pair.")


@rule('setting_key_value', 'boundary', 'x004')
def test_setting_key_value_extra_4_x004():
    result = invoke([], env={'APP_SETTING': '1name=v'})
    expect_error(result, "Error: Invalid value for '--setting': '1name=v' is not a valid NAME=VALUE pair.")


@rule('setting_key_value', 'boundary', 'x005')
def test_setting_key_value_extra_5_x005():
    result = invoke(['--setting', '9key=y'])
    expect_error(result, "Error: Invalid value for '--setting': '9key=y' is not a valid NAME=VALUE pair.")


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {'APP_SETTING': 'gamma=3'}, {}, {}, ["setting=(('alpha', '1'), ('beta', 'two'), ('gamma', '3'))", 'name=None']),
    ([], {}, {'setting': ('beta=two', 'gamma=3', 'gamma=3')}, {}, ["setting=(('alpha', '1'), ('beta', 'two'), ('beta', 'two'), ('gamma', '3'), ('gamma', '3'))", 'name=None']),
    (['--setting', 'gamma=3', '--setting', 'beta=two', '--name', 'delta'], {'APP_SETTING': 'gamma=3 gamma=3'}, {}, {'name': 'delta'}, ["setting=(('alpha', '1'), ('beta', 'two'), ('gamma', '3'), ('beta', 'two'))", "name='delta'"]),
    (['--setting', 'alpha=1', '--name', 'gamma'], {'APP_SETTING': 'beta=two gamma=3 gamma=3'}, {'setting': ('gamma=3', 'gamma=3'), 'name': 'alpha'}, {}, ["setting=(('alpha', '1'), ('beta', 'two'), ('alpha', '1'))", "name='gamma'"]),
    ([], {}, {'name': 'delta'}, {}, ["setting=(('alpha', '1'), ('beta', 'two'))", "name='delta'"]),
    ([], {}, {'setting': ('alpha=1', 'gamma=3', 'alpha=1')}, {}, ["setting=(('alpha', '1'), ('beta', 'two'), ('alpha', '1'), ('gamma', '3'), ('alpha', '1'))", 'name=None']),
    (['--setting', 'gamma=3', '--setting', 'alpha=1'], {}, {'setting': ('beta=two', 'beta=two', 'gamma=3')}, {'setting': ('gamma=3',)}, ["setting=(('gamma', '3'), ('gamma', '3'), ('alpha', '1'))", 'name=None']),
    ([], {}, {'name': 'alpha'}, {}, ["setting=(('alpha', '1'), ('beta', 'two'))", "name='alpha'"]),
    (['--name', 'delta'], {}, {}, {}, ["setting=(('alpha', '1'), ('beta', 'two'))", "name='delta'"]),
    (['--setting', 'gamma=3', '--setting', 'gamma=3'], {}, {'setting': ('gamma=3', 'alpha=1')}, {}, ["setting=(('alpha', '1'), ('beta', 'two'), ('gamma', '3'), ('gamma', '3'))", 'name=None']),
    (['--name', 'delta'], {'APP_SETTING': 'alpha=1 beta=two beta=two'}, {}, {}, ["setting=(('alpha', '1'), ('beta', 'two'), ('alpha', '1'), ('beta', 'two'), ('beta', 'two'))", "name='delta'"]),
    ([], {}, {}, {}, ["setting=(('alpha', '1'), ('beta', 'two'))", 'name=None']),
    (['--setting', 'alpha=1', '--setting', 'alpha=1'], {}, {}, {}, ["setting=(('alpha', '1'), ('beta', 'two'), ('alpha', '1'), ('alpha', '1'))", 'name=None']),
    (['--setting', 'beta=two', '--setting', 'gamma=3'], {}, {}, {'setting': ('alpha=1', 'beta=two', 'gamma=3'), 'name': 'delta'}, ["setting=(('alpha', '1'), ('beta', 'two'), ('gamma', '3'), ('beta', 'two'), ('gamma', '3'))", "name='delta'"]),
    (['--setting', 'gamma=3'], {}, {}, {'setting': ('gamma=3', 'gamma=3')}, ["setting=(('gamma', '3'), ('gamma', '3'), ('gamma', '3'))", 'name=None']),
    (['--setting', 'alpha=1'], {'APP_SETTING': 'beta=two beta=two'}, {}, {}, ["setting=(('alpha', '1'), ('beta', 'two'), ('alpha', '1'))", 'name=None']),
    (['--setting', 'gamma=3', '--setting', 'beta=two'], {}, {}, {}, ["setting=(('alpha', '1'), ('beta', 'two'), ('gamma', '3'), ('beta', 'two'))", 'name=None']),
    (['--setting', 'alpha=1', '--setting', 'alpha=1', '--setting', 'alpha=1', '--name', 'gamma'], {}, {}, {}, ["setting=(('alpha', '1'), ('beta', 'two'), ('alpha', '1'), ('alpha', '1'), ('alpha', '1'))", "name='gamma'"]),
    (['--setting', 'beta=two', '--setting', 'alpha=1', '--name', 'delta'], {}, {}, {}, ["setting=(('alpha', '1'), ('beta', 'two'), ('beta', 'two'), ('alpha', '1'))", "name='delta'"]),
    (['--setting', 'alpha=1', '--setting', 'beta=two', '--setting', 'beta=two'], {}, {'name': 'beta'}, {'setting': ('beta=two', 'alpha=1', 'gamma=3'), 'name': 'delta'}, ["setting=(('beta', 'two'), ('alpha', '1'), ('gamma', '3'), ('alpha', '1'), ('beta', 'two'), ('beta', 'two'))", "name='beta'"]),
    (['--name', 'gamma', '--setting', 'beta=two', '--setting', 'gamma=3', '--setting', 'gamma=3'], {}, {}, {'name': 'gamma'}, ["setting=(('alpha', '1'), ('beta', 'two'), ('beta', 'two'), ('gamma', '3'), ('gamma', '3'))", "name='gamma'"]),
    ([], {'APP_SETTING': 'beta=two alpha=1 beta=two'}, {}, {}, ["setting=(('alpha', '1'), ('beta', 'two'), ('beta', 'two'), ('alpha', '1'), ('beta', 'two'))", 'name=None']),
    ([], {'APP_SETTING': 'beta=two alpha=1 alpha=1'}, {}, {'setting': ('beta=two', 'beta=two', 'beta=two')}, ["setting=(('beta', 'two'), ('beta', 'two'), ('beta', 'two'), ('beta', 'two'), ('alpha', '1'), ('alpha', '1'))", 'name=None']),
    ([], {'APP_SETTING': 'gamma=3 beta=two'}, {}, {'name': 'beta'}, ["setting=(('alpha', '1'), ('beta', 'two'), ('gamma', '3'), ('beta', 'two'))", "name='beta'"]),
    (['--setting', 'gamma=3', '--name', 'alpha'], {}, {}, {}, ["setting=(('alpha', '1'), ('beta', 'two'), ('gamma', '3'))", "name='alpha'"]),
    (['--setting', 'alpha=1', '--setting', 'alpha=1', '--setting', 'beta=two'], {}, {}, {}, ["setting=(('alpha', '1'), ('beta', 'two'), ('alpha', '1'), ('alpha', '1'), ('beta', 'two'))", 'name=None']),
    (['--setting', 'alpha=1'], {'APP_SETTING': 'alpha=1'}, {}, {'name': 'beta'}, ["setting=(('alpha', '1'), ('beta', 'two'), ('alpha', '1'))", "name='beta'"]),
    ([], {}, {'name': 'delta', 'setting': ('beta=two', 'beta=two', 'alpha=1')}, {}, ["setting=(('alpha', '1'), ('beta', 'two'), ('beta', 'two'), ('beta', 'two'), ('alpha', '1'))", "name='delta'"]),
    (['--setting', 'gamma=3'], {}, {}, {'name': 'alpha'}, ["setting=(('alpha', '1'), ('beta', 'two'), ('gamma', '3'))", "name='alpha'"]),
    (['--setting', 'beta=two', '--name', 'gamma'], {}, {'name': 'gamma'}, {}, ["setting=(('alpha', '1'), ('beta', 'two'), ('beta', 'two'))", "name='gamma'"]),
    (['--setting', 'gamma=3', '--setting', 'gamma=3', '--setting', 'alpha=1'], {}, {'name': 'beta'}, {}, ["setting=(('alpha', '1'), ('beta', 'two'), ('gamma', '3'), ('gamma', '3'), ('alpha', '1'))", "name='beta'"]),
    ([], {}, {'setting': ('alpha=1', 'alpha=1', 'alpha=1')}, {}, ["setting=(('alpha', '1'), ('beta', 'two'), ('alpha', '1'), ('alpha', '1'), ('alpha', '1'))", 'name=None']),
    (['--setting', 'beta=two', '--setting', 'gamma=3', '--setting', 'alpha=1'], {}, {'name': 'alpha'}, {'name': 'alpha', 'setting': ('beta=two', 'beta=two', 'gamma=3')}, ["setting=(('beta', 'two'), ('beta', 'two'), ('gamma', '3'), ('beta', 'two'), ('gamma', '3'), ('alpha', '1'))", "name='alpha'"]),
    (['--name', 'gamma', '--setting', 'alpha=1', '--setting', 'beta=two', '--setting', 'gamma=3'], {}, {}, {'setting': ('beta=two', 'gamma=3')}, ["setting=(('beta', 'two'), ('gamma', '3'), ('alpha', '1'), ('beta', 'two'), ('gamma', '3'))", "name='gamma'"]),
    (['--name', 'beta', '--setting', 'beta=two', '--setting', 'beta=two', '--setting', 'alpha=1'], {}, {'name': 'gamma'}, {'setting': ('gamma=3', 'gamma=3', 'beta=two')}, ["setting=(('gamma', '3'), ('gamma', '3'), ('beta', 'two'), ('beta', 'two'), ('beta', 'two'), ('alpha', '1'))", "name='beta'"]),
    (['--setting', 'gamma=3'], {}, {'name': 'delta'}, {'name': 'gamma'}, ["setting=(('alpha', '1'), ('beta', 'two'), ('gamma', '3'))", "name='delta'"]),
    (['--setting', 'alpha=1', '--setting', 'beta=two'], {}, {}, {}, ["setting=(('alpha', '1'), ('beta', 'two'), ('alpha', '1'), ('beta', 'two'))", 'name=None']),
    (['--setting', 'alpha=1'], {}, {'setting': ('alpha=1', 'beta=two')}, {}, ["setting=(('alpha', '1'), ('beta', 'two'), ('alpha', '1'))", 'name=None']),
    (['--name', 'alpha'], {'APP_SETTING': 'gamma=3 gamma=3 gamma=3'}, {}, {}, ["setting=(('alpha', '1'), ('beta', 'two'), ('gamma', '3'), ('gamma', '3'), ('gamma', '3'))", "name='alpha'"]),
    (['--name', 'alpha', '--setting', 'gamma=3', '--setting', 'alpha=1'], {}, {}, {}, ["setting=(('alpha', '1'), ('beta', 'two'), ('gamma', '3'), ('alpha', '1'))", "name='alpha'"]),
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
