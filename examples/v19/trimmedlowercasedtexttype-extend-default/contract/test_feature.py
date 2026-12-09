"""Feature tests for trimmedlowercasedtexttype-extend-default, generated from its IR by RepoForge (Phase 0).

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
    @click.option('--text', type=click.TrimmedLowercasedTextType(), multiple=True, envvar='APP_TEXT', **_default(defaults, 'text', ('alpha', 'beta')), **({} if plain else {'extend_default': True}))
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
@rule('text_default_extend', 'extend-one', 'c001')
@rule('text_default_extend', 'extend-dup', 'c001')
def test_text_src_cli_only_c001():
    result = invoke(['--text', 'alpha'])
    expect_ok(result, ["text=('alpha', 'beta', 'alpha')", 'name=None'])


@rule('text_src', 'single-source', 'c002')
def test_text_src_env_only_c002():
    result = invoke([], env={'APP_TEXT': 'beta'})
    expect_ok(result, ["text=('alpha', 'beta', 'beta')", 'name=None'])


@rule('text_src', 'single-source', 'c003')
@rule('text_default_extend', 'extend-config', 'c003')
def test_text_src_config_only_c003():
    result = invoke([], default_map={'text': ('gamma',)})
    expect_ok(result, ["text=('alpha', 'beta', 'gamma')", 'name=None'])


@rule('text_src', 'source-pair', 'c004')
def test_text_src_cli_and_env_c004():
    result = invoke(['--text', 'alpha'], env={'APP_TEXT': 'beta'})
    expect_ok(result, ["text=('alpha', 'beta', 'alpha')", 'name=None'])


@rule('text_src', 'source-pair', 'c005')
def test_text_src_cli_and_config_c005():
    result = invoke(['--text', 'alpha'], default_map={'text': ('gamma',)})
    expect_ok(result, ["text=('alpha', 'beta', 'alpha')", 'name=None'])


@rule('text_src', 'source-pair', 'c006')
def test_text_src_cli_and_default_c006():
    result = invoke(['--text', 'alpha'], defaults={'text': ('delta',)})
    expect_ok(result, ["text=('delta', 'alpha')", 'name=None'])


@rule('text_src', 'source-pair', 'c007')
def test_text_src_env_and_config_c007():
    result = invoke([], env={'APP_TEXT': 'beta'}, default_map={'text': ('gamma',)})
    expect_ok(result, ["text=('alpha', 'beta', 'beta')", 'name=None'])


@rule('text_src', 'source-pair', 'c008')
def test_text_src_env_and_default_c008():
    result = invoke([], env={'APP_TEXT': 'beta'}, defaults={'text': ('delta',)})
    expect_ok(result, ["text=('delta', 'beta')", 'name=None'])


@rule('text_src', 'source-pair', 'c009')
def test_text_src_config_and_default_c009():
    result = invoke([], default_map={'text': ('gamma',)}, defaults={'text': ('delta',)})
    expect_ok(result, ["text=('delta', 'gamma')", 'name=None'])


@rule('name_src', 'single-source', 'c010')
def test_name_src_cli_only_c010():
    result = invoke(['--name', 'alpha'])
    expect_ok(result, ["text=('alpha', 'beta')", "name='alpha'"])


@rule('name_src', 'single-source', 'c011')
def test_name_src_config_only_c011():
    result = invoke([], default_map={'name': 'beta'})
    expect_ok(result, ["text=('alpha', 'beta')", "name='beta'"])


@rule('name_src', 'single-source', 'c012')
def test_name_src_default_only_c012():
    result = invoke([], defaults={'name': 'gamma'})
    expect_ok(result, ["text=('alpha', 'beta')", "name='gamma'"])


@rule('name_src', 'source-pair', 'c013')
def test_name_src_cli_and_config_c013():
    result = invoke(['--name', 'alpha'], default_map={'name': 'beta'})
    expect_ok(result, ["text=('alpha', 'beta')", "name='alpha'"])


@rule('name_src', 'source-pair', 'c014')
def test_name_src_cli_and_default_c014():
    result = invoke(['--name', 'alpha'], defaults={'name': 'gamma'})
    expect_ok(result, ["text=('alpha', 'beta')", "name='alpha'"])


@rule('name_src', 'source-pair', 'c015')
def test_name_src_config_and_default_c015():
    result = invoke([], default_map={'name': 'beta'}, defaults={'name': 'gamma'})
    expect_ok(result, ["text=('alpha', 'beta')", "name='beta'"])


@rule('text_strip', 'padded', 'c016')
def test_text_strip_padded_c016():
    result = invoke(['--text', '  padded  '])
    expect_ok(result, ["text=('alpha', 'beta', 'padded')", 'name=None'])


@rule('text_lower', 'mixed-case', 'c017')
def test_text_lower_mixed_case_c017():
    result = invoke(['--text', 'MiXeD'])
    expect_ok(result, ["text=('alpha', 'beta', 'mixed')", 'name=None'])


@rule('text_default_extend', 'extend-none', 'c018')
def test_text_default_extend_nothing_given_c018():
    result = invoke([])
    expect_ok(result, ["text=('alpha', 'beta')", 'name=None'])


@rule('text_default_extend', 'extend-many', 'c019')
def test_text_default_extend_three_given_c019():
    result = invoke(['--text', 'alpha', '--text', 'beta', '--text', 'gamma'])
    expect_ok(result, ["text=('alpha', 'beta', 'alpha', 'beta', 'gamma')", 'name=None'])


@rule('text_default_extend', 'extend-env', 'c020')
def test_text_default_extend_given_from_env_c020():
    result = invoke([], env={'APP_TEXT': "['beta', 'alpha']"})
    expect_ok(result, ['text=(\'alpha\', \'beta\', "[\'beta\',", "\'alpha\']")', 'name=None'])


@rule('text_default_extend', 'extend-override', 'c021')
def test_text_default_extend_default_override_and_given_c021():
    result = invoke(['--text', 'alpha'], defaults={'text': ('beta',)})
    expect_ok(result, ["text=('beta', 'alpha')", 'name=None'])


@rule('text_strip', 'guard', 'c022')
def test_guard_text_strip_without_keyword_padded_c022():
    result = invoke(['--text', '  padded  '], plain=True)
    expect_ok(result, ["text=('padded',)", 'name=None'])


@rule('text_lower', 'guard', 'c023')
def test_guard_text_lower_without_keyword_mixed_case_c023():
    result = invoke(['--text', 'MiXeD'], plain=True)
    expect_ok(result, ["text=('mixed',)", 'name=None'])


@rule('text_default_extend', 'guard', 'c024')
def test_guard_text_default_extend_without_keyword_one_given_c024():
    result = invoke(['--text', 'alpha'], plain=True)
    expect_ok(result, ["text=('alpha',)", 'name=None'])


@rule('text_default_extend', 'guard', 'c025')
def test_guard_text_default_extend_without_keyword_given_from_env_c025():
    result = invoke([], env={'APP_TEXT': "['beta', 'alpha']"}, plain=True)
    expect_ok(result, ['text=("[\'beta\',", "\'alpha\']")', 'name=None'])


@rule('text_strip', 'boundary', 'x001')
def test_text_strip_extra_1_x001():
    result = invoke(['--text', '\tbeta '])
    expect_ok(result, ["text=('alpha', 'beta', 'beta')", 'name=None'])


@rule('text_strip', 'boundary', 'x002')
def test_text_strip_extra_2_x002():
    result = invoke(['--text', ' gamma'])
    expect_ok(result, ["text=('alpha', 'beta', 'gamma')", 'name=None'])


@rule('text_strip', 'boundary', 'x003')
def test_text_strip_extra_3_x003():
    result = invoke(['--text', 'delta '])
    expect_ok(result, ["text=('alpha', 'beta', 'delta')", 'name=None'])


@rule('text_lower', 'boundary', 'x004')
def test_text_lower_extra_4_x004():
    result = invoke(['--text', 'ALPHA'])
    expect_ok(result, ["text=('alpha', 'beta', 'alpha')", 'name=None'])


@rule('text_lower', 'boundary', 'x005')
def test_text_lower_extra_5_x005():
    result = invoke([], env={'APP_TEXT': 'ALPHA'})
    expect_ok(result, ["text=('alpha', 'beta', 'alpha')", 'name=None'])


@rule('text_lower', 'boundary', 'x006')
def test_text_lower_extra_6_x006():
    result = invoke([], env={'APP_TEXT': 'MiXeD'})
    expect_ok(result, ["text=('alpha', 'beta', 'mixed')", 'name=None'])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {'APP_TEXT': 'delta'}, {'text': ('alpha', 'gamma')}, {}, ["text=('alpha', 'beta', 'delta')", 'name=None']),
    (['--name', 'gamma', '--text', 'gamma', '--text', 'beta'], {}, {}, {'name': 'alpha'}, ["text=('alpha', 'beta', 'gamma', 'beta')", "name='gamma'"]),
    (['--text', 'delta'], {'APP_TEXT': 'delta beta'}, {}, {'text': ('beta', 'gamma', 'delta')}, ["text=('beta', 'gamma', 'delta', 'delta')", 'name=None']),
    (['--text', 'delta', '--text', 'beta', '--text', 'gamma', '--name', 'gamma'], {}, {'name': 'alpha'}, {}, ["text=('alpha', 'beta', 'delta', 'beta', 'gamma')", "name='gamma'"]),
    ([], {}, {'name': 'delta'}, {}, ["text=('alpha', 'beta')", "name='delta'"]),
    (['--name', 'alpha'], {}, {'text': ('beta', 'beta', 'delta')}, {'name': 'beta'}, ["text=('alpha', 'beta', 'beta', 'beta', 'delta')", "name='alpha'"]),
    ([], {}, {'text': ('delta', 'delta', 'alpha')}, {'name': 'gamma'}, ["text=('alpha', 'beta', 'delta', 'delta', 'alpha')", "name='gamma'"]),
    (['--name', 'alpha'], {}, {}, {}, ["text=('alpha', 'beta')", "name='alpha'"]),
    ([], {}, {}, {}, ["text=('alpha', 'beta')", 'name=None']),
    ([], {}, {'text': ('delta', 'beta', 'delta')}, {'text': ('gamma', 'gamma'), 'name': 'gamma'}, ["text=('gamma', 'gamma', 'delta', 'beta', 'delta')", "name='gamma'"]),
    (['--name', 'gamma'], {}, {'name': 'beta'}, {}, ["text=('alpha', 'beta')", "name='gamma'"]),
    (['--text', 'delta', '--text', 'gamma'], {}, {'text': ('alpha', 'gamma', 'gamma'), 'name': 'beta'}, {}, ["text=('alpha', 'beta', 'delta', 'gamma')", "name='beta'"]),
    ([], {}, {'text': ('delta', 'beta', 'delta'), 'name': 'beta'}, {}, ["text=('alpha', 'beta', 'delta', 'beta', 'delta')", "name='beta'"]),
    (['--text', 'gamma', '--text', 'alpha', '--name', 'beta'], {}, {}, {}, ["text=('alpha', 'beta', 'gamma', 'alpha')", "name='beta'"]),
    (['--name', 'alpha', '--text', 'gamma', '--text', 'alpha', '--text', 'gamma'], {'APP_TEXT': 'delta gamma'}, {'name': 'beta', 'text': ('alpha',)}, {'name': 'beta'}, ["text=('alpha', 'beta', 'gamma', 'alpha', 'gamma')", "name='alpha'"]),
    (['--text', 'delta', '--text', 'beta'], {}, {}, {'name': 'delta'}, ["text=('alpha', 'beta', 'delta', 'beta')", "name='delta'"]),
    (['--name', 'delta'], {}, {}, {'name': 'gamma'}, ["text=('alpha', 'beta')", "name='delta'"]),
    (['--name', 'delta'], {}, {}, {'text': ('delta', 'beta', 'beta')}, ["text=('delta', 'beta', 'beta')", "name='delta'"]),
    (['--text', 'delta', '--text', 'alpha', '--text', 'alpha'], {}, {'text': ('delta', 'gamma', 'delta')}, {}, ["text=('alpha', 'beta', 'delta', 'alpha', 'alpha')", 'name=None']),
    (['--text', 'gamma', '--text', 'beta'], {'APP_TEXT': 'delta'}, {'name': 'alpha'}, {}, ["text=('alpha', 'beta', 'gamma', 'beta')", "name='alpha'"]),
    ([], {'APP_TEXT': 'gamma alpha'}, {}, {'name': 'delta'}, ["text=('alpha', 'beta', 'gamma', 'alpha')", "name='delta'"]),
    (['--text', 'beta', '--text', 'alpha', '--name', 'beta'], {}, {}, {}, ["text=('alpha', 'beta', 'beta', 'alpha')", "name='beta'"]),
    ([], {'APP_TEXT': 'alpha gamma gamma'}, {'text': ('beta', 'gamma')}, {'text': ('beta', 'gamma', 'delta')}, ["text=('beta', 'gamma', 'delta', 'alpha', 'gamma', 'gamma')", 'name=None']),
    (['--text', 'alpha', '--text', 'alpha', '--text', 'gamma'], {}, {}, {}, ["text=('alpha', 'beta', 'alpha', 'alpha', 'gamma')", 'name=None']),
    (['--text', 'alpha'], {'APP_TEXT': 'beta'}, {}, {'name': 'beta'}, ["text=('alpha', 'beta', 'alpha')", "name='beta'"]),
    ([], {}, {'name': 'delta', 'text': ('gamma', 'delta', 'alpha')}, {}, ["text=('alpha', 'beta', 'gamma', 'delta', 'alpha')", "name='delta'"]),
    (['--text', 'delta'], {}, {}, {'name': 'alpha'}, ["text=('alpha', 'beta', 'delta')", "name='alpha'"]),
    (['--text', 'delta', '--name', 'gamma'], {}, {'name': 'gamma'}, {}, ["text=('alpha', 'beta', 'delta')", "name='gamma'"]),
    (['--text', 'alpha', '--text', 'gamma', '--text', 'delta'], {}, {'name': 'beta'}, {'text': ('delta',)}, ["text=('delta', 'alpha', 'gamma', 'delta')", "name='beta'"]),
    ([], {'APP_TEXT': 'alpha gamma delta'}, {'name': 'beta'}, {}, ["text=('alpha', 'beta', 'alpha', 'gamma', 'delta')", "name='beta'"]),
    (['--text', 'delta', '--name', 'alpha'], {}, {}, {}, ["text=('alpha', 'beta', 'delta')", "name='alpha'"]),
    (['--name', 'gamma', '--text', 'alpha', '--text', 'delta', '--text', 'gamma'], {'APP_TEXT': 'beta'}, {}, {}, ["text=('alpha', 'beta', 'alpha', 'delta', 'gamma')", "name='gamma'"]),
    (['--name', 'beta', '--text', 'delta', '--text', 'delta', '--text', 'alpha'], {}, {'name': 'gamma'}, {'text': ('gamma', 'delta', 'delta')}, ["text=('gamma', 'delta', 'delta', 'delta', 'delta', 'alpha')", "name='beta'"]),
    ([], {}, {'text': ('beta', 'beta')}, {}, ["text=('alpha', 'beta', 'beta', 'beta')", 'name=None']),
    (['--text', 'alpha', '--text', 'gamma'], {}, {}, {}, ["text=('alpha', 'beta', 'alpha', 'gamma')", 'name=None']),
    (['--text', 'alpha'], {}, {'text': ('beta', 'gamma')}, {}, ["text=('alpha', 'beta', 'alpha')", 'name=None']),
    (['--name', 'alpha'], {'APP_TEXT': 'gamma delta gamma'}, {}, {'text': ('alpha',)}, ["text=('alpha', 'gamma', 'delta', 'gamma')", "name='alpha'"]),
    (['--name', 'beta'], {}, {}, {'text': ('alpha', 'gamma')}, ["text=('alpha', 'gamma')", "name='beta'"]),
    (['--text', 'beta', '--name', 'delta'], {}, {}, {}, ["text=('alpha', 'beta', 'beta')", "name='delta'"]),
    ([], {}, {}, {'text': ('beta', 'gamma', 'gamma')}, ["text=('beta', 'gamma', 'gamma')", 'name=None']),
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
