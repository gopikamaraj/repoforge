"""Feature tests for lowercasedenvlistdatafilename, generated from its IR by RepoForge (Phase 0).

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
    @click.option('--text', type=click.LowercasedEnvListDataFileName(), multiple=True, envvar='APP_TEXT', **_default(defaults, 'text', None))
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
    expect_ok(result, ["text=('notes.json',)", 'name=None'])


@rule('text_src', 'single-source', 'c002')
def test_text_src_env_only_c002():
    result = invoke([], env={'APP_TEXT': 'report.json'})
    expect_ok(result, ["text=('report.json',)", 'name=None'])


@rule('text_src', 'single-source', 'c003')
def test_text_src_config_only_c003():
    result = invoke([], default_map={'text': ('notes.yaml',)})
    expect_ok(result, ["text=('notes.yaml',)", 'name=None'])


@rule('text_src', 'source-pair', 'c004')
def test_text_src_cli_and_env_c004():
    result = invoke(['--text', 'notes.json'], env={'APP_TEXT': 'report.json'})
    expect_ok(result, ["text=('notes.json',)", 'name=None'])


@rule('text_src', 'source-pair', 'c005')
def test_text_src_cli_and_config_c005():
    result = invoke(['--text', 'notes.json'], default_map={'text': ('notes.yaml',)})
    expect_ok(result, ["text=('notes.json',)", 'name=None'])


@rule('text_src', 'source-pair', 'c006')
def test_text_src_cli_and_default_c006():
    result = invoke(['--text', 'notes.json'], defaults={'text': ('report.yaml',)})
    expect_ok(result, ["text=('notes.json',)", 'name=None'])


@rule('text_src', 'source-pair', 'c007')
def test_text_src_env_and_config_c007():
    result = invoke([], env={'APP_TEXT': 'report.json'}, default_map={'text': ('notes.yaml',)})
    expect_ok(result, ["text=('report.json',)", 'name=None'])


@rule('text_src', 'source-pair', 'c008')
def test_text_src_env_and_default_c008():
    result = invoke([], env={'APP_TEXT': 'report.json'}, defaults={'text': ('report.yaml',)})
    expect_ok(result, ["text=('report.json',)", 'name=None'])


@rule('text_src', 'source-pair', 'c009')
def test_text_src_config_and_default_c009():
    result = invoke([], default_map={'text': ('notes.yaml',)}, defaults={'text': ('report.yaml',)})
    expect_ok(result, ["text=('notes.yaml',)", 'name=None'])


@rule('name_src', 'single-source', 'c010')
def test_name_src_cli_only_c010():
    result = invoke(['--name', 'alpha'])
    expect_ok(result, ['text=()', "name='alpha'"])


@rule('name_src', 'single-source', 'c011')
def test_name_src_config_only_c011():
    result = invoke([], default_map={'name': 'beta'})
    expect_ok(result, ['text=()', "name='beta'"])


@rule('name_src', 'single-source', 'c012')
def test_name_src_default_only_c012():
    result = invoke([], defaults={'name': 'gamma'})
    expect_ok(result, ['text=()', "name='gamma'"])


@rule('name_src', 'source-pair', 'c013')
def test_name_src_cli_and_config_c013():
    result = invoke(['--name', 'alpha'], default_map={'name': 'beta'})
    expect_ok(result, ['text=()', "name='alpha'"])


@rule('name_src', 'source-pair', 'c014')
def test_name_src_cli_and_default_c014():
    result = invoke(['--name', 'alpha'], defaults={'name': 'gamma'})
    expect_ok(result, ['text=()', "name='alpha'"])


@rule('name_src', 'source-pair', 'c015')
def test_name_src_config_and_default_c015():
    result = invoke([], default_map={'name': 'beta'}, defaults={'name': 'gamma'})
    expect_ok(result, ['text=()', "name='beta'"])


@rule('text_split_env', 'env-list', 'c016')
def test_text_split_env_two_items_c016():
    result = invoke([], env={'APP_TEXT': 'notes.json,report.json'})
    expect_ok(result, ["text=('notes.json', 'report.json')", 'name=None'])


@rule('text_split_env', 'env-list', 'c017')
def test_text_split_env_spaces_c017():
    result = invoke([], env={'APP_TEXT': ' notes.json , report.json '})
    expect_ok(result, ["text=('notes.json', 'report.json')", 'name=None'])


@rule('text_split_env', 'env-list', 'c018')
def test_text_split_env_empty_item_c018():
    result = invoke([], env={'APP_TEXT': 'notes.json,,report.json'})
    expect_ok(result, ["text=('notes.json', 'report.json')", 'name=None'])


@rule('text_split_env', 'env-list', 'c019')
def test_text_split_env_one_item_c019():
    result = invoke([], env={'APP_TEXT': 'notes.json'})
    expect_ok(result, ["text=('notes.json',)", 'name=None'])


@rule('text_split_env', 'env-list', 'c020')
def test_text_split_env_trailing_c020():
    result = invoke([], env={'APP_TEXT': 'notes.json,'})
    expect_ok(result, ["text=('notes.json',)", 'name=None'])


@rule('text_lower', 'mixed-case', 'c021')
def test_text_lower_mixed_case_c021():
    result = invoke(['--text', 'MiXeD'])
    expect_error(result, "Error: Invalid value for '--text': 'MiXeD' does not end with one of .json, .yaml.")


@rule('text_extensions', 'suffix-hit', 'c022')
def test_text_extensions_ends_yaml_c022():
    result = invoke(['--text', 'notes.yaml'])
    expect_ok(result, ["text=('notes.yaml',)", 'name=None'])


@rule('text_extensions', 'suffix-case', 'c023')
def test_text_extensions_upper_case_extension_c023():
    result = invoke(['--text', 'NOTES.JSON'])
    expect_ok(result, ["text=('notes.json',)", 'name=None'])


@rule('text_extensions', 'suffix-case', 'c024')
def test_text_extensions_mixed_case_extension_c024():
    result = invoke(['--text', 'notes.Yaml'])
    expect_ok(result, ["text=('notes.yaml',)", 'name=None'])


@rule('text_extensions', 'suffix-bare', 'c025')
def test_text_extensions_only_the_extension_c025():
    result = invoke(['--text', '.json'])
    expect_ok(result, ["text=('.json',)", 'name=None'])


@rule('text_extensions', 'suffix-miss', 'c026')
def test_text_extensions_extension_with_more_c026():
    result = invoke(['--text', 'notes.jsonx'])
    expect_error(result, "Error: Invalid value for '--text': 'notes.jsonx' does not end with one of .json, .yaml.")


@rule('text_extensions', 'suffix-miss', 'c027')
def test_text_extensions_extension_in_the_middle_c027():
    result = invoke(['--text', 'notes.json.bak'])
    expect_error(result, "Error: Invalid value for '--text': 'notes.json.bak' does not end with one of .json, .yaml.")


@rule('text_extensions', 'suffix-miss', 'c028')
def test_text_extensions_extension_without_dot_c028():
    result = invoke(['--text', 'notesjson'])
    expect_error(result, "Error: Invalid value for '--text': 'notesjson' does not end with one of .json, .yaml.")


@rule('text_extensions', 'suffix-miss', 'c029')
def test_text_extensions_no_dot_c029():
    result = invoke(['--text', 'notes'])
    expect_error(result, "Error: Invalid value for '--text': 'notes' does not end with one of .json, .yaml.")


@rule('text_extensions', 'suffix-miss', 'c030')
def test_text_extensions_other_extension_c030():
    result = invoke(['--text', 'notes.exe'])
    expect_error(result, "Error: Invalid value for '--text': 'notes.exe' does not end with one of .json, .yaml.")


@rule('text_extensions', 'suffix-miss', 'c031')
def test_text_extensions_empty_c031():
    result = invoke(['--text', ''])
    expect_error(result, "Error: Invalid value for '--text': '' does not end with one of .json, .yaml.")


@rule('text_extensions', 'suffix-env', 'c032')
def test_text_extensions_extension_from_env_c032():
    result = invoke([], env={'APP_TEXT': 'env.yaml'})
    expect_ok(result, ["text=('env.yaml',)", 'name=None'])


@rule('text_extensions', 'suffix-env', 'c033')
def test_text_extensions_miss_from_env_c033():
    result = invoke([], env={'APP_TEXT': 'env.exe'})
    expect_error(result, "Error: Invalid value for '--text': 'env.exe' does not end with one of .json, .yaml.")


@rule('text_split_env', 'boundary', 'x001')
def test_text_split_env_extra_1_x001():
    result = invoke([], env={'APP_TEXT': '  padded  '})
    expect_error(result, "Error: Invalid value for '--text': 'padded' does not end with one of .json, .yaml.")


@rule('text_split_env', 'boundary', 'x002')
def test_text_split_env_extra_2_x002():
    result = invoke([], env={'APP_TEXT': '\tbeta '})
    expect_error(result, "Error: Invalid value for '--text': 'beta' does not end with one of .json, .yaml.")


@rule('text_split_env', 'boundary', 'x003')
def test_text_split_env_extra_3_x003():
    result = invoke([], env={'APP_TEXT': ' gamma'})
    expect_error(result, "Error: Invalid value for '--text': 'gamma' does not end with one of .json, .yaml.")


@rule('text_split_env', 'boundary', 'x004')
def test_text_split_env_extra_4_x004():
    result = invoke([], env={'APP_TEXT': '   '})
    expect_ok(result, ['text=()', 'name=None'])


@rule('text_split_env', 'boundary', 'x005')
def test_text_split_env_extra_5_x005():
    result = invoke([], env={'APP_TEXT': ','})
    expect_ok(result, ['text=()', 'name=None'])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {'APP_TEXT': 'report.yaml'}, {'text': ('notes.json', 'notes.yaml')}, {}, ["text=('report.yaml',)", 'name=None']),
    (['--name', 'gamma', '--text', 'notes.yaml', '--text', 'report.json'], {}, {}, {'name': 'alpha'}, ["text=('notes.yaml', 'report.json')", "name='gamma'"]),
    (['--text', 'report.yaml'], {'APP_TEXT': 'report.yaml,report.json'}, {}, {'text': ('report.json', 'notes.yaml', 'report.yaml')}, ["text=('report.yaml',)", 'name=None']),
    (['--text', 'report.yaml', '--text', 'report.json', '--text', 'notes.yaml', '--name', 'gamma'], {}, {'name': 'alpha'}, {}, ["text=('report.yaml', 'report.json', 'notes.yaml')", "name='gamma'"]),
    ([], {}, {'name': 'delta'}, {}, ['text=()', "name='delta'"]),
    (['--name', 'alpha'], {}, {'text': ('report.json', 'report.json', 'report.yaml')}, {'name': 'beta'}, ["text=('report.json', 'report.json', 'report.yaml')", "name='alpha'"]),
    ([], {}, {'text': ('report.yaml', 'report.yaml', 'notes.json')}, {'name': 'gamma'}, ["text=('report.yaml', 'report.yaml', 'notes.json')", "name='gamma'"]),
    (['--name', 'alpha'], {}, {}, {}, ['text=()', "name='alpha'"]),
    ([], {}, {}, {}, ['text=()', 'name=None']),
    ([], {}, {'text': ('report.yaml', 'report.json', 'report.yaml')}, {'text': ('notes.yaml', 'notes.yaml'), 'name': 'gamma'}, ["text=('report.yaml', 'report.json', 'report.yaml')", "name='gamma'"]),
    (['--name', 'gamma'], {}, {'name': 'beta'}, {}, ['text=()', "name='gamma'"]),
    (['--text', 'report.yaml', '--text', 'notes.yaml'], {}, {'text': ('notes.json', 'notes.yaml', 'notes.yaml'), 'name': 'beta'}, {}, ["text=('report.yaml', 'notes.yaml')", "name='beta'"]),
    ([], {}, {'text': ('report.yaml', 'report.json', 'report.yaml'), 'name': 'beta'}, {}, ["text=('report.yaml', 'report.json', 'report.yaml')", "name='beta'"]),
    (['--text', 'notes.yaml', '--text', 'notes.json', '--name', 'beta'], {}, {}, {}, ["text=('notes.yaml', 'notes.json')", "name='beta'"]),
    (['--name', 'alpha', '--text', 'notes.yaml', '--text', 'notes.json', '--text', 'notes.yaml'], {'APP_TEXT': 'report.yaml,notes.yaml'}, {'name': 'beta', 'text': ('notes.json',)}, {'name': 'beta'}, ["text=('notes.yaml', 'notes.json', 'notes.yaml')", "name='alpha'"]),
    (['--text', 'report.yaml', '--text', 'report.json'], {}, {}, {'name': 'delta'}, ["text=('report.yaml', 'report.json')", "name='delta'"]),
    (['--name', 'delta'], {}, {}, {'name': 'gamma'}, ['text=()', "name='delta'"]),
    (['--name', 'delta'], {}, {}, {'text': ('report.yaml', 'report.json', 'report.json')}, ["text=('report.yaml', 'report.json', 'report.json')", "name='delta'"]),
    (['--text', 'report.yaml', '--text', 'notes.json', '--text', 'notes.json'], {}, {'text': ('report.yaml', 'notes.yaml', 'report.yaml')}, {}, ["text=('report.yaml', 'notes.json', 'notes.json')", 'name=None']),
    (['--text', 'notes.yaml', '--text', 'report.json'], {'APP_TEXT': 'report.yaml'}, {'name': 'alpha'}, {}, ["text=('notes.yaml', 'report.json')", "name='alpha'"]),
    ([], {'APP_TEXT': 'notes.yaml,notes.json'}, {}, {'name': 'delta'}, ["text=('notes.yaml', 'notes.json')", "name='delta'"]),
    (['--text', 'report.json', '--text', 'notes.json', '--name', 'beta'], {}, {}, {}, ["text=('report.json', 'notes.json')", "name='beta'"]),
    ([], {'APP_TEXT': 'notes.json,notes.yaml,notes.yaml'}, {'text': ('report.json', 'notes.yaml')}, {'text': ('report.json', 'notes.yaml', 'report.yaml')}, ["text=('notes.json', 'notes.yaml', 'notes.yaml')", 'name=None']),
    (['--text', 'notes.json', '--text', 'notes.json', '--text', 'notes.yaml'], {}, {}, {}, ["text=('notes.json', 'notes.json', 'notes.yaml')", 'name=None']),
    (['--text', 'notes.json'], {'APP_TEXT': 'report.json'}, {}, {'name': 'beta'}, ["text=('notes.json',)", "name='beta'"]),
    ([], {}, {'name': 'delta', 'text': ('notes.yaml', 'report.yaml', 'notes.json')}, {}, ["text=('notes.yaml', 'report.yaml', 'notes.json')", "name='delta'"]),
    (['--text', 'report.yaml'], {}, {}, {'name': 'alpha'}, ["text=('report.yaml',)", "name='alpha'"]),
    (['--text', 'report.yaml', '--name', 'gamma'], {}, {'name': 'gamma'}, {}, ["text=('report.yaml',)", "name='gamma'"]),
    (['--text', 'notes.json', '--text', 'notes.yaml', '--text', 'report.yaml'], {}, {'name': 'beta'}, {'text': ('report.yaml',)}, ["text=('notes.json', 'notes.yaml', 'report.yaml')", "name='beta'"]),
    ([], {'APP_TEXT': 'notes.json,notes.yaml,report.yaml'}, {'name': 'beta'}, {}, ["text=('notes.json', 'notes.yaml', 'report.yaml')", "name='beta'"]),
    (['--text', 'report.yaml', '--name', 'alpha'], {}, {}, {}, ["text=('report.yaml',)", "name='alpha'"]),
    (['--name', 'gamma', '--text', 'notes.json', '--text', 'report.yaml', '--text', 'notes.yaml'], {'APP_TEXT': 'report.json'}, {}, {}, ["text=('notes.json', 'report.yaml', 'notes.yaml')", "name='gamma'"]),
    (['--name', 'beta', '--text', 'report.yaml', '--text', 'report.yaml', '--text', 'notes.json'], {}, {'name': 'gamma'}, {'text': ('notes.yaml', 'report.yaml', 'report.yaml')}, ["text=('report.yaml', 'report.yaml', 'notes.json')", "name='beta'"]),
    ([], {}, {'text': ('report.json', 'report.json')}, {}, ["text=('report.json', 'report.json')", 'name=None']),
    (['--text', 'notes.json', '--text', 'notes.yaml'], {}, {}, {}, ["text=('notes.json', 'notes.yaml')", 'name=None']),
    (['--text', 'notes.json'], {}, {'text': ('report.json', 'notes.yaml')}, {}, ["text=('notes.json',)", 'name=None']),
    (['--name', 'alpha'], {'APP_TEXT': 'notes.yaml,report.yaml,notes.yaml'}, {}, {'text': ('notes.json',)}, ["text=('notes.yaml', 'report.yaml', 'notes.yaml')", "name='alpha'"]),
    (['--name', 'beta'], {}, {}, {'text': ('notes.json', 'notes.yaml')}, ["text=('notes.json', 'notes.yaml')", "name='beta'"]),
    (['--text', 'report.json', '--name', 'delta'], {}, {}, {}, ["text=('report.json',)", "name='delta'"]),
    ([], {}, {}, {'text': ('report.json', 'notes.yaml', 'notes.yaml')}, ["text=('report.json', 'notes.yaml', 'notes.yaml')", 'name=None']),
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
