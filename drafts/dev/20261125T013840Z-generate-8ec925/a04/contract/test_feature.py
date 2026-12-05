import pytest
import click
from click.testing import CliRunner


def rule(rule_id, kind):
    """RepoForge coverage tag: the contract rule and case kind this test pins (checked statically)."""

    def tag(fn):
        fn.repoforge_rules = getattr(fn, "repoforge_rules", ()) + ((rule_id, kind),)
        return fn

    return tag


@click.command()
def hello():
    click.echo("hello")

@click.command()
@click.argument("val")
def echo_val(val):
    click.echo(val)

@click.command()
@click.argument("arg1")
@click.argument("arg2")
def two_args(arg1, arg2):
    click.echo(f"{arg1} {arg2}")

@rule("*", "guard")
def test_existing_shell_behavior_with_list():
    runner = CliRunner()
    result = runner.invoke(hello, args=[])
    assert result.exit_code == 0
    assert result.output == "hello\n"

@rule("*", "guard")
def test_existing_shell_behavior_with_string():
    runner = CliRunner()
    result = runner.invoke(hello, args="")
    assert result.exit_code == 0
    assert result.output == "hello\n"

@rule("R1", "normal")
def test_parsing_mode_shell_with_quotes():
    runner = CliRunner()
    # In shell mode, 'quoted string' should be one arg
    result = runner.invoke(echo_val, args='"quoted string"', parsing_mode='shell')
    assert result.exit_code == 0
    assert result.output == "quoted string\n"

@rule("R1", "normal")
def test_parsing_mode_literal_with_spaces():
    runner = CliRunner()
    # In literal mode, 'a b' is treated as a single argument
    result = runner.invoke(echo_val, args='a b', parsing_mode='literal')
    assert result.exit_code == 0
    assert result.output == "a b\n"

@rule("R1", "normal")
def test_parsing_mode_literal_with_quotes():
    runner = CliRunner()
    # In literal mode, quotes are part of the string
    result = runner.invoke(echo_val, args='"quoted string"', parsing_mode='literal')
    assert result.exit_code == 0
    assert result.output == '"quoted string"\n'

@rule("R1", "boundary")
def test_parsing_mode_literal_empty_string():
    runner = CliRunner()
    result = runner.invoke(echo_val, args='', parsing_mode='literal')
    assert result.exit_code == 0
    assert result.output == "\n"

@rule("R1", "boundary")
def test_parsing_mode_shell_empty_string():
    runner = CliRunner()
    result = runner.invoke(echo_val, args='', parsing_mode='shell')
    # Shell parsing of empty string usually results in no args, 
    # but echo_val requires 1 arg. Click should raise UsageError.
    assert result.exit_code != 0

@rule("R1", "invalid")
def test_parsing_mode_shell_with_multiple_args():
    runner = CliRunner()
    # shell mode: 'a b' -> arg1='a', arg2='b'
    result = runner.invoke(two_args, args='a b', parsing_mode='shell')
    assert result.exit_code == 0
    assert result.output == "a b\n"

@rule("R1", "interaction")
def test_parsing_mode_literal_with_multiple_args_fails():
    runner = CliRunner()
    # literal mode: 'a b' -> arg1='a b', arg2=missing
    result = runner.invoke(two_args, args='a b', parsing_mode='literal')
    assert result.exit_code != 0

@rule("R2", "normal")
def test_parsing_mode_invalid_value_raises_error():
    runner = CliRunner()
    with pytest.raises(ValueError, match='invalid parsing_mode: must be one of shell, literal'):
        runner.invoke(hello, args=[], parsing_mode='invalid')

@rule("R2", "invalid")
def test_parsing_mode_none_raises_error():
    runner = CliRunner()
    with pytest.raises(ValueError, match='invalid parsing_mode: must be one of shell, literal'):
        runner.invoke(hello, args=[], parsing_mode=None)

@rule("R2", "interaction")
def test_parsing_mode_invalid_with_other_params():
    runner = CliRunner()
    with pytest.raises(ValueError, match='invalid parsing_mode: must be one of shell, literal'):
        runner.invoke(hello, args=[], input="", env={}, parsing_mode='wrong')
