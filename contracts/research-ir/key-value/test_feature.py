"""Feature tests for key-value, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ('APP_DEFINE',)


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.option('-D', '--define', type=click.KeyValue(), multiple=True, envvar='APP_DEFINE', **_default(defaults, 'define', None))
    def cli(define):
        ctx = click.get_current_context()
        click.echo(f"define={define!r}")
        click.echo(f"define:source={ctx.get_parameter_source('define').name}")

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
    assert not any(out.startswith(('define=',)) for out in result.output.splitlines())


@rule('def_src', 'single-source', 'c001')
@rule('def_state', 'state', 'c001')
def test_def_src_cli_only_c001():
    result = invoke(['--define', 'alpha=1'])
    expect_ok(result, ["define=(('alpha', '1'),)", 'define:source=COMMANDLINE'])


@rule('def_src', 'single-source', 'c002')
def test_def_src_env_only_c002():
    result = invoke([], env={'APP_DEFINE': 'beta=two'})
    expect_ok(result, ["define=(('beta', 'two'),)", 'define:source=ENVIRONMENT'])


@rule('def_src', 'single-source', 'c003')
def test_def_src_config_only_c003():
    result = invoke([], default_map={'define': ('gamma=3',)})
    expect_ok(result, ["define=(('gamma', '3'),)", 'define:source=DEFAULT_MAP'])


@rule('def_src', 'source-pair', 'c004')
def test_def_src_cli_and_env_c004():
    result = invoke(['--define', 'alpha=1'], env={'APP_DEFINE': 'beta=two'})
    expect_ok(result, ["define=(('alpha', '1'),)", 'define:source=COMMANDLINE'])


@rule('def_src', 'source-pair', 'c005')
def test_def_src_cli_and_config_c005():
    result = invoke(['--define', 'alpha=1'], default_map={'define': ('gamma=3',)})
    expect_ok(result, ["define=(('alpha', '1'),)", 'define:source=COMMANDLINE'])


@rule('def_src', 'source-pair', 'c006')
def test_def_src_cli_and_default_c006():
    result = invoke(['--define', 'alpha=1'], defaults={'define': ('alpha=1',)})
    expect_ok(result, ["define=(('alpha', '1'),)", 'define:source=COMMANDLINE'])


@rule('def_src', 'source-pair', 'c007')
def test_def_src_env_and_config_c007():
    result = invoke([], env={'APP_DEFINE': 'beta=two'}, default_map={'define': ('gamma=3',)})
    expect_ok(result, ["define=(('beta', 'two'),)", 'define:source=ENVIRONMENT'])


@rule('def_src', 'source-pair', 'c008')
def test_def_src_env_and_default_c008():
    result = invoke([], env={'APP_DEFINE': 'beta=two'}, defaults={'define': ('alpha=1',)})
    expect_ok(result, ["define=(('beta', 'two'),)", 'define:source=ENVIRONMENT'])


@rule('def_src', 'source-pair', 'c009')
def test_def_src_config_and_default_c009():
    result = invoke([], default_map={'define': ('gamma=3',)}, defaults={'define': ('alpha=1',)})
    expect_ok(result, ["define=(('gamma', '3'),)", 'define:source=DEFAULT_MAP'])


@rule('def_split', 'env-list', 'c010')
def test_def_split_two_items_c010():
    result = invoke([], env={'APP_DEFINE': 'alpha=1,beta=two'})
    expect_ok(result, ["define=(('alpha', '1'), ('beta', 'two'))", 'define:source=ENVIRONMENT'])


@rule('def_split', 'env-list', 'c011')
def test_def_split_spaces_c011():
    result = invoke([], env={'APP_DEFINE': ' alpha=1 , beta=two '})
    expect_ok(result, ["define=(('alpha', '1'), ('beta', 'two'))", 'define:source=ENVIRONMENT'])


@rule('def_split', 'env-list', 'c012')
def test_def_split_empty_item_c012():
    result = invoke([], env={'APP_DEFINE': 'alpha=1,,beta=two'})
    expect_ok(result, ["define=(('alpha', '1'), ('beta', 'two'))", 'define:source=ENVIRONMENT'])


@rule('def_split', 'env-list', 'c013')
@rule('def_state', 'state', 'c013')
def test_def_split_one_item_c013():
    result = invoke([], env={'APP_DEFINE': 'alpha=1'})
    expect_ok(result, ["define=(('alpha', '1'),)", 'define:source=ENVIRONMENT'])


@rule('def_split', 'env-list', 'c014')
def test_def_split_trailing_c014():
    result = invoke([], env={'APP_DEFINE': 'alpha=1,'})
    expect_ok(result, ["define=(('alpha', '1'),)", 'define:source=ENVIRONMENT'])


@rule('def_pair', 'valid', 'c015')
def test_def_pair_pair_c015():
    result = invoke(['--define', 'name=value'])
    expect_ok(result, ["define=(('name', 'value'),)", 'define:source=COMMANDLINE'])


@rule('def_pair', 'valid', 'c016')
def test_def_pair_empty_value_c016():
    result = invoke(['--define', 'name='])
    expect_ok(result, ["define=(('name', ''),)", 'define:source=COMMANDLINE'])


@rule('def_pair', 'valid', 'c017')
def test_def_pair_separator_in_value_c017():
    result = invoke(['--define', 'name=a=b'])
    expect_ok(result, ["define=(('name', 'a=b'),)", 'define:source=COMMANDLINE'])


@rule('def_pair', 'valid', 'c018')
def test_def_pair_padded_c018():
    result = invoke(['--define', '  name=value '])
    expect_ok(result, ["define=(('name', 'value'),)", 'define:source=COMMANDLINE'])


@rule('def_pair', 'invalid', 'c019')
def test_def_pair_no_separator_c019():
    result = invoke(['--define', 'novalue'])
    expect_error(result, "Error: Invalid value for '-D' / '--define': 'novalue' is not a valid NAME=VALUE pair.")


@rule('def_pair', 'invalid', 'c020')
def test_def_pair_empty_key_c020():
    result = invoke(['--define', '=value'])
    expect_error(result, "Error: Invalid value for '-D' / '--define': '=value' is not a valid NAME=VALUE pair.")


@rule('def_pair', 'invalid', 'c021')
def test_def_pair_bad_key_c021():
    result = invoke(['--define', '1name=value'])
    expect_error(result, "Error: Invalid value for '-D' / '--define': '1name=value' is not a valid NAME=VALUE pair.")


@rule('def_pair', 'invalid', 'c022')
def test_def_pair_empty_c022():
    result = invoke(['--define', ''])
    expect_error(result, "Error: Invalid value for '-D' / '--define': '' is not a valid NAME=VALUE pair.")


@rule('def_state', 'state', 'c023')
def test_def_state_source_config_c023():
    result = invoke([], default_map={'define': ('alpha=1',)})
    expect_ok(result, ["define=(('alpha', '1'),)", 'define:source=DEFAULT_MAP'])


@rule('def_state', 'state', 'c024')
def test_def_state_source_default_c024():
    result = invoke([])
    expect_ok(result, ['define=()', 'define:source=DEFAULT'])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    (['--define', 'alpha=1', '--define', 'alpha=1', '--define', 'gamma=3'], {}, {}, {}, ["define=(('alpha', '1'), ('alpha', '1'), ('gamma', '3'))", 'define:source=COMMANDLINE']),
    (['--define', 'beta=two', '--define', 'alpha=1', '--define', 'gamma=3'], {}, {}, {}, ["define=(('beta', 'two'), ('alpha', '1'), ('gamma', '3'))", 'define:source=COMMANDLINE']),
    (['--define', 'gamma=3', '--define', 'gamma=3'], {}, {}, {'define': ('gamma=3', 'beta=two')}, ["define=(('gamma', '3'), ('gamma', '3'))", 'define:source=COMMANDLINE']),
    (['--define', 'beta=two', '--define', 'gamma=3', '--define', 'beta=two'], {'APP_DEFINE': 'gamma=3,gamma=3'}, {}, {}, ["define=(('beta', 'two'), ('gamma', '3'), ('beta', 'two'))", 'define:source=COMMANDLINE']),
    ([], {'APP_DEFINE': 'beta=two,alpha=1'}, {}, {'define': ('gamma=3', 'alpha=1', 'beta=two')}, ["define=(('beta', 'two'), ('alpha', '1'))", 'define:source=ENVIRONMENT']),
    (['--define', 'gamma=3'], {}, {}, {}, ["define=(('gamma', '3'),)", 'define:source=COMMANDLINE']),
    ([], {}, {}, {}, ['define=()', 'define:source=DEFAULT']),
    (['--define', 'beta=two', '--define', 'alpha=1', '--define', 'gamma=3'], {'APP_DEFINE': 'beta=two'}, {'define': ('gamma=3', 'beta=two')}, {}, ["define=(('beta', 'two'), ('alpha', '1'), ('gamma', '3'))", 'define:source=COMMANDLINE']),
    (['--define', 'alpha=1'], {}, {}, {}, ["define=(('alpha', '1'),)", 'define:source=COMMANDLINE']),
    ([], {}, {'define': ('alpha=1', 'gamma=3', 'gamma=3')}, {'define': ('alpha=1', 'beta=two', 'beta=two')}, ["define=(('alpha', '1'), ('gamma', '3'), ('gamma', '3'))", 'define:source=DEFAULT_MAP']),
    (['--define', 'gamma=3', '--define', 'gamma=3'], {'APP_DEFINE': 'alpha=1'}, {}, {'define': ('alpha=1',)}, ["define=(('gamma', '3'), ('gamma', '3'))", 'define:source=COMMANDLINE']),
    ([], {}, {'define': ('gamma=3',)}, {}, ["define=(('gamma', '3'),)", 'define:source=DEFAULT_MAP']),
    ([], {'APP_DEFINE': 'beta=two,gamma=3,beta=two'}, {}, {}, ["define=(('beta', 'two'), ('gamma', '3'), ('beta', 'two'))", 'define:source=ENVIRONMENT']),
    (['--define', 'alpha=1', '--define', 'gamma=3', '--define', 'gamma=3'], {'APP_DEFINE': 'gamma=3,gamma=3'}, {}, {'define': ('gamma=3', 'alpha=1')}, ["define=(('alpha', '1'), ('gamma', '3'), ('gamma', '3'))", 'define:source=COMMANDLINE']),
    ([], {'APP_DEFINE': 'beta=two,alpha=1'}, {}, {}, ["define=(('beta', 'two'), ('alpha', '1'))", 'define:source=ENVIRONMENT']),
    (['--define', 'gamma=3', '--define', 'alpha=1', '--define', 'beta=two'], {'APP_DEFINE': 'alpha=1,alpha=1'}, {}, {}, ["define=(('gamma', '3'), ('alpha', '1'), ('beta', 'two'))", 'define:source=COMMANDLINE']),
    (['--define', 'beta=two', '--define', 'beta=two', '--define', 'gamma=3'], {}, {}, {'define': ('alpha=1', 'beta=two', 'gamma=3')}, ["define=(('beta', 'two'), ('beta', 'two'), ('gamma', '3'))", 'define:source=COMMANDLINE']),
    ([], {}, {}, {'define': ('beta=two',)}, ["define=(('beta', 'two'),)", 'define:source=DEFAULT']),
    ([], {}, {}, {'define': ('gamma=3', 'beta=two', 'alpha=1')}, ["define=(('gamma', '3'), ('beta', 'two'), ('alpha', '1'))", 'define:source=DEFAULT']),
    ([], {'APP_DEFINE': 'beta=two,beta=two'}, {}, {}, ["define=(('beta', 'two'), ('beta', 'two'))", 'define:source=ENVIRONMENT']),
    (['--define', 'beta=two', '--define', 'gamma=3'], {}, {'define': ('beta=two',)}, {}, ["define=(('beta', 'two'), ('gamma', '3'))", 'define:source=COMMANDLINE']),
    (['--define', 'gamma=3', '--define', 'alpha=1', '--define', 'gamma=3'], {'APP_DEFINE': 'gamma=3,gamma=3'}, {'define': ('beta=two',)}, {'define': ('beta=two', 'alpha=1', 'gamma=3')}, ["define=(('gamma', '3'), ('alpha', '1'), ('gamma', '3'))", 'define:source=COMMANDLINE']),
    (['--define', 'beta=two', '--define', 'beta=two'], {'APP_DEFINE': 'alpha=1'}, {}, {}, ["define=(('beta', 'two'), ('beta', 'two'))", 'define:source=COMMANDLINE']),
    ([], {'APP_DEFINE': 'gamma=3'}, {}, {'define': ('alpha=1', 'gamma=3')}, ["define=(('gamma', '3'),)", 'define:source=ENVIRONMENT']),
    ([], {'APP_DEFINE': 'gamma=3,alpha=1'}, {}, {}, ["define=(('gamma', '3'), ('alpha', '1'))", 'define:source=ENVIRONMENT']),
    (['--define', 'beta=two', '--define', 'alpha=1', '--define', 'gamma=3'], {}, {}, {'define': ('alpha=1', 'alpha=1', 'beta=two')}, ["define=(('beta', 'two'), ('alpha', '1'), ('gamma', '3'))", 'define:source=COMMANDLINE']),
    ([], {}, {}, {'define': ('gamma=3', 'gamma=3')}, ["define=(('gamma', '3'), ('gamma', '3'))", 'define:source=DEFAULT']),
    (['--define', 'beta=two', '--define', 'alpha=1'], {}, {}, {}, ["define=(('beta', 'two'), ('alpha', '1'))", 'define:source=COMMANDLINE']),
    (['--define', 'gamma=3', '--define', 'beta=two'], {}, {}, {}, ["define=(('gamma', '3'), ('beta', 'two'))", 'define:source=COMMANDLINE']),
    (['--define', 'alpha=1', '--define', 'beta=two', '--define', 'beta=two'], {'APP_DEFINE': 'beta=two,alpha=1,alpha=1'}, {}, {'define': ('beta=two', 'beta=two', 'beta=two')}, ["define=(('alpha', '1'), ('beta', 'two'), ('beta', 'two'))", 'define:source=COMMANDLINE']),
    (['--define', 'beta=two', '--define', 'beta=two', '--define', 'gamma=3'], {'APP_DEFINE': 'gamma=3,beta=two'}, {'define': ('gamma=3', 'beta=two')}, {}, ["define=(('beta', 'two'), ('beta', 'two'), ('gamma', '3'))", 'define:source=COMMANDLINE']),
    ([], {'APP_DEFINE': 'beta=two'}, {}, {}, ["define=(('beta', 'two'),)", 'define:source=ENVIRONMENT']),
    ([], {}, {}, {'define': ('gamma=3',)}, ["define=(('gamma', '3'),)", 'define:source=DEFAULT']),
    (['--define', 'alpha=1', '--define', 'alpha=1'], {}, {'define': ('alpha=1', 'beta=two', 'beta=two')}, {'define': ('gamma=3', 'alpha=1')}, ["define=(('alpha', '1'), ('alpha', '1'))", 'define:source=COMMANDLINE']),
    (['--define', 'alpha=1', '--define', 'beta=two', '--define', 'beta=two'], {}, {}, {}, ["define=(('alpha', '1'), ('beta', 'two'), ('beta', 'two'))", 'define:source=COMMANDLINE']),
    (['--define', 'gamma=3', '--define', 'gamma=3'], {'APP_DEFINE': 'gamma=3,alpha=1'}, {}, {'define': ('beta=two',)}, ["define=(('gamma', '3'), ('gamma', '3'))", 'define:source=COMMANDLINE']),
    ([], {'APP_DEFINE': 'alpha=1,beta=two,gamma=3'}, {}, {'define': ('alpha=1', 'beta=two')}, ["define=(('alpha', '1'), ('beta', 'two'), ('gamma', '3'))", 'define:source=ENVIRONMENT']),
    (['--define', 'gamma=3', '--define', 'alpha=1'], {}, {}, {}, ["define=(('gamma', '3'), ('alpha', '1'))", 'define:source=COMMANDLINE']),
    (['--define', 'alpha=1', '--define', 'alpha=1'], {}, {}, {}, ["define=(('alpha', '1'), ('alpha', '1'))", 'define:source=COMMANDLINE']),
    ([], {}, {}, {'define': ('gamma=3', 'beta=two')}, ["define=(('gamma', '3'), ('beta', 'two'))", 'define:source=DEFAULT']),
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
