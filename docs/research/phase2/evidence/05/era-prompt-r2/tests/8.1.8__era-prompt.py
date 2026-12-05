"""Era law probe era-prompt at click 8.1.8 (era 8.1.8).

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
    @click.option('--user-name', prompt=True, **_default(defaults, 'user_name', 'ann'))
    @click.option('--city', prompt='Your city', show_default=False, **_default(defaults, 'city', 'oslo'))
    @click.option('--color', prompt=True, show_default=True, **_default(defaults, 'color', 'red'))
    @click.option('--size', prompt=True, show_default='custom', **_default(defaults, 'size', 'm'))
    @click.option('--mode', type=click.Choice(['fast', 'slow']), prompt=True, **_default(defaults, 'mode', 'fast'))
    def cli(user_name, city, color, size, mode):
        click.echo(f"user_name={user_name!r}")
        click.echo(f"city={city!r}")
        click.echo(f"color={color!r}")
        click.echo(f"size={size!r}")
        click.echo(f"mode={mode!r}")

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
    assert not any(out.startswith(('user_name=', 'city=', 'color=', 'size=', 'mode=')) for out in result.output.splitlines())


@rule('user_name_prompt', 'prompt', 'c001')
def test_user_name_prompt_answer_typed_c001():
    result = invoke([], input='typed\n\n\n\n\n')
    expect_ok(result, ['User name [ann]: typed', 'Your city [oslo]: ', 'Color [red]: ', 'Size [m]: ', 'Mode (fast, slow) [fast]: ', "user_name='typed'", "city='oslo'", "color='red'", "size='m'", "mode='fast'"])


@rule('user_name_prompt', 'prompt', 'c002')
@rule('city_prompt', 'prompt', 'c002')
@rule('color_prompt', 'prompt', 'c002')
@rule('size_prompt', 'prompt', 'c002')
@rule('mode_prompt', 'prompt', 'c002')
def test_user_name_prompt_empty_answer_c002():
    result = invoke([], input='\n\n\n\n\n')
    expect_ok(result, ['User name [ann]: ', 'Your city [oslo]: ', 'Color [red]: ', 'Size [m]: ', 'Mode (fast, slow) [fast]: ', "user_name='ann'", "city='oslo'", "color='red'", "size='m'", "mode='fast'"])


@rule('user_name_prompt', 'prompt', 'c003')
def test_user_name_prompt_config_is_prompt_default_c003():
    result = invoke([], default_map={'user_name': 'alpha'}, input='\n\n\n\n\n')
    expect_ok(result, ['User name [alpha]: ', 'Your city [oslo]: ', 'Color [red]: ', 'Size [m]: ', 'Mode (fast, slow) [fast]: ', "user_name='alpha'", "city='oslo'", "color='red'", "size='m'", "mode='fast'"])


@rule('user_name_prompt', 'no-prompt', 'c004')
def test_user_name_prompt_cli_given_c004():
    result = invoke(['--user-name', 'alpha'], input='\n\n\n\n')
    expect_ok(result, ['Your city [oslo]: ', 'Color [red]: ', 'Size [m]: ', 'Mode (fast, slow) [fast]: ', "user_name='alpha'", "city='oslo'", "color='red'", "size='m'", "mode='fast'"])


@rule('city_prompt', 'prompt', 'c005')
def test_city_prompt_answer_typed_c005():
    result = invoke([], input='\ntyped\n\n\n\n')
    expect_ok(result, ['User name [ann]: ', 'Your city [oslo]: typed', 'Color [red]: ', 'Size [m]: ', 'Mode (fast, slow) [fast]: ', "user_name='ann'", "city='typed'", "color='red'", "size='m'", "mode='fast'"])


@rule('city_prompt', 'prompt', 'c006')
def test_city_prompt_config_is_prompt_default_c006():
    result = invoke([], default_map={'city': 'alpha'}, input='\n\n\n\n\n')
    expect_ok(result, ['User name [ann]: ', 'Your city [alpha]: ', 'Color [red]: ', 'Size [m]: ', 'Mode (fast, slow) [fast]: ', "user_name='ann'", "city='alpha'", "color='red'", "size='m'", "mode='fast'"])


@rule('city_prompt', 'no-prompt', 'c007')
def test_city_prompt_cli_given_c007():
    result = invoke(['--city', 'alpha'], input='\n\n\n\n')
    expect_ok(result, ['User name [ann]: ', 'Color [red]: ', 'Size [m]: ', 'Mode (fast, slow) [fast]: ', "user_name='ann'", "city='alpha'", "color='red'", "size='m'", "mode='fast'"])


@rule('color_prompt', 'prompt', 'c008')
def test_color_prompt_answer_typed_c008():
    result = invoke([], input='\n\ntyped\n\n\n')
    expect_ok(result, ['User name [ann]: ', 'Your city [oslo]: ', 'Color [red]: typed', 'Size [m]: ', 'Mode (fast, slow) [fast]: ', "user_name='ann'", "city='oslo'", "color='typed'", "size='m'", "mode='fast'"])


@rule('color_prompt', 'prompt', 'c009')
def test_color_prompt_config_is_prompt_default_c009():
    result = invoke([], default_map={'color': 'alpha'}, input='\n\n\n\n\n')
    expect_ok(result, ['User name [ann]: ', 'Your city [oslo]: ', 'Color [alpha]: ', 'Size [m]: ', 'Mode (fast, slow) [fast]: ', "user_name='ann'", "city='oslo'", "color='alpha'", "size='m'", "mode='fast'"])


@rule('color_prompt', 'no-prompt', 'c010')
def test_color_prompt_cli_given_c010():
    result = invoke(['--color', 'alpha'], input='\n\n\n\n')
    expect_ok(result, ['User name [ann]: ', 'Your city [oslo]: ', 'Size [m]: ', 'Mode (fast, slow) [fast]: ', "user_name='ann'", "city='oslo'", "color='alpha'", "size='m'", "mode='fast'"])


@rule('size_prompt', 'prompt', 'c011')
def test_size_prompt_answer_typed_c011():
    result = invoke([], input='\n\n\ntyped\n\n')
    expect_ok(result, ['User name [ann]: ', 'Your city [oslo]: ', 'Color [red]: ', 'Size [m]: typed', 'Mode (fast, slow) [fast]: ', "user_name='ann'", "city='oslo'", "color='red'", "size='typed'", "mode='fast'"])


@rule('size_prompt', 'prompt', 'c012')
def test_size_prompt_config_is_prompt_default_c012():
    result = invoke([], default_map={'size': 'alpha'}, input='\n\n\n\n\n')
    expect_ok(result, ['User name [ann]: ', 'Your city [oslo]: ', 'Color [red]: ', 'Size [alpha]: ', 'Mode (fast, slow) [fast]: ', "user_name='ann'", "city='oslo'", "color='red'", "size='alpha'", "mode='fast'"])


@rule('size_prompt', 'no-prompt', 'c013')
def test_size_prompt_cli_given_c013():
    result = invoke(['--size', 'alpha'], input='\n\n\n\n')
    expect_ok(result, ['User name [ann]: ', 'Your city [oslo]: ', 'Color [red]: ', 'Mode (fast, slow) [fast]: ', "user_name='ann'", "city='oslo'", "color='red'", "size='alpha'", "mode='fast'"])


@rule('mode_prompt', 'prompt', 'c014')
def test_mode_prompt_answer_typed_c014():
    result = invoke([], input='\n\n\n\nfast\n')
    expect_ok(result, ['User name [ann]: ', 'Your city [oslo]: ', 'Color [red]: ', 'Size [m]: ', 'Mode (fast, slow) [fast]: fast', "user_name='ann'", "city='oslo'", "color='red'", "size='m'", "mode='fast'"])


@rule('mode_prompt', 'prompt', 'c015')
def test_mode_prompt_config_is_prompt_default_c015():
    result = invoke([], default_map={'mode': 'fast'}, input='\n\n\n\n\n')
    expect_ok(result, ['User name [ann]: ', 'Your city [oslo]: ', 'Color [red]: ', 'Size [m]: ', 'Mode (fast, slow) [fast]: ', "user_name='ann'", "city='oslo'", "color='red'", "size='m'", "mode='fast'"])


@rule('mode_prompt', 'no-prompt', 'c016')
def test_mode_prompt_cli_given_c016():
    result = invoke(['--mode', 'fast'], input='\n\n\n\n')
    expect_ok(result, ['User name [ann]: ', 'Your city [oslo]: ', 'Color [red]: ', 'Size [m]: ', "user_name='ann'", "city='oslo'", "color='red'", "size='m'", "mode='fast'"])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    (['--user-name', 'alpha', '--size', 'alpha', '--mode', 'fast', '--color', 'alpha', '--city', 'alpha'], {}, {'user_name': 'alpha'}, {'user_name': 'alpha', 'size': 'alpha'}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--user-name', 'alpha', '--size', 'alpha', '--city', 'alpha', '--mode', 'fast', '--color', 'alpha'], {}, {'size': 'alpha', 'color': 'alpha'}, {}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--city', 'alpha', '--size', 'alpha', '--color', 'alpha', '--user-name', 'alpha', '--mode', 'fast'], {}, {'city': 'alpha', 'user_name': 'alpha'}, {'city': 'alpha', 'user_name': 'alpha', 'mode': 'fast'}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--user-name', 'alpha', '--city', 'alpha', '--mode', 'fast', '--color', 'alpha', '--size', 'alpha'], {}, {}, {'city': 'alpha'}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--city', 'alpha', '--color', 'alpha', '--user-name', 'alpha', '--mode', 'fast', '--size', 'alpha'], {}, {}, {}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--mode', 'fast', '--color', 'alpha', '--city', 'alpha', '--user-name', 'alpha', '--size', 'alpha'], {}, {'mode': 'fast'}, {'color': 'alpha', 'size': 'alpha'}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--user-name', 'alpha', '--city', 'alpha', '--size', 'alpha', '--color', 'alpha', '--mode', 'fast'], {}, {'user_name': 'alpha', 'city': 'alpha'}, {}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--mode', 'fast', '--color', 'alpha', '--user-name', 'alpha', '--city', 'alpha', '--size', 'alpha'], {}, {'city': 'alpha', 'size': 'alpha'}, {}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--user-name', 'alpha', '--color', 'alpha', '--size', 'alpha', '--mode', 'fast', '--city', 'alpha'], {}, {'mode': 'fast'}, {'user_name': 'alpha'}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--size', 'alpha', '--city', 'alpha', '--mode', 'fast', '--color', 'alpha', '--user-name', 'alpha'], {}, {'mode': 'fast'}, {'mode': 'fast'}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--user-name', 'alpha', '--city', 'alpha', '--color', 'alpha', '--mode', 'fast', '--size', 'alpha'], {}, {'city': 'alpha', 'mode': 'fast'}, {'user_name': 'alpha', 'city': 'alpha'}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--city', 'alpha', '--user-name', 'alpha', '--color', 'alpha', '--size', 'alpha', '--mode', 'fast'], {}, {'city': 'alpha'}, {'city': 'alpha'}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--user-name', 'alpha', '--color', 'alpha', '--mode', 'fast', '--city', 'alpha', '--size', 'alpha'], {}, {'user_name': 'alpha'}, {'size': 'alpha'}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--color', 'alpha', '--user-name', 'alpha', '--size', 'alpha', '--mode', 'fast', '--city', 'alpha'], {}, {'color': 'alpha'}, {}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--mode', 'fast', '--city', 'alpha', '--user-name', 'alpha', '--size', 'alpha', '--color', 'alpha'], {}, {'mode': 'fast', 'color': 'alpha'}, {'mode': 'fast'}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--city', 'alpha', '--size', 'alpha', '--color', 'alpha', '--mode', 'fast', '--user-name', 'alpha'], {}, {'size': 'alpha', 'mode': 'fast'}, {'color': 'alpha', 'user_name': 'alpha'}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--user-name', 'alpha', '--city', 'alpha', '--size', 'alpha', '--mode', 'fast', '--color', 'alpha'], {}, {'size': 'alpha', 'mode': 'fast'}, {}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--mode', 'fast', '--color', 'alpha', '--city', 'alpha', '--size', 'alpha', '--user-name', 'alpha'], {}, {'mode': 'fast', 'city': 'alpha'}, {'mode': 'fast', 'city': 'alpha'}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--mode', 'fast', '--color', 'alpha', '--user-name', 'alpha', '--size', 'alpha', '--city', 'alpha'], {}, {'color': 'alpha', 'city': 'alpha'}, {'color': 'alpha', 'user_name': 'alpha', 'city': 'alpha'}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--mode', 'fast', '--color', 'alpha', '--user-name', 'alpha', '--size', 'alpha', '--city', 'alpha'], {}, {'user_name': 'alpha', 'size': 'alpha', 'city': 'alpha'}, {'user_name': 'alpha'}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--color', 'alpha', '--city', 'alpha', '--size', 'alpha', '--mode', 'fast', '--user-name', 'alpha'], {}, {'size': 'alpha', 'mode': 'fast', 'user_name': 'alpha'}, {'mode': 'fast'}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--mode', 'fast', '--color', 'alpha', '--size', 'alpha', '--user-name', 'alpha', '--city', 'alpha'], {}, {'mode': 'fast', 'size': 'alpha'}, {'user_name': 'alpha', 'city': 'alpha'}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--user-name', 'alpha', '--size', 'alpha', '--color', 'alpha', '--city', 'alpha', '--mode', 'fast'], {}, {'color': 'alpha', 'city': 'alpha'}, {'city': 'alpha'}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--color', 'alpha', '--size', 'alpha', '--city', 'alpha', '--user-name', 'alpha', '--mode', 'fast'], {}, {'size': 'alpha', 'user_name': 'alpha'}, {'mode': 'fast'}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--color', 'alpha', '--mode', 'fast', '--city', 'alpha', '--size', 'alpha', '--user-name', 'alpha'], {}, {'size': 'alpha'}, {}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--city', 'alpha', '--color', 'alpha', '--mode', 'fast', '--user-name', 'alpha', '--size', 'alpha'], {}, {}, {}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--size', 'alpha', '--city', 'alpha', '--color', 'alpha', '--mode', 'fast', '--user-name', 'alpha'], {}, {'size': 'alpha', 'mode': 'fast'}, {'size': 'alpha', 'city': 'alpha', 'color': 'alpha'}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--mode', 'fast', '--color', 'alpha', '--city', 'alpha', '--size', 'alpha', '--user-name', 'alpha'], {}, {}, {'mode': 'fast'}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--user-name', 'alpha', '--size', 'alpha', '--color', 'alpha', '--mode', 'fast', '--city', 'alpha'], {}, {'size': 'alpha'}, {'user_name': 'alpha', 'color': 'alpha', 'mode': 'fast'}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--mode', 'fast', '--color', 'alpha', '--user-name', 'alpha', '--size', 'alpha', '--city', 'alpha'], {}, {'city': 'alpha'}, {'mode': 'fast', 'color': 'alpha'}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--mode', 'fast', '--color', 'alpha', '--size', 'alpha', '--user-name', 'alpha', '--city', 'alpha'], {}, {'size': 'alpha'}, {'color': 'alpha', 'user_name': 'alpha'}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--color', 'alpha', '--mode', 'fast', '--city', 'alpha', '--user-name', 'alpha', '--size', 'alpha'], {}, {}, {'city': 'alpha'}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--user-name', 'alpha', '--color', 'alpha', '--mode', 'fast', '--city', 'alpha', '--size', 'alpha'], {}, {'city': 'alpha', 'size': 'alpha'}, {'color': 'alpha', 'mode': 'fast'}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--color', 'alpha', '--mode', 'fast', '--city', 'alpha', '--size', 'alpha', '--user-name', 'alpha'], {}, {'city': 'alpha'}, {'user_name': 'alpha'}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--city', 'alpha', '--mode', 'fast', '--user-name', 'alpha', '--color', 'alpha', '--size', 'alpha'], {}, {'user_name': 'alpha'}, {'city': 'alpha'}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--mode', 'fast', '--city', 'alpha', '--size', 'alpha', '--color', 'alpha', '--user-name', 'alpha'], {}, {'mode': 'fast'}, {'city': 'alpha', 'color': 'alpha'}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--mode', 'fast', '--user-name', 'alpha', '--color', 'alpha', '--size', 'alpha', '--city', 'alpha'], {}, {}, {'mode': 'fast', 'color': 'alpha', 'city': 'alpha'}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--user-name', 'alpha', '--city', 'alpha', '--size', 'alpha', '--mode', 'fast', '--color', 'alpha'], {}, {'city': 'alpha', 'size': 'alpha'}, {}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--user-name', 'alpha', '--color', 'alpha', '--mode', 'fast', '--size', 'alpha', '--city', 'alpha'], {}, {}, {'user_name': 'alpha', 'mode': 'fast'}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
    (['--city', 'alpha', '--size', 'alpha', '--user-name', 'alpha', '--mode', 'fast', '--color', 'alpha'], {}, {'size': 'alpha', 'user_name': 'alpha', 'color': 'alpha'}, {}, ["user_name='alpha'", "city='alpha'", "color='alpha'", "size='alpha'", "mode='fast'"]),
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
