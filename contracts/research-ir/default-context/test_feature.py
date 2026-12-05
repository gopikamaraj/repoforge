"""Feature tests for default-context, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ('APP_USER',)


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def _ctx_default(without, with_ctx=None, params=0):
    """A function default with ``params`` optional positional parameters (the first one is the context)."""
    if params == 0:
        def default():
            return without
    elif params == 1:
        def default(ctx=None):
            return without if ctx is None else with_ctx
    else:
        def default(ctx=None, other=None):
            return without if ctx is None else with_ctx
    return default


class _CallableDefault:
    """An object default with ``__call__`` and ``__str__``."""

    def __init__(self, without, text, with_ctx=None):
        self.without, self.text, self.with_ctx = without, text, with_ctx

    def __str__(self):
        return self.text


class _CallableDefault0(_CallableDefault):
    def __call__(self):
        return self.without


class _CallableDefault1(_CallableDefault):
    def __call__(self, ctx=None):
        return self.without if ctx is None else self.with_ctx


class _CallableDefault2(_CallableDefault):
    def __call__(self, ctx=None, other=None):
        return self.without if ctx is None else self.with_ctx


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.option('--user', envvar='APP_USER', **_default(defaults, 'user', _ctx_default('anonymous', 'from-context', 1)))
    @click.option('--mode', **_default(defaults, 'mode', _CallableDefault1('plain-mode', 'auto mode', 'context-mode')))
    @click.option('--tag', **_default(defaults, 'tag', _ctx_default('no-tag', 'ctx-tag', 2)))
    @click.option('--level', **_default(defaults, 'level', _ctx_default('low', None, 0)))
    def cli(user, mode, tag, level):
        click.echo(f"user={user!r}")
        click.echo(f"mode={mode!r}")
        click.echo(f"tag={tag!r}")
        click.echo(f"level={level!r}")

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
    assert not any(out.startswith(('user=', 'mode=', 'tag=', 'level=')) for out in result.output.splitlines())


@rule('user_call', 'callable-default', 'c001')
@rule('mode_call', 'callable-default', 'c001')
@rule('tag_call', 'callable-default', 'c001')
@rule('level_call', 'callable-default', 'c001')
def test_user_call_called_c001():
    result = invoke([])
    expect_ok(result, ["user='from-context'", "mode='context-mode'", "tag='no-tag'", "level='low'"])


@rule('user_call', 'callable-default', 'c002')
def test_user_call_override_c002():
    result = invoke([], defaults={'user': 'plain'})
    expect_ok(result, ["user='plain'", "mode='context-mode'", "tag='no-tag'", "level='low'"])


@rule('mode_call', 'callable-default', 'c003')
def test_mode_call_override_c003():
    result = invoke([], defaults={'mode': 'plain'})
    expect_ok(result, ["user='from-context'", "mode='plain'", "tag='no-tag'", "level='low'"])


@rule('tag_call', 'callable-default', 'c004')
def test_tag_call_override_c004():
    result = invoke([], defaults={'tag': 'plain'})
    expect_ok(result, ["user='from-context'", "mode='context-mode'", "tag='plain'", "level='low'"])


@rule('level_call', 'callable-default', 'c005')
def test_level_call_override_c005():
    result = invoke([], defaults={'level': 'plain'})
    expect_ok(result, ["user='from-context'", "mode='context-mode'", "tag='no-tag'", "level='plain'"])


@rule('user_src', 'single-source', 'c006')
def test_user_src_cli_only_c006():
    result = invoke(['--user', 'alpha'])
    expect_ok(result, ["user='alpha'", "mode='context-mode'", "tag='no-tag'", "level='low'"])


@rule('user_src', 'single-source', 'c007')
def test_user_src_env_only_c007():
    result = invoke([], env={'APP_USER': 'beta'})
    expect_ok(result, ["user='beta'", "mode='context-mode'", "tag='no-tag'", "level='low'"])


@rule('user_src', 'single-source', 'c008')
def test_user_src_config_only_c008():
    result = invoke([], default_map={'user': 'gamma'})
    expect_ok(result, ["user='gamma'", "mode='context-mode'", "tag='no-tag'", "level='low'"])


@rule('user_src', 'single-source', 'c009')
def test_user_src_default_only_c009():
    result = invoke([], defaults={'user': 'delta'})
    expect_ok(result, ["user='delta'", "mode='context-mode'", "tag='no-tag'", "level='low'"])


@rule('user_src', 'source-pair', 'c010')
def test_user_src_cli_and_env_c010():
    result = invoke(['--user', 'alpha'], env={'APP_USER': 'beta'})
    expect_ok(result, ["user='alpha'", "mode='context-mode'", "tag='no-tag'", "level='low'"])


@rule('user_src', 'source-pair', 'c011')
def test_user_src_cli_and_config_c011():
    result = invoke(['--user', 'alpha'], default_map={'user': 'gamma'})
    expect_ok(result, ["user='alpha'", "mode='context-mode'", "tag='no-tag'", "level='low'"])


@rule('user_src', 'source-pair', 'c012')
def test_user_src_cli_and_default_c012():
    result = invoke(['--user', 'alpha'], defaults={'user': 'delta'})
    expect_ok(result, ["user='alpha'", "mode='context-mode'", "tag='no-tag'", "level='low'"])


@rule('user_src', 'source-pair', 'c013')
def test_user_src_env_and_config_c013():
    result = invoke([], env={'APP_USER': 'beta'}, default_map={'user': 'gamma'})
    expect_ok(result, ["user='beta'", "mode='context-mode'", "tag='no-tag'", "level='low'"])


@rule('user_src', 'source-pair', 'c014')
def test_user_src_env_and_default_c014():
    result = invoke([], env={'APP_USER': 'beta'}, defaults={'user': 'delta'})
    expect_ok(result, ["user='beta'", "mode='context-mode'", "tag='no-tag'", "level='low'"])


@rule('user_src', 'source-pair', 'c015')
def test_user_src_config_and_default_c015():
    result = invoke([], default_map={'user': 'gamma'}, defaults={'user': 'delta'})
    expect_ok(result, ["user='gamma'", "mode='context-mode'", "tag='no-tag'", "level='low'"])


@rule('mode_src', 'single-source', 'c016')
def test_mode_src_cli_only_c016():
    result = invoke(['--mode', 'alpha'])
    expect_ok(result, ["user='from-context'", "mode='alpha'", "tag='no-tag'", "level='low'"])


@rule('mode_src', 'single-source', 'c017')
def test_mode_src_config_only_c017():
    result = invoke([], default_map={'mode': 'beta'})
    expect_ok(result, ["user='from-context'", "mode='beta'", "tag='no-tag'", "level='low'"])


@rule('mode_src', 'single-source', 'c018')
def test_mode_src_default_only_c018():
    result = invoke([], defaults={'mode': 'gamma'})
    expect_ok(result, ["user='from-context'", "mode='gamma'", "tag='no-tag'", "level='low'"])


@rule('mode_src', 'source-pair', 'c019')
def test_mode_src_cli_and_config_c019():
    result = invoke(['--mode', 'alpha'], default_map={'mode': 'beta'})
    expect_ok(result, ["user='from-context'", "mode='alpha'", "tag='no-tag'", "level='low'"])


@rule('mode_src', 'source-pair', 'c020')
def test_mode_src_cli_and_default_c020():
    result = invoke(['--mode', 'alpha'], defaults={'mode': 'gamma'})
    expect_ok(result, ["user='from-context'", "mode='alpha'", "tag='no-tag'", "level='low'"])


@rule('mode_src', 'source-pair', 'c021')
def test_mode_src_config_and_default_c021():
    result = invoke([], default_map={'mode': 'beta'}, defaults={'mode': 'gamma'})
    expect_ok(result, ["user='from-context'", "mode='beta'", "tag='no-tag'", "level='low'"])


@rule('tag_src', 'single-source', 'c022')
def test_tag_src_cli_only_c022():
    result = invoke(['--tag', 'alpha'])
    expect_ok(result, ["user='from-context'", "mode='context-mode'", "tag='alpha'", "level='low'"])


@rule('tag_src', 'single-source', 'c023')
def test_tag_src_config_only_c023():
    result = invoke([], default_map={'tag': 'beta'})
    expect_ok(result, ["user='from-context'", "mode='context-mode'", "tag='beta'", "level='low'"])


@rule('tag_src', 'single-source', 'c024')
def test_tag_src_default_only_c024():
    result = invoke([], defaults={'tag': 'gamma'})
    expect_ok(result, ["user='from-context'", "mode='context-mode'", "tag='gamma'", "level='low'"])


@rule('tag_src', 'source-pair', 'c025')
def test_tag_src_cli_and_config_c025():
    result = invoke(['--tag', 'alpha'], default_map={'tag': 'beta'})
    expect_ok(result, ["user='from-context'", "mode='context-mode'", "tag='alpha'", "level='low'"])


@rule('tag_src', 'source-pair', 'c026')
def test_tag_src_cli_and_default_c026():
    result = invoke(['--tag', 'alpha'], defaults={'tag': 'gamma'})
    expect_ok(result, ["user='from-context'", "mode='context-mode'", "tag='alpha'", "level='low'"])


@rule('tag_src', 'source-pair', 'c027')
def test_tag_src_config_and_default_c027():
    result = invoke([], default_map={'tag': 'beta'}, defaults={'tag': 'gamma'})
    expect_ok(result, ["user='from-context'", "mode='context-mode'", "tag='beta'", "level='low'"])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    (['--mode', 'delta'], {}, {'user': 'delta', 'mode': 'gamma', 'level': 'gamma'}, {}, ["user='delta'", "mode='delta'", "tag='no-tag'", "level='gamma'"]),
    (['--mode', 'delta', '--level', 'alpha'], {}, {}, {'tag': 'gamma', 'user': 'delta', 'mode': 'beta'}, ["user='delta'", "mode='delta'", "tag='gamma'", "level='alpha'"]),
    (['--mode', 'gamma', '--tag', 'gamma', '--level', 'alpha'], {}, {'mode': 'alpha', 'level': 'delta', 'user': 'alpha'}, {}, ["user='alpha'", "mode='gamma'", "tag='gamma'", "level='alpha'"]),
    (['--mode', 'gamma', '--tag', 'beta', '--user', 'delta'], {}, {'user': 'alpha', 'level': 'gamma'}, {'level': 'gamma'}, ["user='delta'", "mode='gamma'", "tag='beta'", "level='gamma'"]),
    (['--user', 'delta'], {}, {}, {}, ["user='delta'", "mode='context-mode'", "tag='no-tag'", "level='low'"]),
    ([], {}, {}, {'user': 'gamma', 'mode': 'beta'}, ["user='gamma'", "mode='beta'", "tag='no-tag'", "level='low'"]),
    (['--tag', 'beta'], {}, {}, {'tag': 'beta'}, ["user='from-context'", "mode='context-mode'", "tag='beta'", "level='low'"]),
    (['--level', 'gamma', '--tag', 'alpha', '--mode', 'delta'], {'APP_USER': 'delta'}, {'user': 'beta'}, {'mode': 'delta'}, ["user='delta'", "mode='delta'", "tag='alpha'", "level='gamma'"]),
    (['--mode', 'gamma'], {}, {'mode': 'beta'}, {'user': 'delta'}, ["user='delta'", "mode='gamma'", "tag='no-tag'", "level='low'"]),
    (['--tag', 'alpha', '--level', 'gamma'], {}, {'tag': 'beta'}, {'tag': 'beta'}, ["user='from-context'", "mode='context-mode'", "tag='alpha'", "level='gamma'"]),
    (['--user', 'delta', '--tag', 'delta', '--mode', 'beta'], {'APP_USER': 'gamma'}, {}, {}, ["user='delta'", "mode='beta'", "tag='delta'", "level='low'"]),
    ([], {}, {'mode': 'delta', 'tag': 'gamma'}, {'level': 'delta'}, ["user='from-context'", "mode='delta'", "tag='gamma'", "level='delta'"]),
    (['--mode', 'alpha'], {}, {'user': 'alpha'}, {}, ["user='alpha'", "mode='alpha'", "tag='no-tag'", "level='low'"]),
    (['--level', 'delta', '--tag', 'beta', '--user', 'gamma'], {'APP_USER': 'beta'}, {}, {'tag': 'beta'}, ["user='gamma'", "mode='context-mode'", "tag='beta'", "level='delta'"]),
    (['--level', 'delta'], {}, {}, {'tag': 'delta'}, ["user='from-context'", "mode='context-mode'", "tag='delta'", "level='delta'"]),
    (['--level', 'alpha', '--user', 'alpha'], {}, {'tag': 'beta', 'user': 'delta'}, {'mode': 'beta'}, ["user='alpha'", "mode='beta'", "tag='beta'", "level='alpha'"]),
    (['--level', 'alpha', '--mode', 'gamma', '--user', 'beta'], {'APP_USER': 'gamma'}, {'user': 'alpha'}, {}, ["user='beta'", "mode='gamma'", "tag='no-tag'", "level='alpha'"]),
    (['--level', 'beta', '--user', 'gamma'], {}, {'mode': 'delta'}, {}, ["user='gamma'", "mode='delta'", "tag='no-tag'", "level='beta'"]),
    (['--user', 'beta', '--mode', 'delta', '--level', 'alpha'], {'APP_USER': 'alpha'}, {}, {'user': 'beta', 'tag': 'alpha'}, ["user='beta'", "mode='delta'", "tag='alpha'", "level='alpha'"]),
    (['--tag', 'gamma', '--level', 'alpha', '--mode', 'delta'], {}, {}, {}, ["user='from-context'", "mode='delta'", "tag='gamma'", "level='alpha'"]),
    (['--user', 'alpha', '--level', 'beta', '--mode', 'beta'], {'APP_USER': 'delta'}, {'level': 'delta'}, {'level': 'gamma'}, ["user='alpha'", "mode='beta'", "tag='no-tag'", "level='beta'"]),
    (['--level', 'delta', '--mode', 'delta'], {}, {'user': 'gamma', 'tag': 'beta'}, {'user': 'alpha', 'tag': 'beta'}, ["user='gamma'", "mode='delta'", "tag='beta'", "level='delta'"]),
    (['--mode', 'gamma', '--user', 'gamma'], {}, {}, {}, ["user='gamma'", "mode='gamma'", "tag='no-tag'", "level='low'"]),
    (['--mode', 'beta'], {}, {'mode': 'gamma'}, {'mode': 'gamma', 'user': 'alpha'}, ["user='alpha'", "mode='beta'", "tag='no-tag'", "level='low'"]),
    ([], {}, {'mode': 'alpha'}, {}, ["user='from-context'", "mode='alpha'", "tag='no-tag'", "level='low'"]),
    (['--level', 'alpha'], {}, {'mode': 'gamma'}, {'level': 'beta', 'tag': 'delta'}, ["user='from-context'", "mode='gamma'", "tag='delta'", "level='alpha'"]),
    (['--mode', 'beta', '--user', 'beta', '--tag', 'delta', '--level', 'gamma'], {}, {'user': 'gamma'}, {'user': 'beta'}, ["user='beta'", "mode='beta'", "tag='delta'", "level='gamma'"]),
    (['--user', 'alpha'], {'APP_USER': 'alpha'}, {}, {'tag': 'gamma'}, ["user='alpha'", "mode='context-mode'", "tag='gamma'", "level='low'"]),
    ([], {'APP_USER': 'alpha'}, {'level': 'alpha', 'user': 'delta'}, {}, ["user='alpha'", "mode='context-mode'", "tag='no-tag'", "level='alpha'"]),
    (['--tag', 'delta'], {}, {'level': 'alpha'}, {}, ["user='from-context'", "mode='context-mode'", "tag='delta'", "level='alpha'"]),
    (['--user', 'beta', '--mode', 'alpha'], {'APP_USER': 'beta'}, {'mode': 'gamma'}, {}, ["user='beta'", "mode='alpha'", "tag='no-tag'", "level='low'"]),
    (['--user', 'gamma'], {'APP_USER': 'alpha'}, {}, {'mode': 'gamma'}, ["user='gamma'", "mode='gamma'", "tag='no-tag'", "level='low'"]),
    (['--level', 'beta', '--mode', 'gamma'], {}, {'level': 'alpha'}, {'mode': 'gamma'}, ["user='from-context'", "mode='gamma'", "tag='no-tag'", "level='beta'"]),
    (['--mode', 'delta'], {}, {'user': 'gamma'}, {'user': 'delta', 'mode': 'beta', 'tag': 'alpha'}, ["user='gamma'", "mode='delta'", "tag='alpha'", "level='low'"]),
    (['--mode', 'delta', '--level', 'delta'], {'APP_USER': 'beta'}, {'user': 'beta'}, {'mode': 'alpha'}, ["user='beta'", "mode='delta'", "tag='no-tag'", "level='delta'"]),
    (['--user', 'alpha', '--level', 'alpha'], {}, {'level': 'gamma'}, {'mode': 'gamma', 'user': 'alpha'}, ["user='alpha'", "mode='gamma'", "tag='no-tag'", "level='alpha'"]),
    (['--mode', 'delta'], {'APP_USER': 'beta'}, {}, {}, ["user='beta'", "mode='delta'", "tag='no-tag'", "level='low'"]),
    (['--tag', 'delta', '--mode', 'beta'], {}, {'level': 'beta', 'user': 'beta'}, {'tag': 'gamma', 'user': 'beta'}, ["user='beta'", "mode='beta'", "tag='delta'", "level='beta'"]),
    (['--level', 'alpha'], {'APP_USER': 'gamma'}, {}, {'mode': 'gamma', 'user': 'delta'}, ["user='gamma'", "mode='gamma'", "tag='no-tag'", "level='alpha'"]),
    (['--user', 'delta', '--level', 'alpha'], {}, {}, {'mode': 'beta', 'level': 'alpha'}, ["user='delta'", "mode='beta'", "tag='no-tag'", "level='alpha'"]),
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
