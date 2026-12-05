"""Feature tests for conflicts-with, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ('APP_JSON', 'APP_YAML', 'APP_OUTPUT')


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.option('--json', 'json_', is_flag=True, envvar='APP_JSON', **_default(defaults, 'json_', None), **({} if plain else {'conflicts_with': ['yaml']}))
    @click.option('--yaml', is_flag=True, envvar='APP_YAML', **_default(defaults, 'yaml', None))
    @click.option('-o', '--output', envvar='APP_OUTPUT', **_default(defaults, 'output', None), **({} if plain else {'conflicts_with': ['yaml']}))
    def cli(json_, yaml, output):
        click.echo(f"json_={json_!r}")
        click.echo(f"yaml={yaml!r}")
        click.echo(f"output={output!r}")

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
    assert not any(out.startswith(('json_=', 'yaml=', 'output=')) for out in result.output.splitlines())


@rule('json_src', 'single-source', 'c001')
@rule('json_vs_yaml', 'alone', 'c001')
def test_json_src_cli_only_c001():
    result = invoke(['--json'])
    expect_ok(result, ['json_=True', 'yaml=False', 'output=None'])


@rule('json_src', 'single-source', 'c002')
def test_json_src_env_only_c002():
    result = invoke([], env={'APP_JSON': '0'})
    expect_ok(result, ['json_=False', 'yaml=False', 'output=None'])


@rule('json_src', 'single-source', 'c003')
def test_json_src_config_only_c003():
    result = invoke([], default_map={'json_': True})
    expect_ok(result, ['json_=True', 'yaml=False', 'output=None'])


@rule('json_src', 'single-source', 'c004')
@rule('yaml_src', 'single-source', 'c004')
def test_json_src_default_only_c004():
    result = invoke([])
    expect_ok(result, ['json_=False', 'yaml=False', 'output=None'])


@rule('json_src', 'source-pair', 'c005')
def test_json_src_cli_and_env_c005():
    result = invoke(['--json'], env={'APP_JSON': '0'})
    expect_ok(result, ['json_=True', 'yaml=False', 'output=None'])


@rule('json_src', 'source-pair', 'c006')
def test_json_src_cli_and_config_c006():
    result = invoke(['--json'], default_map={'json_': True})
    expect_ok(result, ['json_=True', 'yaml=False', 'output=None'])


@rule('json_src', 'source-pair', 'c007')
def test_json_src_env_and_config_c007():
    result = invoke([], env={'APP_JSON': '0'}, default_map={'json_': True})
    expect_ok(result, ['json_=False', 'yaml=False', 'output=None'])


@rule('yaml_src', 'single-source', 'c008')
@rule('json_vs_yaml', 'alone', 'c008')
@rule('yaml_vs_output', 'alone', 'c008')
def test_yaml_src_cli_only_c008():
    result = invoke(['--yaml'])
    expect_ok(result, ['json_=False', 'yaml=True', 'output=None'])


@rule('yaml_src', 'single-source', 'c009')
def test_yaml_src_env_only_c009():
    result = invoke([], env={'APP_YAML': '0'})
    expect_ok(result, ['json_=False', 'yaml=False', 'output=None'])


@rule('yaml_src', 'single-source', 'c010')
def test_yaml_src_config_only_c010():
    result = invoke([], default_map={'yaml': True})
    expect_ok(result, ['json_=False', 'yaml=True', 'output=None'])


@rule('yaml_src', 'source-pair', 'c011')
def test_yaml_src_cli_and_env_c011():
    result = invoke(['--yaml'], env={'APP_YAML': '0'})
    expect_ok(result, ['json_=False', 'yaml=True', 'output=None'])


@rule('yaml_src', 'source-pair', 'c012')
def test_yaml_src_cli_and_config_c012():
    result = invoke(['--yaml'], default_map={'yaml': True})
    expect_ok(result, ['json_=False', 'yaml=True', 'output=None'])


@rule('yaml_src', 'source-pair', 'c013')
def test_yaml_src_env_and_config_c013():
    result = invoke([], env={'APP_YAML': '0'}, default_map={'yaml': True})
    expect_ok(result, ['json_=False', 'yaml=False', 'output=None'])


@rule('out_src', 'single-source', 'c014')
@rule('yaml_vs_output', 'alone', 'c014')
def test_out_src_cli_only_c014():
    result = invoke(['--output', 'alpha'])
    expect_ok(result, ['json_=False', 'yaml=False', "output='alpha'"])


@rule('out_src', 'single-source', 'c015')
def test_out_src_env_only_c015():
    result = invoke([], env={'APP_OUTPUT': 'beta'})
    expect_ok(result, ['json_=False', 'yaml=False', "output='beta'"])


@rule('out_src', 'single-source', 'c016')
def test_out_src_config_only_c016():
    result = invoke([], default_map={'output': 'gamma'})
    expect_ok(result, ['json_=False', 'yaml=False', "output='gamma'"])


@rule('out_src', 'single-source', 'c017')
def test_out_src_default_only_c017():
    result = invoke([], defaults={'output': 'delta'})
    expect_ok(result, ['json_=False', 'yaml=False', "output='delta'"])


@rule('out_src', 'source-pair', 'c018')
def test_out_src_cli_and_env_c018():
    result = invoke(['--output', 'alpha'], env={'APP_OUTPUT': 'beta'})
    expect_ok(result, ['json_=False', 'yaml=False', "output='alpha'"])


@rule('out_src', 'source-pair', 'c019')
def test_out_src_cli_and_config_c019():
    result = invoke(['--output', 'alpha'], default_map={'output': 'gamma'})
    expect_ok(result, ['json_=False', 'yaml=False', "output='alpha'"])


@rule('out_src', 'source-pair', 'c020')
def test_out_src_cli_and_default_c020():
    result = invoke(['--output', 'alpha'], defaults={'output': 'delta'})
    expect_ok(result, ['json_=False', 'yaml=False', "output='alpha'"])


@rule('out_src', 'source-pair', 'c021')
def test_out_src_env_and_config_c021():
    result = invoke([], env={'APP_OUTPUT': 'beta'}, default_map={'output': 'gamma'})
    expect_ok(result, ['json_=False', 'yaml=False', "output='beta'"])


@rule('out_src', 'source-pair', 'c022')
def test_out_src_env_and_default_c022():
    result = invoke([], env={'APP_OUTPUT': 'beta'}, defaults={'output': 'delta'})
    expect_ok(result, ['json_=False', 'yaml=False', "output='beta'"])


@rule('out_src', 'source-pair', 'c023')
def test_out_src_config_and_default_c023():
    result = invoke([], default_map={'output': 'gamma'}, defaults={'output': 'delta'})
    expect_ok(result, ['json_=False', 'yaml=False', "output='gamma'"])


@rule('json_vs_yaml', 'pair', 'c024')
def test_json_vs_yaml_json_then_yaml_c024():
    result = invoke(['--json', '--yaml'])
    expect_error(result, "Error: Option '--json' cannot be used together with option '--yaml'.")


@rule('json_vs_yaml', 'pair', 'c025')
def test_json_vs_yaml_yaml_then_json_c025():
    result = invoke(['--yaml', '--json'])
    expect_error(result, "Error: Option '--json' cannot be used together with option '--yaml'.")


@rule('json_vs_yaml', 'pair-source', 'c026')
def test_json_vs_yaml_json_cli_yaml_env_c026():
    result = invoke(['--json'], env={'APP_YAML': '1'})
    expect_error(result, "Error: Option '--json' cannot be used together with option '--yaml'.")


@rule('json_vs_yaml', 'pair-source', 'c027')
def test_json_vs_yaml_json_cli_yaml_env_false_c027():
    result = invoke(['--json'], env={'APP_YAML': '0'})
    expect_error(result, "Error: Option '--json' cannot be used together with option '--yaml'.")


@rule('json_vs_yaml', 'pair-source', 'c028')
def test_json_vs_yaml_json_env_yaml_cli_c028():
    result = invoke(['--yaml'], env={'APP_JSON': '1'})
    expect_error(result, "Error: Option '--json' cannot be used together with option '--yaml'.")


@rule('json_vs_yaml', 'pair-source', 'c029')
def test_json_vs_yaml_json_env_yaml_env_c029():
    result = invoke([], env={'APP_JSON': '1', 'APP_YAML': '1'})
    expect_error(result, "Error: Option '--json' cannot be used together with option '--yaml'.")


@rule('json_vs_yaml', 'pair-source', 'c030')
def test_json_vs_yaml_json_env_yaml_env_false_c030():
    result = invoke([], env={'APP_JSON': '1', 'APP_YAML': '0'})
    expect_error(result, "Error: Option '--json' cannot be used together with option '--yaml'.")


@rule('json_vs_yaml', 'pair-source', 'c031')
def test_json_vs_yaml_json_env_false_yaml_cli_c031():
    result = invoke(['--yaml'], env={'APP_JSON': '0'})
    expect_error(result, "Error: Option '--json' cannot be used together with option '--yaml'.")


@rule('json_vs_yaml', 'pair-source', 'c032')
def test_json_vs_yaml_json_env_false_yaml_env_c032():
    result = invoke([], env={'APP_JSON': '0', 'APP_YAML': '1'})
    expect_error(result, "Error: Option '--json' cannot be used together with option '--yaml'.")


@rule('json_vs_yaml', 'pair-source', 'c033')
def test_json_vs_yaml_json_env_false_yaml_env_false_c033():
    result = invoke([], env={'APP_JSON': '0', 'APP_YAML': '0'})
    expect_error(result, "Error: Option '--json' cannot be used together with option '--yaml'.")


@rule('json_vs_yaml', 'non-explicit', 'c034')
def test_json_vs_yaml_json_config_yaml_cli_c034():
    result = invoke(['--yaml'], default_map={'json_': True})
    expect_ok(result, ['json_=True', 'yaml=True', 'output=None'])


@rule('json_vs_yaml', 'non-explicit', 'c035')
def test_json_vs_yaml_json_default_yaml_cli_c035():
    result = invoke(['--yaml'], defaults={'json_': True})
    expect_ok(result, ['json_=True', 'yaml=True', 'output=None'])


@rule('json_vs_yaml', 'non-explicit', 'c036')
def test_json_vs_yaml_json_cli_yaml_config_c036():
    result = invoke(['--json'], default_map={'yaml': True})
    expect_ok(result, ['json_=True', 'yaml=True', 'output=None'])


@rule('json_vs_yaml', 'non-explicit', 'c037')
def test_json_vs_yaml_json_cli_yaml_default_c037():
    result = invoke(['--json'], defaults={'yaml': True})
    expect_ok(result, ['json_=True', 'yaml=True', 'output=None'])


@rule('yaml_vs_output', 'pair', 'c038')
def test_yaml_vs_output_output_then_yaml_c038():
    result = invoke(['--output', 'alpha', '--yaml'])
    expect_error(result, "Error: Option '--yaml' cannot be used together with option '-o' / '--output'.")


@rule('yaml_vs_output', 'pair', 'c039')
def test_yaml_vs_output_yaml_then_output_c039():
    result = invoke(['--yaml', '--output', 'alpha'])
    expect_error(result, "Error: Option '--yaml' cannot be used together with option '-o' / '--output'.")


@rule('yaml_vs_output', 'pair-source', 'c040')
def test_yaml_vs_output_output_cli_yaml_env_c040():
    result = invoke(['--output', 'alpha'], env={'APP_YAML': '1'})
    expect_error(result, "Error: Option '--yaml' cannot be used together with option '-o' / '--output'.")


@rule('yaml_vs_output', 'pair-source', 'c041')
def test_yaml_vs_output_output_cli_yaml_env_false_c041():
    result = invoke(['--output', 'alpha'], env={'APP_YAML': '0'})
    expect_error(result, "Error: Option '--yaml' cannot be used together with option '-o' / '--output'.")


@rule('yaml_vs_output', 'pair-source', 'c042')
def test_yaml_vs_output_output_env_yaml_cli_c042():
    result = invoke(['--yaml'], env={'APP_OUTPUT': 'alpha'})
    expect_error(result, "Error: Option '--yaml' cannot be used together with option '-o' / '--output'.")


@rule('yaml_vs_output', 'pair-source', 'c043')
def test_yaml_vs_output_output_env_yaml_env_c043():
    result = invoke([], env={'APP_OUTPUT': 'alpha', 'APP_YAML': '1'})
    expect_error(result, "Error: Option '--yaml' cannot be used together with option '-o' / '--output'.")


@rule('yaml_vs_output', 'pair-source', 'c044')
def test_yaml_vs_output_output_env_yaml_env_false_c044():
    result = invoke([], env={'APP_OUTPUT': 'alpha', 'APP_YAML': '0'})
    expect_error(result, "Error: Option '--yaml' cannot be used together with option '-o' / '--output'.")


@rule('yaml_vs_output', 'non-explicit', 'c045')
def test_yaml_vs_output_output_config_yaml_cli_c045():
    result = invoke(['--yaml'], default_map={'output': 'alpha'})
    expect_ok(result, ['json_=False', 'yaml=True', "output='alpha'"])


@rule('yaml_vs_output', 'non-explicit', 'c046')
def test_yaml_vs_output_output_default_yaml_cli_c046():
    result = invoke(['--yaml'], defaults={'output': 'alpha'})
    expect_ok(result, ['json_=False', 'yaml=True', "output='alpha'"])


@rule('yaml_vs_output', 'non-explicit', 'c047')
def test_yaml_vs_output_output_cli_yaml_config_c047():
    result = invoke(['--output', 'alpha'], default_map={'yaml': True})
    expect_ok(result, ['json_=False', 'yaml=True', "output='alpha'"])


@rule('yaml_vs_output', 'non-explicit', 'c048')
def test_yaml_vs_output_output_cli_yaml_default_c048():
    result = invoke(['--output', 'alpha'], defaults={'yaml': True})
    expect_ok(result, ['json_=False', 'yaml=True', "output='alpha'"])


@rule('json_vs_yaml', 'guard', 'c049')
def test_guard_json_vs_yaml_without_keyword_json_then_yaml_c049():
    result = invoke(['--json', '--yaml'], plain=True)
    expect_ok(result, ['json_=True', 'yaml=True', 'output=None'])


@rule('json_vs_yaml', 'guard', 'c050')
def test_guard_json_vs_yaml_without_keyword_yaml_then_json_c050():
    result = invoke(['--yaml', '--json'], plain=True)
    expect_ok(result, ['json_=True', 'yaml=True', 'output=None'])


@rule('json_vs_yaml', 'guard', 'c051')
def test_guard_json_vs_yaml_without_keyword_json_cli_yaml_env_c051():
    result = invoke(['--json'], env={'APP_YAML': '1'}, plain=True)
    expect_ok(result, ['json_=True', 'yaml=True', 'output=None'])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {'APP_YAML': '1'}, {}, {'json_': False}, ['json_=False', 'yaml=True', 'output=None']),
    ([], {'APP_JSON': 'true'}, {}, {'yaml': False, 'output': 'delta'}, ['json_=True', 'yaml=False', "output='delta'"]),
    (['--json', '--output', 'alpha'], {'APP_YAML': 'no'}, {'json_': True, 'yaml': False}, {'yaml': True}, "Error: Option '--json' cannot be used together with option '--yaml'."),
    (['--json', '--output', 'delta', '--yaml'], {}, {'output': 'beta'}, {'yaml': True}, "Error: Option '--json' cannot be used together with option '--yaml'."),
    (['--yaml'], {'APP_JSON': 'true'}, {'output': 'delta'}, {'yaml': True}, "Error: Option '--json' cannot be used together with option '--yaml'."),
    (['--output', 'gamma', '--json'], {'APP_JSON': 'no'}, {}, {'json_': True}, ['json_=True', 'yaml=False', "output='gamma'"]),
    ([], {}, {'yaml': True}, {'json_': False}, ['json_=False', 'yaml=True', 'output=None']),
    ([], {'APP_YAML': 'no'}, {}, {'yaml': False}, ['json_=False', 'yaml=False', 'output=None']),
    (['--json', '--yaml'], {}, {'yaml': True}, {}, "Error: Option '--json' cannot be used together with option '--yaml'."),
    (['--yaml', '--output', 'alpha'], {'APP_YAML': 'true'}, {'output': 'gamma', 'json_': True}, {}, "Error: Option '--yaml' cannot be used together with option '-o' / '--output'."),
    (['--json'], {'APP_YAML': 'true'}, {'yaml': True}, {'json_': True, 'yaml': False}, "Error: Option '--json' cannot be used together with option '--yaml'."),
    (['--yaml'], {}, {'yaml': True}, {'yaml': True}, ['json_=False', 'yaml=True', 'output=None']),
    (['--json', '--output', 'delta'], {}, {}, {}, ['json_=True', 'yaml=False', "output='delta'"]),
    (['--output', 'delta'], {}, {'yaml': False}, {'yaml': False}, ['json_=False', 'yaml=False', "output='delta'"]),
    ([], {'APP_OUTPUT': 'gamma'}, {'json_': False}, {}, ['json_=False', 'yaml=False', "output='gamma'"]),
    (['--json', '--yaml'], {}, {}, {}, "Error: Option '--json' cannot be used together with option '--yaml'."),
    (['--json'], {}, {}, {}, ['json_=True', 'yaml=False', 'output=None']),
    (['--yaml'], {'APP_OUTPUT': 'gamma'}, {}, {'output': 'alpha'}, "Error: Option '--yaml' cannot be used together with option '-o' / '--output'."),
    (['--yaml', '--json'], {}, {}, {'output': 'beta'}, "Error: Option '--json' cannot be used together with option '--yaml'."),
    (['--output', 'delta'], {'APP_JSON': '1'}, {}, {'json_': False}, ['json_=True', 'yaml=False', "output='delta'"]),
    (['--output', 'alpha', '--yaml'], {'APP_OUTPUT': 'gamma', 'APP_YAML': '1'}, {'yaml': True}, {'output': 'gamma', 'yaml': False}, "Error: Option '--yaml' cannot be used together with option '-o' / '--output'."),
    (['--output', 'beta'], {'APP_OUTPUT': 'alpha'}, {'yaml': True, 'json_': False}, {}, ['json_=False', 'yaml=True', "output='beta'"]),
    (['--yaml', '--output', 'alpha'], {}, {}, {'json_': True}, "Error: Option '--yaml' cannot be used together with option '-o' / '--output'."),
    (['--json', '--yaml', '--output', 'alpha'], {}, {'json_': False, 'output': 'beta'}, {}, "Error: Option '--json' cannot be used together with option '--yaml'."),
    (['--yaml'], {'APP_OUTPUT': 'beta'}, {'output': 'delta'}, {'yaml': True, 'output': 'alpha'}, "Error: Option '--yaml' cannot be used together with option '-o' / '--output'."),
    ([], {}, {}, {'output': 'delta'}, ['json_=False', 'yaml=False', "output='delta'"]),
    (['--yaml', '--json'], {}, {'json_': False}, {'yaml': False, 'output': 'beta'}, "Error: Option '--json' cannot be used together with option '--yaml'."),
    (['--yaml', '--json'], {'APP_OUTPUT': 'gamma', 'APP_JSON': '0'}, {}, {'json_': True}, "Error: Option '--json' cannot be used together with option '--yaml'."),
    (['--output', 'delta', '--yaml', '--json'], {'APP_OUTPUT': 'beta'}, {'output': 'delta'}, {}, "Error: Option '--json' cannot be used together with option '--yaml'."),
    (['--json'], {}, {'json_': True, 'output': 'beta'}, {}, ['json_=True', 'yaml=False', "output='beta'"]),
    (['--json'], {}, {'output': 'gamma', 'yaml': False}, {}, ['json_=True', 'yaml=False', "output='gamma'"]),
    (['--json', '--yaml'], {'APP_YAML': 'true'}, {'yaml': False}, {'output': 'delta'}, "Error: Option '--json' cannot be used together with option '--yaml'."),
    ([], {}, {'json_': True}, {'output': 'alpha'}, ['json_=True', 'yaml=False', "output='alpha'"]),
    (['--output', 'gamma'], {}, {}, {'json_': True}, ['json_=True', 'yaml=False', "output='gamma'"]),
    ([], {'APP_OUTPUT': 'delta'}, {}, {'output': 'beta', 'json_': False}, ['json_=False', 'yaml=False', "output='delta'"]),
    ([], {'APP_OUTPUT': 'gamma'}, {}, {'yaml': False}, ['json_=False', 'yaml=False', "output='gamma'"]),
    (['--json', '--output', 'gamma'], {'APP_YAML': '1'}, {'yaml': True}, {'yaml': True}, "Error: Option '--json' cannot be used together with option '--yaml'."),
    ([], {'APP_JSON': '0'}, {}, {'yaml': False}, ['json_=False', 'yaml=False', 'output=None']),
    (['--yaml'], {'APP_JSON': 'true'}, {'json_': True}, {'json_': True}, "Error: Option '--json' cannot be used together with option '--yaml'."),
    (['--output', 'alpha', '--json'], {}, {'yaml': True}, {'yaml': True}, ['json_=True', 'yaml=True', "output='alpha'"]),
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
