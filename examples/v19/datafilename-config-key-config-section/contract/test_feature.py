"""Feature tests for datafilename-config-key-config-section, generated from its IR by RepoForge (Phase 0).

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
    @click.option('--text', type=click.DataFileName(), envvar='APP_TEXT', **_default(defaults, 'text', None), **({} if plain else {'config_key': 'settings.text', 'config_section': 'common'}))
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
@rule('text_extensions', 'suffix-hit', 'c001')
def test_text_src_cli_only_c001():
    result = invoke(['--text', 'notes.json'])
    expect_ok(result, ["text='notes.json'", 'name=None'])


@rule('text_src', 'single-source', 'c002')
def test_text_src_env_only_c002():
    result = invoke([], env={'APP_TEXT': 'report.json'})
    expect_ok(result, ["text='report.json'", 'name=None'])


@rule('text_src', 'single-source', 'c003')
@rule('text_config', 'path-absent', 'c003')
def test_text_src_config_only_c003():
    result = invoke([], default_map={'text': 'notes.yaml'})
    expect_ok(result, ["text='notes.yaml'", 'name=None'])


@rule('text_src', 'single-source', 'c004')
def test_text_src_default_only_c004():
    result = invoke([], defaults={'text': 'report.yaml'})
    expect_ok(result, ["text='report.yaml'", 'name=None'])


@rule('text_src', 'source-pair', 'c005')
def test_text_src_cli_and_env_c005():
    result = invoke(['--text', 'notes.json'], env={'APP_TEXT': 'report.json'})
    expect_ok(result, ["text='notes.json'", 'name=None'])


@rule('text_src', 'source-pair', 'c006')
def test_text_src_cli_and_config_c006():
    result = invoke(['--text', 'notes.json'], default_map={'text': 'notes.yaml'})
    expect_ok(result, ["text='notes.json'", 'name=None'])


@rule('text_src', 'source-pair', 'c007')
def test_text_src_cli_and_default_c007():
    result = invoke(['--text', 'notes.json'], defaults={'text': 'report.yaml'})
    expect_ok(result, ["text='notes.json'", 'name=None'])


@rule('text_src', 'source-pair', 'c008')
def test_text_src_env_and_config_c008():
    result = invoke([], env={'APP_TEXT': 'report.json'}, default_map={'text': 'notes.yaml'})
    expect_ok(result, ["text='report.json'", 'name=None'])


@rule('text_src', 'source-pair', 'c009')
def test_text_src_env_and_default_c009():
    result = invoke([], env={'APP_TEXT': 'report.json'}, defaults={'text': 'report.yaml'})
    expect_ok(result, ["text='report.json'", 'name=None'])


@rule('text_src', 'source-pair', 'c010')
def test_text_src_config_and_default_c010():
    result = invoke([], default_map={'text': 'notes.yaml'}, defaults={'text': 'report.yaml'})
    expect_ok(result, ["text='notes.yaml'", 'name=None'])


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


@rule('text_extensions', 'suffix-hit', 'c017')
def test_text_extensions_ends_yaml_c017():
    result = invoke(['--text', 'notes.yaml'])
    expect_ok(result, ["text='notes.yaml'", 'name=None'])


@rule('text_extensions', 'suffix-case', 'c018')
def test_text_extensions_upper_case_extension_c018():
    result = invoke(['--text', 'NOTES.JSON'])
    expect_ok(result, ["text='NOTES.JSON'", 'name=None'])


@rule('text_extensions', 'suffix-case', 'c019')
def test_text_extensions_mixed_case_extension_c019():
    result = invoke(['--text', 'notes.Yaml'])
    expect_ok(result, ["text='notes.Yaml'", 'name=None'])


@rule('text_extensions', 'suffix-bare', 'c020')
def test_text_extensions_only_the_extension_c020():
    result = invoke(['--text', '.json'])
    expect_ok(result, ["text='.json'", 'name=None'])


@rule('text_extensions', 'suffix-miss', 'c021')
def test_text_extensions_extension_with_more_c021():
    result = invoke(['--text', 'notes.jsonx'])
    expect_error(result, "Error: Invalid value for '--text': 'notes.jsonx' does not end with one of .json, .yaml.")


@rule('text_extensions', 'suffix-miss', 'c022')
def test_text_extensions_extension_in_the_middle_c022():
    result = invoke(['--text', 'notes.json.bak'])
    expect_error(result, "Error: Invalid value for '--text': 'notes.json.bak' does not end with one of .json, .yaml.")


@rule('text_extensions', 'suffix-miss', 'c023')
def test_text_extensions_extension_without_dot_c023():
    result = invoke(['--text', 'notesjson'])
    expect_error(result, "Error: Invalid value for '--text': 'notesjson' does not end with one of .json, .yaml.")


@rule('text_extensions', 'suffix-miss', 'c024')
def test_text_extensions_no_dot_c024():
    result = invoke(['--text', 'notes'])
    expect_error(result, "Error: Invalid value for '--text': 'notes' does not end with one of .json, .yaml.")


@rule('text_extensions', 'suffix-miss', 'c025')
def test_text_extensions_other_extension_c025():
    result = invoke(['--text', 'notes.exe'])
    expect_error(result, "Error: Invalid value for '--text': 'notes.exe' does not end with one of .json, .yaml.")


@rule('text_extensions', 'suffix-miss', 'c026')
def test_text_extensions_empty_c026():
    result = invoke(['--text', ''])
    expect_error(result, "Error: Invalid value for '--text': '' does not end with one of .json, .yaml.")


@rule('text_extensions', 'suffix-env', 'c027')
def test_text_extensions_extension_from_env_c027():
    result = invoke([], env={'APP_TEXT': 'env.yaml'})
    expect_ok(result, ["text='env.yaml'", 'name=None'])


@rule('text_extensions', 'suffix-env', 'c028')
def test_text_extensions_miss_from_env_c028():
    result = invoke([], env={'APP_TEXT': 'env.exe'})
    expect_error(result, "Error: Invalid value for '--text': 'env.exe' does not end with one of .json, .yaml.")


@rule('text_extensions', 'suffix-config', 'c029')
def test_text_extensions_extension_from_config_c029():
    result = invoke([], default_map={'text': 'cfg.json'})
    expect_ok(result, ["text='cfg.json'", 'name=None'])


@rule('text_extensions', 'suffix-config', 'c030')
def test_text_extensions_miss_from_config_c030():
    result = invoke([], default_map={'text': 'cfg.exe'})
    expect_error(result, "Error: Invalid value for '--text': 'cfg.exe' does not end with one of .json, .yaml.")


@rule('text_config', 'path', 'c031')
def test_text_config_path_only_c031():
    result = invoke([], default_map={'settings': {'text': 'notes.json'}})
    expect_ok(result, ["text='notes.json'", 'name=None'])


@rule('text_config', 'path-vs-own', 'c032')
def test_text_config_path_and_own_key_c032():
    result = invoke([], default_map={'settings': {'text': 'notes.json'}, 'text': 'notes.yaml'})
    expect_ok(result, ["text='notes.json'", 'name=None'])


@rule('text_config', 'path-vs-own', 'c033')
def test_text_config_path_own_and_default_c033():
    result = invoke([], default_map={'settings': {'text': 'notes.json'}, 'text': 'notes.yaml'}, defaults={'text': 'report.json'})
    expect_ok(result, ["text='notes.json'", 'name=None'])


@rule('text_config', 'path-blocked', 'c034')
def test_text_config_path_through_a_text_c034():
    result = invoke([], default_map={'settings': 'plain-text'})
    expect_ok(result, ['text=None', 'name=None'])


@rule('text_config', 'path-partial', 'c035')
def test_text_config_path_prefix_without_key_c035():
    result = invoke([], default_map={'settings': {'other': 'notes.json'}})
    expect_ok(result, ['text=None', 'name=None'])


@rule('text_config', 'section', 'c036')
def test_text_config_section_only_c036():
    result = invoke([], default_map={'common': {'text': 'report.json'}})
    expect_ok(result, ["text='report.json'", 'name=None'])


@rule('text_config', 'section-vs-own', 'c037')
def test_text_config_section_and_own_key_c037():
    result = invoke([], default_map={'common': {'text': 'report.json'}, 'text': 'notes.yaml'})
    expect_ok(result, ["text='report.json'", 'name=None'])


@rule('text_config', 'section-vs-own', 'c038')
def test_text_config_section_own_and_default_c038():
    result = invoke([], default_map={'common': {'text': 'report.json'}, 'text': 'notes.yaml'}, defaults={'text': 'notes.json'})
    expect_ok(result, ["text='report.json'", 'name=None'])


@rule('text_config', 'section-absent', 'c039')
def test_text_config_section_without_the_key_c039():
    result = invoke([], default_map={'common': {'other_key': 'report.json'}})
    expect_ok(result, ['text=None', 'name=None'])


@rule('text_config', 'section-blocked', 'c040')
def test_text_config_section_is_a_text_c040():
    result = invoke([], default_map={'common': 'plain-text'})
    expect_ok(result, ['text=None', 'name=None'])


@rule('text_config', 'order', 'c041')
def test_text_config_path_and_section_c041():
    result = invoke([], default_map={'settings': {'text': 'notes.json'}, 'common': {'text': 'report.json'}})
    expect_ok(result, ["text='notes.json'", 'name=None'])


@rule('text_config', 'order', 'c042')
def test_text_config_path_section_and_own_c042():
    result = invoke([], default_map={'settings': {'text': 'notes.json'}, 'common': {'text': 'report.json'}, 'text': 'notes.yaml'})
    expect_ok(result, ["text='notes.json'", 'name=None'])


@rule('text_config', 'precedence', 'c043')
def test_text_config_env_over_config_c043():
    result = invoke([], env={'APP_TEXT': 'report.json'}, default_map={'settings': {'text': 'notes.json'}})
    expect_ok(result, ["text='report.json'", 'name=None'])


@rule('text_config', 'precedence', 'c044')
def test_text_config_cli_over_config_c044():
    result = invoke(['--text', 'report.json'], default_map={'settings': {'text': 'notes.json'}})
    expect_ok(result, ["text='report.json'", 'name=None'])


@rule('text_config', 'precedence', 'c045')
def test_text_config_config_over_default_c045():
    result = invoke([], default_map={'settings': {'text': 'notes.json'}}, defaults={'text': 'report.json'})
    expect_ok(result, ["text='notes.json'", 'name=None'])


@rule('text_config', 'checked', 'c046')
def test_text_config_path_value_checked_c046():
    result = invoke([], default_map={'settings': {'text': 'zz-outsider'}})
    expect_error(result, "Error: Invalid value for '--text': 'zz-outsider' does not end with one of .json, .yaml.")


@rule('text_config', 'own-checked', 'c047')
def test_text_config_path_accepted_own_rejected_c047():
    result = invoke([], default_map={'settings': {'text': 'notes.json'}, 'text': 'zz-outsider'})
    expect_ok(result, ["text='notes.json'", 'name=None'])


@rule('text_config', 'checked', 'c048')
def test_text_config_section_value_checked_c048():
    result = invoke([], default_map={'common': {'text': 'zz-outsider'}})
    expect_error(result, "Error: Invalid value for '--text': 'zz-outsider' does not end with one of .json, .yaml.")


@rule('text_config', 'own-checked', 'c049')
def test_text_config_section_accepted_own_rejected_c049():
    result = invoke([], default_map={'common': {'text': 'report.json'}, 'text': 'zz-outsider'})
    expect_ok(result, ["text='report.json'", 'name=None'])


@rule('text_config', 'order-checked', 'c050')
def test_text_config_path_rejected_section_accepted_c050():
    result = invoke([], default_map={'settings': {'text': 'zz-outsider'}, 'common': {'text': 'report.json'}})
    expect_error(result, "Error: Invalid value for '--text': 'zz-outsider' does not end with one of .json, .yaml.")


@rule('text_config', 'order-checked', 'c051')
def test_text_config_path_accepted_section_rejected_c051():
    result = invoke([], default_map={'settings': {'text': 'notes.json'}, 'common': {'text': 'zz-outsider'}})
    expect_ok(result, ["text='notes.json'", 'name=None'])


@rule('text_config', 'guard', 'c052')
def test_guard_text_config_without_keyword_path_value_checked_c052():
    result = invoke([], default_map={'settings': {'text': 'zz-outsider'}}, plain=True)
    expect_ok(result, ['text=None', 'name=None'])


@rule('text_config', 'guard', 'c053')
def test_guard_text_config_without_keyword_section_value_checked_c053():
    result = invoke([], default_map={'common': {'text': 'zz-outsider'}}, plain=True)
    expect_ok(result, ['text=None', 'name=None'])


@rule('text_config', 'guard', 'c054')
def test_guard_text_config_without_keyword_path_rejected_section_accepted_c054():
    result = invoke([], default_map={'settings': {'text': 'zz-outsider'}, 'common': {'text': 'report.json'}}, plain=True)
    expect_ok(result, ['text=None', 'name=None'])


@rule('text_config', 'guard', 'c055')
def test_guard_text_config_without_keyword_path_only_c055():
    result = invoke([], default_map={'settings': {'text': 'notes.json'}}, plain=True)
    expect_ok(result, ['text=None', 'name=None'])


@rule('text_config', 'guard', 'c056')
def test_guard_text_config_without_keyword_section_only_c056():
    result = invoke([], default_map={'common': {'text': 'report.json'}}, plain=True)
    expect_ok(result, ['text=None', 'name=None'])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {'APP_TEXT': 'notes.json'}, {}, {'text': 'report.yaml'}, ["text='notes.json'", 'name=None']),
    ([], {}, {'text': 'notes.yaml', 'name': 'gamma'}, {}, ["text='notes.yaml'", "name='gamma'"]),
    (['--name', 'gamma'], {}, {}, {'name': 'gamma', 'text': 'report.yaml'}, ["text='report.yaml'", "name='gamma'"]),
    (['--text', 'report.json', '--name', 'alpha'], {}, {'text': 'report.json'}, {}, ["text='report.json'", "name='alpha'"]),
    (['--name', 'alpha'], {}, {}, {'text': 'notes.yaml', 'name': 'gamma'}, ["text='notes.yaml'", "name='alpha'"]),
    (['--text', 'report.yaml'], {}, {'name': 'beta'}, {'text': 'notes.json'}, ["text='report.yaml'", "name='beta'"]),
    ([], {}, {'text': 'report.yaml', 'name': 'alpha'}, {}, ["text='report.yaml'", "name='alpha'"]),
    ([], {}, {'text': 'notes.json', 'name': 'gamma'}, {'name': 'gamma'}, ["text='notes.json'", "name='gamma'"]),
    ([], {}, {'name': 'beta', 'text': 'notes.yaml'}, {}, ["text='notes.yaml'", "name='beta'"]),
    ([], {}, {'text': 'notes.json'}, {}, ["text='notes.json'", 'name=None']),
    (['--name', 'beta'], {}, {'text': 'report.yaml'}, {}, ["text='report.yaml'", "name='beta'"]),
    (['--name', 'beta'], {}, {}, {}, ['text=None', "name='beta'"]),
    (['--name', 'beta'], {}, {}, {'name': 'beta'}, ['text=None', "name='beta'"]),
    (['--name', 'gamma', '--text', 'notes.json'], {}, {}, {}, ["text='notes.json'", "name='gamma'"]),
    ([], {}, {'name': 'delta'}, {'text': 'report.yaml', 'name': 'alpha'}, ["text='report.yaml'", "name='delta'"]),
    (['--text', 'report.json'], {}, {'text': 'notes.yaml'}, {}, ["text='report.json'", 'name=None']),
    ([], {}, {}, {}, ['text=None', 'name=None']),
    ([], {'APP_TEXT': 'report.json'}, {'text': 'report.json', 'name': 'gamma'}, {'name': 'delta'}, ["text='report.json'", "name='gamma'"]),
    (['--name', 'beta', '--text', 'notes.json'], {}, {}, {}, ["text='notes.json'", "name='beta'"]),
    (['--text', 'notes.yaml'], {}, {}, {}, ["text='notes.yaml'", 'name=None']),
    ([], {}, {}, {'text': 'report.yaml'}, ["text='report.yaml'", 'name=None']),
    (['--text', 'report.yaml'], {}, {}, {'name': 'delta'}, ["text='report.yaml'", "name='delta'"]),
    (['--text', 'report.yaml'], {}, {}, {}, ["text='report.yaml'", 'name=None']),
    (['--name', 'gamma'], {}, {}, {}, ['text=None', "name='gamma'"]),
    (['--name', 'delta'], {}, {}, {}, ['text=None', "name='delta'"]),
    (['--name', 'gamma'], {}, {'text': 'report.json'}, {'text': 'notes.yaml'}, ["text='report.json'", "name='gamma'"]),
    ([], {}, {}, {'text': 'notes.json', 'name': 'delta'}, ["text='notes.json'", "name='delta'"]),
    (['--text', 'report.json'], {}, {'name': 'delta'}, {}, ["text='report.json'", "name='delta'"]),
    (['--text', 'notes.json'], {}, {'name': 'beta'}, {}, ["text='notes.json'", "name='beta'"]),
    (['--text', 'report.json'], {'APP_TEXT': 'report.yaml'}, {'name': 'beta'}, {}, ["text='report.json'", "name='beta'"]),
    (['--name', 'alpha'], {'APP_TEXT': 'notes.yaml'}, {}, {'text': 'notes.yaml'}, ["text='notes.yaml'", "name='alpha'"]),
    (['--text', 'report.json'], {}, {}, {}, ["text='report.json'", 'name=None']),
    (['--name', 'alpha'], {}, {}, {}, ['text=None', "name='alpha'"]),
    (['--name', 'beta'], {'APP_TEXT': 'report.json'}, {'text': 'notes.json'}, {}, ["text='report.json'", "name='beta'"]),
    (['--name', 'alpha'], {}, {'name': 'gamma'}, {}, ['text=None', "name='alpha'"]),
    (['--text', 'report.yaml', '--name', 'gamma'], {}, {}, {}, ["text='report.yaml'", "name='gamma'"]),
    (['--name', 'gamma'], {'APP_TEXT': 'notes.yaml'}, {'name': 'gamma'}, {'text': 'report.yaml'}, ["text='notes.yaml'", "name='gamma'"]),
    ([], {}, {'text': 'notes.yaml'}, {'text': 'report.json'}, ["text='notes.yaml'", 'name=None']),
    (['--text', 'report.yaml'], {}, {'name': 'gamma'}, {'name': 'alpha'}, ["text='report.yaml'", "name='gamma'"]),
    ([], {'APP_TEXT': 'report.yaml'}, {'text': 'report.yaml'}, {}, ["text='report.yaml'", 'name=None']),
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
