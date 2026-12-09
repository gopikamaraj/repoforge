"""Feature tests for letterstext-config-key-config-section, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ('APP_TEXT',)


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.option('--text', type=click.LettersText(), envvar='APP_TEXT', **_default(defaults, 'text', None), **({} if plain else {'config_key': 'settings.text', 'config_section': 'common'}))
    @click.option('--name', **_default(defaults, 'name', None))
    def cli(text, name):
        click.echo(f"text={text!r}")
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
    assert not any(out.startswith(('text=', 'name=')) for out in result.output.splitlines())


@rule('text_src', 'single-source', 'c001')
def test_text_src_cli_only_c001():
    result = invoke(['--text', 'alpha'])
    expect_ok(result, ["text='alpha'", 'name=None'])


@rule('text_src', 'single-source', 'c002')
def test_text_src_env_only_c002():
    result = invoke([], env={'APP_TEXT': 'beta'})
    expect_ok(result, ["text='beta'", 'name=None'])


@rule('text_src', 'single-source', 'c003')
@rule('text_config', 'path-absent', 'c003')
def test_text_src_config_only_c003():
    result = invoke([], default_map={'text': 'gamma'})
    expect_ok(result, ["text='gamma'", 'name=None'])


@rule('text_src', 'single-source', 'c004')
def test_text_src_default_only_c004():
    result = invoke([], defaults={'text': 'delta'})
    expect_ok(result, ["text='delta'", 'name=None'])


@rule('text_src', 'source-pair', 'c005')
def test_text_src_cli_and_env_c005():
    result = invoke(['--text', 'alpha'], env={'APP_TEXT': 'beta'})
    expect_ok(result, ["text='alpha'", 'name=None'])


@rule('text_src', 'source-pair', 'c006')
def test_text_src_cli_and_config_c006():
    result = invoke(['--text', 'alpha'], default_map={'text': 'gamma'})
    expect_ok(result, ["text='alpha'", 'name=None'])


@rule('text_src', 'source-pair', 'c007')
def test_text_src_cli_and_default_c007():
    result = invoke(['--text', 'alpha'], defaults={'text': 'delta'})
    expect_ok(result, ["text='alpha'", 'name=None'])


@rule('text_src', 'source-pair', 'c008')
def test_text_src_env_and_config_c008():
    result = invoke([], env={'APP_TEXT': 'beta'}, default_map={'text': 'gamma'})
    expect_ok(result, ["text='beta'", 'name=None'])


@rule('text_src', 'source-pair', 'c009')
def test_text_src_env_and_default_c009():
    result = invoke([], env={'APP_TEXT': 'beta'}, defaults={'text': 'delta'})
    expect_ok(result, ["text='beta'", 'name=None'])


@rule('text_src', 'source-pair', 'c010')
def test_text_src_config_and_default_c010():
    result = invoke([], default_map={'text': 'gamma'}, defaults={'text': 'delta'})
    expect_ok(result, ["text='gamma'", 'name=None'])


@rule('name_src', 'single-source', 'c011')
def test_name_src_cli_only_c011():
    result = invoke(['--name', 'alpha'])
    expect_ok(result, ['text=None', "name='alpha'"])


@rule('name_src', 'single-source', 'c012')
def test_name_src_config_only_c012():
    result = invoke([], default_map={'name': 'beta'})
    expect_ok(result, ['text=None', "name='beta'"])


@rule('name_src', 'single-source', 'c013')
def test_name_src_default_only_c013():
    result = invoke([], defaults={'name': 'gamma'})
    expect_ok(result, ['text=None', "name='gamma'"])


@rule('name_src', 'source-pair', 'c014')
def test_name_src_cli_and_config_c014():
    result = invoke(['--name', 'alpha'], default_map={'name': 'beta'})
    expect_ok(result, ['text=None', "name='alpha'"])


@rule('name_src', 'source-pair', 'c015')
def test_name_src_cli_and_default_c015():
    result = invoke(['--name', 'alpha'], defaults={'name': 'gamma'})
    expect_ok(result, ['text=None', "name='alpha'"])


@rule('name_src', 'source-pair', 'c016')
def test_name_src_config_and_default_c016():
    result = invoke([], default_map={'name': 'beta'}, defaults={'name': 'gamma'})
    expect_ok(result, ['text=None', "name='beta'"])


@rule('text_pattern', 'mismatch', 'c017')
def test_text_pattern_mismatch_c017():
    result = invoke(['--text', '!!'])
    expect_error(result, "Error: Invalid value for '--text': '!!' does not match the required pattern.")


@rule('text_config', 'path', 'c018')
def test_text_config_path_only_c018():
    result = invoke([], default_map={'settings': {'text': 'alpha'}})
    expect_ok(result, ["text='alpha'", 'name=None'])


@rule('text_config', 'path-vs-own', 'c019')
def test_text_config_path_and_own_key_c019():
    result = invoke([], default_map={'settings': {'text': 'alpha'}, 'text': 'gamma'})
    expect_ok(result, ["text='alpha'", 'name=None'])


@rule('text_config', 'path-vs-own', 'c020')
def test_text_config_path_own_and_default_c020():
    result = invoke([], default_map={'settings': {'text': 'alpha'}, 'text': 'gamma'}, defaults={'text': 'beta'})
    expect_ok(result, ["text='alpha'", 'name=None'])


@rule('text_config', 'path-blocked', 'c021')
def test_text_config_path_through_a_text_c021():
    result = invoke([], default_map={'settings': 'plain-text'})
    expect_ok(result, ['text=None', 'name=None'])


@rule('text_config', 'path-partial', 'c022')
def test_text_config_path_prefix_without_key_c022():
    result = invoke([], default_map={'settings': {'other': 'alpha'}})
    expect_ok(result, ['text=None', 'name=None'])


@rule('text_config', 'section', 'c023')
def test_text_config_section_only_c023():
    result = invoke([], default_map={'common': {'text': 'beta'}})
    expect_ok(result, ["text='beta'", 'name=None'])


@rule('text_config', 'section-vs-own', 'c024')
def test_text_config_section_and_own_key_c024():
    result = invoke([], default_map={'common': {'text': 'beta'}, 'text': 'gamma'})
    expect_ok(result, ["text='beta'", 'name=None'])


@rule('text_config', 'section-vs-own', 'c025')
def test_text_config_section_own_and_default_c025():
    result = invoke([], default_map={'common': {'text': 'beta'}, 'text': 'gamma'}, defaults={'text': 'alpha'})
    expect_ok(result, ["text='beta'", 'name=None'])


@rule('text_config', 'section-absent', 'c026')
def test_text_config_section_without_the_key_c026():
    result = invoke([], default_map={'common': {'other_key': 'beta'}})
    expect_ok(result, ['text=None', 'name=None'])


@rule('text_config', 'section-blocked', 'c027')
def test_text_config_section_is_a_text_c027():
    result = invoke([], default_map={'common': 'plain-text'})
    expect_ok(result, ['text=None', 'name=None'])


@rule('text_config', 'order', 'c028')
def test_text_config_path_and_section_c028():
    result = invoke([], default_map={'settings': {'text': 'alpha'}, 'common': {'text': 'beta'}})
    expect_ok(result, ["text='alpha'", 'name=None'])


@rule('text_config', 'order', 'c029')
def test_text_config_path_section_and_own_c029():
    result = invoke([], default_map={'settings': {'text': 'alpha'}, 'common': {'text': 'beta'}, 'text': 'gamma'})
    expect_ok(result, ["text='alpha'", 'name=None'])


@rule('text_config', 'precedence', 'c030')
def test_text_config_env_over_config_c030():
    result = invoke([], env={'APP_TEXT': 'beta'}, default_map={'settings': {'text': 'alpha'}})
    expect_ok(result, ["text='beta'", 'name=None'])


@rule('text_config', 'precedence', 'c031')
def test_text_config_cli_over_config_c031():
    result = invoke(['--text', 'beta'], default_map={'settings': {'text': 'alpha'}})
    expect_ok(result, ["text='beta'", 'name=None'])


@rule('text_config', 'precedence', 'c032')
def test_text_config_config_over_default_c032():
    result = invoke([], default_map={'settings': {'text': 'alpha'}}, defaults={'text': 'beta'})
    expect_ok(result, ["text='alpha'", 'name=None'])


@rule('text_config', 'checked', 'c033')
def test_text_config_path_value_checked_c033():
    result = invoke([], default_map={'settings': {'text': 'zz-outsider'}})
    expect_error(result, "Error: Invalid value for '--text': 'zz-outsider' does not match the required pattern.")


@rule('text_config', 'own-checked', 'c034')
def test_text_config_path_accepted_own_rejected_c034():
    result = invoke([], default_map={'settings': {'text': 'alpha'}, 'text': 'zz-outsider'})
    expect_ok(result, ["text='alpha'", 'name=None'])


@rule('text_config', 'checked', 'c035')
def test_text_config_section_value_checked_c035():
    result = invoke([], default_map={'common': {'text': 'zz-outsider'}})
    expect_error(result, "Error: Invalid value for '--text': 'zz-outsider' does not match the required pattern.")


@rule('text_config', 'own-checked', 'c036')
def test_text_config_section_accepted_own_rejected_c036():
    result = invoke([], default_map={'common': {'text': 'beta'}, 'text': 'zz-outsider'})
    expect_ok(result, ["text='beta'", 'name=None'])


@rule('text_config', 'order-checked', 'c037')
def test_text_config_path_rejected_section_accepted_c037():
    result = invoke([], default_map={'settings': {'text': 'zz-outsider'}, 'common': {'text': 'beta'}})
    expect_error(result, "Error: Invalid value for '--text': 'zz-outsider' does not match the required pattern.")


@rule('text_config', 'order-checked', 'c038')
def test_text_config_path_accepted_section_rejected_c038():
    result = invoke([], default_map={'settings': {'text': 'alpha'}, 'common': {'text': 'zz-outsider'}})
    expect_ok(result, ["text='alpha'", 'name=None'])


@rule('text_config', 'guard', 'c039')
def test_guard_text_config_without_keyword_path_value_checked_c039():
    result = invoke([], default_map={'settings': {'text': 'zz-outsider'}}, plain=True)
    expect_ok(result, ['text=None', 'name=None'])


@rule('text_config', 'guard', 'c040')
def test_guard_text_config_without_keyword_section_value_checked_c040():
    result = invoke([], default_map={'common': {'text': 'zz-outsider'}}, plain=True)
    expect_ok(result, ['text=None', 'name=None'])


@rule('text_config', 'guard', 'c041')
def test_guard_text_config_without_keyword_path_rejected_section_accepted_c041():
    result = invoke([], default_map={'settings': {'text': 'zz-outsider'}, 'common': {'text': 'beta'}}, plain=True)
    expect_ok(result, ['text=None', 'name=None'])


@rule('text_config', 'guard', 'c042')
def test_guard_text_config_without_keyword_path_only_c042():
    result = invoke([], default_map={'settings': {'text': 'alpha'}}, plain=True)
    expect_ok(result, ['text=None', 'name=None'])


@rule('text_config', 'guard', 'c043')
def test_guard_text_config_without_keyword_section_only_c043():
    result = invoke([], default_map={'common': {'text': 'beta'}}, plain=True)
    expect_ok(result, ['text=None', 'name=None'])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {'APP_TEXT': 'alpha'}, {}, {'text': 'delta'}, ["text='alpha'", 'name=None']),
    ([], {}, {'text': 'gamma', 'name': 'gamma'}, {}, ["text='gamma'", "name='gamma'"]),
    (['--name', 'gamma'], {}, {}, {'name': 'gamma', 'text': 'delta'}, ["text='delta'", "name='gamma'"]),
    (['--text', 'beta', '--name', 'alpha'], {}, {'text': 'beta'}, {}, ["text='beta'", "name='alpha'"]),
    (['--name', 'alpha'], {}, {}, {'text': 'gamma', 'name': 'gamma'}, ["text='gamma'", "name='alpha'"]),
    (['--text', 'delta'], {}, {'name': 'beta'}, {'text': 'alpha'}, ["text='delta'", "name='beta'"]),
    ([], {}, {'text': 'delta', 'name': 'alpha'}, {}, ["text='delta'", "name='alpha'"]),
    ([], {}, {'text': 'alpha', 'name': 'gamma'}, {'name': 'gamma'}, ["text='alpha'", "name='gamma'"]),
    ([], {}, {'name': 'beta', 'text': 'gamma'}, {}, ["text='gamma'", "name='beta'"]),
    ([], {}, {'text': 'alpha'}, {}, ["text='alpha'", 'name=None']),
    (['--name', 'beta'], {}, {'text': 'delta'}, {}, ["text='delta'", "name='beta'"]),
    (['--name', 'beta'], {}, {}, {}, ['text=None', "name='beta'"]),
    (['--name', 'beta'], {}, {}, {'name': 'beta'}, ['text=None', "name='beta'"]),
    (['--name', 'gamma', '--text', 'alpha'], {}, {}, {}, ["text='alpha'", "name='gamma'"]),
    ([], {}, {'name': 'delta'}, {'text': 'delta', 'name': 'alpha'}, ["text='delta'", "name='delta'"]),
    (['--text', 'beta'], {}, {'text': 'gamma'}, {}, ["text='beta'", 'name=None']),
    ([], {}, {}, {}, ['text=None', 'name=None']),
    ([], {'APP_TEXT': 'beta'}, {'text': 'beta', 'name': 'gamma'}, {'name': 'delta'}, ["text='beta'", "name='gamma'"]),
    (['--name', 'beta', '--text', 'alpha'], {}, {}, {}, ["text='alpha'", "name='beta'"]),
    (['--text', 'gamma'], {}, {}, {}, ["text='gamma'", 'name=None']),
    ([], {}, {}, {'text': 'delta'}, ["text='delta'", 'name=None']),
    (['--text', 'delta'], {}, {}, {'name': 'delta'}, ["text='delta'", "name='delta'"]),
    (['--text', 'delta'], {}, {}, {}, ["text='delta'", 'name=None']),
    (['--name', 'gamma'], {}, {}, {}, ['text=None', "name='gamma'"]),
    (['--name', 'delta'], {}, {}, {}, ['text=None', "name='delta'"]),
    (['--name', 'gamma'], {}, {'text': 'beta'}, {'text': 'gamma'}, ["text='beta'", "name='gamma'"]),
    ([], {}, {}, {'text': 'alpha', 'name': 'delta'}, ["text='alpha'", "name='delta'"]),
    (['--text', 'beta'], {}, {'name': 'delta'}, {}, ["text='beta'", "name='delta'"]),
    (['--text', 'alpha'], {}, {'name': 'beta'}, {}, ["text='alpha'", "name='beta'"]),
    (['--text', 'beta'], {'APP_TEXT': 'delta'}, {'name': 'beta'}, {}, ["text='beta'", "name='beta'"]),
    (['--name', 'alpha'], {'APP_TEXT': 'gamma'}, {}, {'text': 'gamma'}, ["text='gamma'", "name='alpha'"]),
    (['--text', 'beta'], {}, {}, {}, ["text='beta'", 'name=None']),
    (['--name', 'alpha'], {}, {}, {}, ['text=None', "name='alpha'"]),
    (['--name', 'beta'], {'APP_TEXT': 'beta'}, {'text': 'alpha'}, {}, ["text='beta'", "name='beta'"]),
    (['--name', 'alpha'], {}, {'name': 'gamma'}, {}, ['text=None', "name='alpha'"]),
    (['--text', 'delta', '--name', 'gamma'], {}, {}, {}, ["text='delta'", "name='gamma'"]),
    (['--name', 'gamma'], {'APP_TEXT': 'gamma'}, {'name': 'gamma'}, {'text': 'delta'}, ["text='gamma'", "name='gamma'"]),
    ([], {}, {'text': 'gamma'}, {'text': 'beta'}, ["text='gamma'", 'name=None']),
    (['--text', 'delta'], {}, {'name': 'gamma'}, {'name': 'alpha'}, ["text='delta'", "name='gamma'"]),
    ([], {'APP_TEXT': 'delta'}, {'text': 'delta'}, {}, ["text='delta'", 'name=None']),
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
