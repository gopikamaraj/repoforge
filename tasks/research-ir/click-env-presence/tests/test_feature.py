"""Feature tests for env-presence, generated from its IR by RepoForge (Phase 0).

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


ENVVARS = ('APP_UPPER', 'APP_SHOUT', 'APP_QUIET')


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.option('--upper', is_flag=True, flag_value='upper', envvar='APP_UPPER', **_default(defaults, 'upper', None), **({} if plain else {'env_presence': True}))
    @click.option('--shout', is_flag=True, envvar='APP_SHOUT', **_default(defaults, 'shout', None), **({} if plain else {'env_presence': True}))
    @click.option('--quiet', is_flag=True, envvar='APP_QUIET', **_default(defaults, 'quiet', None))
    def cli(upper, shout, quiet):
        click.echo(f"upper={upper!r}")
        click.echo(f"shout={shout!r}")
        click.echo(f"quiet={quiet!r}")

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
    assert not any(out.startswith(('upper=', 'shout=', 'quiet=')) for out in result.output.splitlines())


@rule('upper_src', 'single-source', 'c001')
@rule('upper_act', 'activation', 'c001')
def test_upper_src_cli_only_c001():
    result = invoke(['--upper'])
    expect_ok(result, ["upper='upper'", 'shout=False', 'quiet=False'])


@rule('upper_src', 'single-source', 'c002')
@rule('upper_act', 'activation-env', 'c002')
def test_upper_src_env_only_c002():
    result = invoke([], env={'APP_UPPER': '0'})
    expect_ok(result, ["upper='upper'", 'shout=False', 'quiet=False'])


@rule('upper_src', 'single-source', 'c003')
def test_upper_src_config_only_c003():
    result = invoke([], default_map={'upper': True})
    expect_ok(result, ["upper='True'", 'shout=False', 'quiet=False'])


@rule('upper_src', 'single-source', 'c004')
@rule('shout_src', 'single-source', 'c004')
@rule('quiet_src', 'single-source', 'c004')
@rule('upper_act', 'activation', 'c004')
@rule('shout_act', 'activation', 'c004')
def test_upper_src_default_only_c004():
    result = invoke([])
    expect_ok(result, ['upper=None', 'shout=False', 'quiet=False'])


@rule('upper_src', 'source-pair', 'c005')
def test_upper_src_cli_and_env_c005():
    result = invoke(['--upper'], env={'APP_UPPER': '0'})
    expect_ok(result, ["upper='upper'", 'shout=False', 'quiet=False'])


@rule('upper_src', 'source-pair', 'c006')
def test_upper_src_cli_and_config_c006():
    result = invoke(['--upper'], default_map={'upper': True})
    expect_ok(result, ["upper='upper'", 'shout=False', 'quiet=False'])


@rule('upper_src', 'source-pair', 'c007')
def test_upper_src_env_and_config_c007():
    result = invoke([], env={'APP_UPPER': '0'}, default_map={'upper': True})
    expect_ok(result, ["upper='upper'", 'shout=False', 'quiet=False'])


@rule('shout_src', 'single-source', 'c008')
@rule('shout_act', 'activation', 'c008')
def test_shout_src_cli_only_c008():
    result = invoke(['--shout'])
    expect_ok(result, ['upper=None', 'shout=True', 'quiet=False'])


@rule('shout_src', 'single-source', 'c009')
@rule('shout_act', 'activation-env', 'c009')
def test_shout_src_env_only_c009():
    result = invoke([], env={'APP_SHOUT': '0'})
    expect_ok(result, ['upper=None', 'shout=True', 'quiet=False'])


@rule('shout_src', 'single-source', 'c010')
def test_shout_src_config_only_c010():
    result = invoke([], default_map={'shout': True})
    expect_ok(result, ['upper=None', 'shout=True', 'quiet=False'])


@rule('shout_src', 'source-pair', 'c011')
def test_shout_src_cli_and_env_c011():
    result = invoke(['--shout'], env={'APP_SHOUT': '0'})
    expect_ok(result, ['upper=None', 'shout=True', 'quiet=False'])


@rule('shout_src', 'source-pair', 'c012')
def test_shout_src_cli_and_config_c012():
    result = invoke(['--shout'], default_map={'shout': True})
    expect_ok(result, ['upper=None', 'shout=True', 'quiet=False'])


@rule('shout_src', 'source-pair', 'c013')
def test_shout_src_env_and_config_c013():
    result = invoke([], env={'APP_SHOUT': '0'}, default_map={'shout': True})
    expect_ok(result, ['upper=None', 'shout=True', 'quiet=False'])


@rule('quiet_src', 'single-source', 'c014')
def test_quiet_src_cli_only_c014():
    result = invoke(['--quiet'])
    expect_ok(result, ['upper=None', 'shout=False', 'quiet=True'])


@rule('quiet_src', 'single-source', 'c015')
def test_quiet_src_env_only_c015():
    result = invoke([], env={'APP_QUIET': '0'})
    expect_ok(result, ['upper=None', 'shout=False', 'quiet=False'])


@rule('quiet_src', 'single-source', 'c016')
def test_quiet_src_config_only_c016():
    result = invoke([], default_map={'quiet': True})
    expect_ok(result, ['upper=None', 'shout=False', 'quiet=True'])


@rule('quiet_src', 'source-pair', 'c017')
def test_quiet_src_cli_and_env_c017():
    result = invoke(['--quiet'], env={'APP_QUIET': '0'})
    expect_ok(result, ['upper=None', 'shout=False', 'quiet=True'])


@rule('quiet_src', 'source-pair', 'c018')
def test_quiet_src_cli_and_config_c018():
    result = invoke(['--quiet'], default_map={'quiet': True})
    expect_ok(result, ['upper=None', 'shout=False', 'quiet=True'])


@rule('quiet_src', 'source-pair', 'c019')
def test_quiet_src_env_and_config_c019():
    result = invoke([], env={'APP_QUIET': '0'}, default_map={'quiet': True})
    expect_ok(result, ['upper=None', 'shout=False', 'quiet=False'])


@rule('upper_act', 'activation-env', 'c020')
def test_upper_act_env_truthy_c020():
    result = invoke([], env={'APP_UPPER': '1'})
    expect_ok(result, ["upper='upper'", 'shout=False', 'quiet=False'])


@rule('upper_act', 'activation-env', 'c021')
def test_upper_act_env_word_c021():
    result = invoke([], env={'APP_UPPER': 'yes'})
    expect_ok(result, ["upper='upper'", 'shout=False', 'quiet=False'])


@rule('shout_act', 'activation-env', 'c022')
def test_shout_act_env_truthy_c022():
    result = invoke([], env={'APP_SHOUT': '1'})
    expect_ok(result, ['upper=None', 'shout=True', 'quiet=False'])


@rule('shout_act', 'activation-env', 'c023')
def test_shout_act_env_word_c023():
    result = invoke([], env={'APP_SHOUT': 'yes'})
    expect_ok(result, ['upper=None', 'shout=True', 'quiet=False'])


@rule('presence_needs_envvar', 'declaration', 'd001')
def test_declaration_presence_needs_envvar_violates_d001():
    with pytest.raises(TypeError) as exc:
        click.Option(['--opt'], env_presence=True, envvar=None)
    assert str(exc.value) == "'env_presence' requires 'envvar' to be set."


@rule('presence_needs_envvar', 'declaration', 'd002')
def test_declaration_presence_needs_envvar_without_env_presence_d002():
    click.Option(['--opt'], env_presence=False, envvar=None)


@rule('presence_needs_envvar', 'declaration', 'd003')
def test_declaration_presence_needs_envvar_without_envvar_d003():
    click.Option(['--opt'], env_presence=True, envvar='APP_SET')


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {'APP_SHOUT': '1'}, {}, {'upper': False}, ["upper='False'", 'shout=True', 'quiet=False']),
    ([], {'APP_UPPER': 'true'}, {}, {'shout': False, 'quiet': False}, ["upper='upper'", 'shout=False', 'quiet=False']),
    (['--upper', '--quiet'], {'APP_QUIET': '0'}, {'upper': True}, {}, ["upper='upper'", 'shout=False', 'quiet=True']),
    (['--shout', '--quiet'], {'APP_QUIET': 'no'}, {'shout': False}, {}, ['upper=None', 'shout=True', 'quiet=True']),
    (['--quiet', '--shout'], {'APP_UPPER': 'no', 'APP_SHOUT': '1'}, {'shout': False}, {'quiet': True}, ["upper='upper'", 'shout=True', 'quiet=True']),
    (['--quiet'], {'APP_UPPER': 'true', 'APP_QUIET': 'no'}, {}, {'quiet': True}, ["upper='upper'", 'shout=False', 'quiet=True']),
    ([], {}, {'shout': True}, {'upper': False}, ["upper='False'", 'shout=True', 'quiet=False']),
    ([], {'APP_SHOUT': 'no'}, {}, {'shout': False}, ['upper=None', 'shout=True', 'quiet=False']),
    (['--upper', '--shout'], {}, {'shout': True}, {}, ["upper='upper'", 'shout=True', 'quiet=False']),
    (['--shout', '--quiet'], {'APP_SHOUT': 'true', 'APP_QUIET': 'true'}, {}, {'upper': True}, ["upper='upper'", 'shout=True', 'quiet=True']),
    ([], {'APP_UPPER': 'true'}, {'shout': False, 'upper': True}, {'shout': True, 'upper': False}, ["upper='upper'", 'shout=False', 'quiet=False']),
    (['--shout'], {}, {'shout': True}, {'shout': True}, ['upper=None', 'shout=True', 'quiet=False']),
    (['--upper', '--quiet'], {}, {}, {'quiet': True}, ["upper='upper'", 'shout=False', 'quiet=True']),
    (['--shout'], {}, {'quiet': False}, {'quiet': False}, ['upper=None', 'shout=True', 'quiet=False']),
    (['--shout'], {}, {'quiet': False}, {'shout': False}, ['upper=None', 'shout=True', 'quiet=False']),
    (['--upper', '--shout'], {}, {}, {}, ["upper='upper'", 'shout=True', 'quiet=False']),
    (['--upper'], {}, {}, {}, ["upper='upper'", 'shout=False', 'quiet=False']),
    (['--upper'], {'APP_QUIET': '0'}, {'quiet': True}, {}, ["upper='upper'", 'shout=False', 'quiet=False']),
    (['--quiet', '--upper'], {}, {}, {'shout': True}, ["upper='upper'", 'shout=True', 'quiet=True']),
    (['--quiet'], {'APP_UPPER': '1'}, {}, {'upper': False}, ["upper='upper'", 'shout=False', 'quiet=True']),
    (['--quiet', '--upper', '--shout'], {'APP_SHOUT': '0'}, {'quiet': False}, {'shout': True}, ["upper='upper'", 'shout=True', 'quiet=True']),
    (['--shout'], {'APP_QUIET': 'no', 'APP_SHOUT': 'no'}, {'shout': False}, {}, ['upper=None', 'shout=True', 'quiet=False']),
    (['--quiet'], {}, {}, {'shout': True}, ['upper=None', 'shout=True', 'quiet=True']),
    (['--shout', '--upper', '--quiet'], {}, {'shout': False, 'upper': False}, {}, ["upper='upper'", 'shout=True', 'quiet=True']),
    (['--shout'], {'APP_UPPER': 'true', 'APP_QUIET': '0'}, {'upper': True, 'quiet': False}, {'upper': True, 'quiet': True}, ["upper='upper'", 'shout=True', 'quiet=False']),
    (['--quiet'], {}, {'shout': True, 'upper': False}, {'shout': True}, ["upper='False'", 'shout=True', 'quiet=True']),
    (['--quiet', '--upper'], {'APP_SHOUT': 'no'}, {}, {'quiet': True, 'shout': True}, ["upper='upper'", 'shout=True', 'quiet=True']),
    (['--upper', '--quiet'], {'APP_SHOUT': 'no'}, {'upper': False, 'quiet': False, 'shout': False}, {'shout': True}, ["upper='upper'", 'shout=True', 'quiet=True']),
    (['--quiet', '--shout', '--upper'], {}, {}, {}, ["upper='upper'", 'shout=True', 'quiet=True']),
    (['--upper', '--quiet'], {'APP_UPPER': '1'}, {}, {'upper': False}, ["upper='upper'", 'shout=False', 'quiet=True']),
    (['--upper'], {}, {'shout': False, 'quiet': False}, {}, ["upper='upper'", 'shout=False', 'quiet=False']),
    (['--upper', '--shout'], {'APP_SHOUT': 'true'}, {'shout': False}, {'quiet': False}, ["upper='upper'", 'shout=True', 'quiet=False']),
    ([], {}, {'upper': True}, {'quiet': True}, ["upper='True'", 'shout=False', 'quiet=True']),
    (['--quiet', '--upper'], {}, {}, {}, ["upper='upper'", 'shout=False', 'quiet=True']),
    ([], {}, {'quiet': True}, {}, ['upper=None', 'shout=False', 'quiet=True']),
    (['--quiet', '--upper'], {'APP_SHOUT': '0'}, {'quiet': False}, {'quiet': True, 'upper': True, 'shout': True}, ["upper='upper'", 'shout=True', 'quiet=True']),
    (['--upper'], {}, {}, {'quiet': True}, ["upper='upper'", 'shout=False', 'quiet=True']),
    ([], {'APP_UPPER': 'true', 'APP_SHOUT': '0'}, {}, {'upper': False}, ["upper='upper'", 'shout=True', 'quiet=False']),
    (['--shout'], {'APP_UPPER': 'true'}, {'upper': True}, {'upper': True}, ["upper='upper'", 'shout=True', 'quiet=False']),
    (['--quiet', '--upper'], {}, {'quiet': True, 'shout': True}, {'shout': True}, ["upper='upper'", 'shout=True', 'quiet=True']),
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
