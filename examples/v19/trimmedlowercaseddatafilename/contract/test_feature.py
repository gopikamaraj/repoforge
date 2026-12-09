"""Feature tests for trimmedlowercaseddatafilename, generated from its IR by RepoForge (Phase 0).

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
    @click.argument('text', type=click.TrimmedLowercasedDataFileName(), **_default(defaults, 'text', None))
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
    result = invoke(['notes.json'])
    expect_ok(result, ["text='notes.json'", 'name=None'])


@rule('text_src', 'source-pair', 'c002')
def test_text_src_cli_and_config_c002():
    result = invoke(['notes.json'], default_map={'text': 'report.json'})
    expect_ok(result, ["text='notes.json'", 'name=None'])


@rule('text_src', 'source-pair', 'c003')
def test_text_src_cli_and_default_c003():
    result = invoke(['notes.json'], defaults={'text': 'notes.yaml'})
    expect_ok(result, ["text='notes.json'", 'name=None'])


@rule('text_strip', 'padded', 'c004')
def test_text_strip_padded_c004():
    result = invoke(['  padded  '])
    expect_error(result, "Error: Invalid value for 'TRIMMEDLOWERCASEDDATAFILENAME': '  padded  ' does not end with one of .json, .yaml.")


@rule('text_lower', 'mixed-case', 'c005')
def test_text_lower_mixed_case_c005():
    result = invoke(['MiXeD'])
    expect_error(result, "Error: Invalid value for 'TRIMMEDLOWERCASEDDATAFILENAME': 'MiXeD' does not end with one of .json, .yaml.")


@rule('text_extensions', 'suffix-hit', 'c006')
def test_text_extensions_ends_yaml_c006():
    result = invoke(['notes.yaml'])
    expect_ok(result, ["text='notes.yaml'", 'name=None'])


@rule('text_extensions', 'suffix-case', 'c007')
def test_text_extensions_upper_case_extension_c007():
    result = invoke(['NOTES.JSON'])
    expect_ok(result, ["text='notes.json'", 'name=None'])


@rule('text_extensions', 'suffix-case', 'c008')
def test_text_extensions_mixed_case_extension_c008():
    result = invoke(['notes.Yaml'])
    expect_ok(result, ["text='notes.yaml'", 'name=None'])


@rule('text_extensions', 'suffix-bare', 'c009')
def test_text_extensions_only_the_extension_c009():
    result = invoke(['.json'])
    expect_ok(result, ["text='.json'", 'name=None'])


@rule('text_extensions', 'suffix-miss', 'c010')
def test_text_extensions_extension_with_more_c010():
    result = invoke(['notes.jsonx'])
    expect_error(result, "Error: Invalid value for 'TRIMMEDLOWERCASEDDATAFILENAME': 'notes.jsonx' does not end with one of .json, .yaml.")


@rule('text_extensions', 'suffix-miss', 'c011')
def test_text_extensions_extension_in_the_middle_c011():
    result = invoke(['notes.json.bak'])
    expect_error(result, "Error: Invalid value for 'TRIMMEDLOWERCASEDDATAFILENAME': 'notes.json.bak' does not end with one of .json, .yaml.")


@rule('text_extensions', 'suffix-miss', 'c012')
def test_text_extensions_extension_without_dot_c012():
    result = invoke(['notesjson'])
    expect_error(result, "Error: Invalid value for 'TRIMMEDLOWERCASEDDATAFILENAME': 'notesjson' does not end with one of .json, .yaml.")


@rule('text_extensions', 'suffix-miss', 'c013')
def test_text_extensions_no_dot_c013():
    result = invoke(['notes'])
    expect_error(result, "Error: Invalid value for 'TRIMMEDLOWERCASEDDATAFILENAME': 'notes' does not end with one of .json, .yaml.")


@rule('text_extensions', 'suffix-miss', 'c014')
def test_text_extensions_other_extension_c014():
    result = invoke(['notes.exe'])
    expect_error(result, "Error: Invalid value for 'TRIMMEDLOWERCASEDDATAFILENAME': 'notes.exe' does not end with one of .json, .yaml.")


@rule('text_extensions', 'suffix-miss', 'c015')
def test_text_extensions_empty_c015():
    result = invoke([''])
    expect_error(result, "Error: Invalid value for 'TRIMMEDLOWERCASEDDATAFILENAME': '' does not end with one of .json, .yaml.")


@rule('text_extensions', 'suffix-strip', 'c016')
def test_text_extensions_padded_extension_c016():
    result = invoke(['  notes.json  '])
    expect_ok(result, ["text='notes.json'", 'name=None'])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    (['report.json', '--name', 'alpha'], {}, {'text': 'report.json'}, {}, ["text='report.json'", "name='alpha'"]),
    (['report.yaml'], {}, {'name': 'alpha'}, {'text': 'notes.json'}, ["text='report.yaml'", "name='alpha'"]),
    (['--name', 'alpha', 'notes.json'], {}, {}, {}, ["text='notes.json'", "name='alpha'"]),
    (['report.json'], {}, {'text': 'notes.yaml'}, {}, ["text='report.json'", 'name=None']),
    (['notes.yaml'], {}, {}, {}, ["text='notes.yaml'", 'name=None']),
    (['report.yaml'], {}, {}, {'name': 'alpha'}, ["text='report.yaml'", "name='alpha'"]),
    (['report.yaml'], {}, {}, {}, ["text='report.yaml'", 'name=None']),
    (['report.json'], {}, {'name': 'alpha'}, {}, ["text='report.json'", "name='alpha'"]),
    (['notes.json'], {}, {'name': 'alpha'}, {}, ["text='notes.json'", "name='alpha'"]),
    (['report.json'], {}, {}, {'name': 'alpha'}, ["text='report.json'", "name='alpha'"]),
    (['notes.yaml'], {}, {'text': 'notes.json'}, {'text': 'report.yaml'}, ["text='notes.yaml'", 'name=None']),
    (['--name', 'alpha', 'notes.yaml'], {}, {'name': 'alpha'}, {'name': 'alpha'}, ["text='notes.yaml'", "name='alpha'"]),
    (['notes.json', '--name', 'alpha'], {}, {}, {}, ["text='notes.json'", "name='alpha'"]),
    (['report.json'], {}, {'name': 'alpha'}, {'name': 'alpha'}, ["text='report.json'", "name='alpha'"]),
    (['report.yaml'], {}, {'name': 'alpha', 'text': 'notes.yaml'}, {'text': 'notes.json'}, ["text='report.yaml'", "name='alpha'"]),
    (['report.json', '--name', 'alpha'], {}, {'name': 'alpha'}, {'name': 'alpha'}, ["text='report.json'", "name='alpha'"]),
    (['notes.json'], {}, {'name': 'alpha'}, {'name': 'alpha'}, ["text='notes.json'", "name='alpha'"]),
    (['notes.json'], {}, {'text': 'notes.json'}, {}, ["text='notes.json'", 'name=None']),
    (['--name', 'alpha', 'notes.yaml'], {}, {'text': 'notes.json'}, {}, ["text='notes.yaml'", "name='alpha'"]),
    (['report.json'], {}, {'text': 'notes.json'}, {}, ["text='report.json'", 'name=None']),
    (['report.json'], {}, {}, {}, ["text='report.json'", 'name=None']),
    (['report.yaml', '--name', 'alpha'], {}, {}, {'text': 'notes.json', 'name': 'alpha'}, ["text='report.yaml'", "name='alpha'"]),
    (['report.yaml', '--name', 'alpha'], {}, {}, {'text': 'report.json'}, ["text='report.yaml'", "name='alpha'"]),
    (['notes.json'], {}, {}, {'name': 'alpha'}, ["text='notes.json'", "name='alpha'"]),
    (['notes.json', '--name', 'alpha'], {}, {'name': 'alpha'}, {'text': 'notes.json'}, ["text='notes.json'", "name='alpha'"]),
    (['report.json'], {}, {'name': 'alpha'}, {'text': 'notes.yaml', 'name': 'alpha'}, ["text='report.json'", "name='alpha'"]),
    (['report.yaml', '--name', 'alpha'], {}, {}, {}, ["text='report.yaml'", "name='alpha'"]),
    (['notes.yaml'], {}, {'text': 'notes.yaml'}, {'name': 'alpha'}, ["text='notes.yaml'", "name='alpha'"]),
    (['notes.yaml'], {}, {'name': 'alpha'}, {}, ["text='notes.yaml'", "name='alpha'"]),
    (['--name', 'alpha', 'notes.json'], {}, {'name': 'alpha'}, {'text': 'notes.json'}, ["text='notes.json'", "name='alpha'"]),
    (['notes.json'], {}, {}, {}, ["text='notes.json'", 'name=None']),
    (['notes.yaml'], {}, {}, {'name': 'alpha'}, ["text='notes.yaml'", "name='alpha'"]),
    (['--name', 'alpha', 'notes.json'], {}, {'name': 'alpha'}, {'text': 'notes.yaml'}, ["text='notes.json'", "name='alpha'"]),
    (['--name', 'alpha', 'report.yaml'], {}, {}, {'name': 'alpha'}, ["text='report.yaml'", "name='alpha'"]),
    (['notes.yaml'], {}, {'name': 'alpha'}, {'name': 'alpha'}, ["text='notes.yaml'", "name='alpha'"]),
    (['--name', 'alpha', 'report.yaml'], {}, {'name': 'alpha', 'text': 'notes.json'}, {}, ["text='report.yaml'", "name='alpha'"]),
    (['--name', 'alpha', 'notes.json'], {}, {'name': 'alpha'}, {}, ["text='notes.json'", "name='alpha'"]),
    (['notes.json', '--name', 'alpha'], {}, {'text': 'notes.json'}, {}, ["text='notes.json'", "name='alpha'"]),
    (['--name', 'alpha', 'report.yaml'], {}, {'name': 'alpha'}, {}, ["text='report.yaml'", "name='alpha'"]),
    (['notes.json', '--name', 'alpha'], {}, {}, {'name': 'alpha'}, ["text='notes.json'", "name='alpha'"]),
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
