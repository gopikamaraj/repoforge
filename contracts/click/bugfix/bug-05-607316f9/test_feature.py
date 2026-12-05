"""Feature tests for p2-607316f9, generated from its IR by RepoForge (Phase 0).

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
    @click.option('--arg1', prompt=True, show_default='custom', **_default(defaults, 'arg1', 'my-default-value'))
    @click.option('--arg2', prompt=True, show_default=False, **_default(defaults, 'arg2', 'hidden'))
    def cli(arg1, arg2):
        click.echo(f"arg1={arg1!r}")
        click.echo(f"arg2={arg2!r}")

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
    assert not any(out.startswith(('arg1=', 'arg2=')) for out in result.output.splitlines())


@rule('arg1_prompt', 'prompt', 'c001')
def test_arg1_prompt_answer_typed_c001():
    result = invoke([], input='typed\n\n')
    expect_ok(result, ['Arg1 [(custom)]: typed', 'Arg2: ', "arg1='typed'", "arg2='hidden'"])


@rule('arg1_prompt', 'prompt', 'c002')
@rule('arg2_prompt', 'prompt', 'c002')
def test_arg1_prompt_empty_answer_c002():
    result = invoke([], input='\n\n')
    expect_ok(result, ['Arg1 [(custom)]: ', 'Arg2: ', "arg1='my-default-value'", "arg2='hidden'"])


@rule('arg1_prompt', 'prompt', 'c003')
def test_arg1_prompt_config_is_prompt_default_c003():
    result = invoke([], default_map={'arg1': 'alpha'}, input='\n\n')
    expect_ok(result, ['Arg1 [(custom)]: ', 'Arg2: ', "arg1='alpha'", "arg2='hidden'"])


@rule('arg1_prompt', 'no-prompt', 'c004')
def test_arg1_prompt_cli_given_c004():
    result = invoke(['--arg1', 'alpha'], input='\n')
    expect_ok(result, ['Arg2: ', "arg1='alpha'", "arg2='hidden'"])


@rule('arg2_prompt', 'prompt', 'c005')
def test_arg2_prompt_answer_typed_c005():
    result = invoke([], input='\ntyped\n')
    expect_ok(result, ['Arg1 [(custom)]: ', 'Arg2: typed', "arg1='my-default-value'", "arg2='typed'"])


@rule('arg2_prompt', 'prompt', 'c006')
def test_arg2_prompt_config_is_prompt_default_c006():
    result = invoke([], default_map={'arg2': 'alpha'}, input='\n\n')
    expect_ok(result, ['Arg1 [(custom)]: ', 'Arg2: ', "arg1='my-default-value'", "arg2='alpha'"])


@rule('arg2_prompt', 'no-prompt', 'c007')
def test_arg2_prompt_cli_given_c007():
    result = invoke(['--arg2', 'alpha'], input='\n')
    expect_ok(result, ['Arg1 [(custom)]: ', "arg1='my-default-value'", "arg2='alpha'"])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    (['--arg1', 'alpha', '--arg2', 'alpha'], {}, {'arg1': 'alpha'}, {}, ["arg1='alpha'", "arg2='alpha'"]),
    (['--arg2', 'alpha', '--arg1', 'alpha'], {}, {}, {}, ["arg1='alpha'", "arg2='alpha'"]),
    (['--arg2', 'alpha', '--arg1', 'alpha'], {}, {'arg2': 'alpha'}, {'arg2': 'alpha'}, ["arg1='alpha'", "arg2='alpha'"]),
    (['--arg1', 'alpha', '--arg2', 'alpha'], {}, {}, {}, ["arg1='alpha'", "arg2='alpha'"]),
    (['--arg1', 'alpha', '--arg2', 'alpha'], {}, {'arg2': 'alpha'}, {'arg2': 'alpha'}, ["arg1='alpha'", "arg2='alpha'"]),
    (['--arg2', 'alpha', '--arg1', 'alpha'], {}, {'arg1': 'alpha'}, {}, ["arg1='alpha'", "arg2='alpha'"]),
    (['--arg1', 'alpha', '--arg2', 'alpha'], {}, {}, {'arg1': 'alpha', 'arg2': 'alpha'}, ["arg1='alpha'", "arg2='alpha'"]),
    (['--arg1', 'alpha', '--arg2', 'alpha'], {}, {}, {'arg1': 'alpha'}, ["arg1='alpha'", "arg2='alpha'"]),
    (['--arg1', 'alpha', '--arg2', 'alpha'], {}, {'arg2': 'alpha'}, {'arg1': 'alpha'}, ["arg1='alpha'", "arg2='alpha'"]),
    (['--arg2', 'alpha', '--arg1', 'alpha'], {}, {'arg2': 'alpha'}, {'arg1': 'alpha'}, ["arg1='alpha'", "arg2='alpha'"]),
    (['--arg2', 'alpha', '--arg1', 'alpha'], {}, {}, {'arg2': 'alpha'}, ["arg1='alpha'", "arg2='alpha'"]),
    (['--arg2', 'alpha', '--arg1', 'alpha'], {}, {'arg2': 'alpha', 'arg1': 'alpha'}, {}, ["arg1='alpha'", "arg2='alpha'"]),
    (['--arg2', 'alpha', '--arg1', 'alpha'], {}, {'arg2': 'alpha'}, {}, ["arg1='alpha'", "arg2='alpha'"]),
    (['--arg1', 'alpha', '--arg2', 'alpha'], {}, {}, {'arg2': 'alpha'}, ["arg1='alpha'", "arg2='alpha'"]),
    (['--arg2', 'alpha', '--arg1', 'alpha'], {}, {'arg2': 'alpha'}, {'arg2': 'alpha', 'arg1': 'alpha'}, ["arg1='alpha'", "arg2='alpha'"]),
    (['--arg1', 'alpha', '--arg2', 'alpha'], {}, {'arg1': 'alpha'}, {'arg1': 'alpha'}, ["arg1='alpha'", "arg2='alpha'"]),
    (['--arg1', 'alpha', '--arg2', 'alpha'], {}, {'arg2': 'alpha'}, {}, ["arg1='alpha'", "arg2='alpha'"]),
    (['--arg2', 'alpha', '--arg1', 'alpha'], {}, {'arg2': 'alpha', 'arg1': 'alpha'}, {'arg2': 'alpha'}, ["arg1='alpha'", "arg2='alpha'"]),
    (['--arg2', 'alpha', '--arg1', 'alpha'], {}, {'arg1': 'alpha'}, {'arg2': 'alpha'}, ["arg1='alpha'", "arg2='alpha'"]),
    (['--arg2', 'alpha', '--arg1', 'alpha'], {}, {'arg1': 'alpha'}, {'arg2': 'alpha', 'arg1': 'alpha'}, ["arg1='alpha'", "arg2='alpha'"]),
    (['--arg2', 'alpha', '--arg1', 'alpha'], {}, {'arg1': 'alpha'}, {'arg1': 'alpha'}, ["arg1='alpha'", "arg2='alpha'"]),
    (['--arg2', 'alpha', '--arg1', 'alpha'], {}, {}, {'arg1': 'alpha'}, ["arg1='alpha'", "arg2='alpha'"]),
    (['--arg2', 'alpha', '--arg1', 'alpha'], {}, {'arg2': 'alpha', 'arg1': 'alpha'}, {'arg1': 'alpha'}, ["arg1='alpha'", "arg2='alpha'"]),
    (['--arg1', 'alpha', '--arg2', 'alpha'], {}, {'arg1': 'alpha', 'arg2': 'alpha'}, {}, ["arg1='alpha'", "arg2='alpha'"]),
    (['--arg1', 'alpha', '--arg2', 'alpha'], {}, {'arg1': 'alpha'}, {'arg2': 'alpha'}, ["arg1='alpha'", "arg2='alpha'"]),
    (['--arg1', 'alpha', '--arg2', 'alpha'], {}, {'arg2': 'alpha'}, {'arg1': 'alpha', 'arg2': 'alpha'}, ["arg1='alpha'", "arg2='alpha'"]),
    (['--arg1', 'alpha', '--arg2', 'alpha'], {}, {'arg1': 'alpha', 'arg2': 'alpha'}, {'arg1': 'alpha', 'arg2': 'alpha'}, ["arg1='alpha'", "arg2='alpha'"]),
    (['--arg2', 'alpha', '--arg1', 'alpha'], {}, {}, {'arg2': 'alpha', 'arg1': 'alpha'}, ["arg1='alpha'", "arg2='alpha'"]),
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
