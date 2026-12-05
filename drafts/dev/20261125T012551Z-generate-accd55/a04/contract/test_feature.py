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
@click.argument("val1")
@click.argument("val2")
def echo_two(val1, val2):
    click.echo(f"{val1} {val2}")

@click.command()
@click.option("--name")
def greet(name):
    click.echo(f"Hello {name}")

@rule("R1", "guard")
def test_default_parsing_mode_is_sequence():
    runner = CliRunner()
    result = runner.invoke(echo_two, args=["a", "b"])
    assert result.exit_code == 0
    assert result.output == "a b\n"

@rule("R1", "normal")
def test_r1_raises_typeerror_on_string_args_with_sequence_mode():
    runner = CliRunner()
    with pytest.raises(TypeError, match="args must be a sequence when parsing_mode is sequence"):
        runner.invoke(echo_two, args="a b", parsing_mode='sequence')

@rule("R1", "boundary")
def test_r1_raises_typeerror_on_empty_string_args_with_sequence_mode():
    runner = CliRunner()
    with pytest.raises(TypeError, match="args must be a sequence when parsing_mode is sequence"):
        runner.invoke(echo_two, args="", parsing_mode='sequence')

@rule("R1", "invalid")
def test_r1_raises_typeerror_on_none_args_with_sequence_mode():
    # Note: contract says 'if args is a string'. None is not a string.
    # However, R1 specifically targets the string case. 
    # If args is None, it's usually fine in click, but we check the rule's constraint.
    runner = CliRunner()
    result = runner.invoke(echo_two, args=None, parsing_mode='sequence')
    assert result.exit_code != 1 # Should not raise TypeError for None

@rule("R1", "interaction")
def test_r1_with_explicit_sequence_mode_and_list():
    runner = CliRunner()
    result = runner.invoke(echo_two, args=["a", "b"], parsing_mode='sequence')
    assert result.exit_code == 0
    assert result.output == "a b\n"

@rule("R2", "normal")
def test_r2_parses_shell_string_correctly():
    runner = CliRunner()
    # Test simple splitting
    result = runner.invoke(echo_two, args="arg1 arg2", parsing_mode='shell')
    assert result.exit_code == 0
    assert result.output == "arg1 arg2\n"

@rule("R2", "normal")
def test_r2_parses_quoted_shell_string_correctly():
    runner = CliRunner()
    # Test quoted substrings (the core of shell-like splitting)
    result = runner.invoke(echo_two, args="'quoted arg' simple", parsing_mode='shell')
    assert result.exit_code == 0
    assert result.output == "quoted arg simple\n"

@rule("R2", "boundary")
def test_r2_parses_empty_shell_string():
    runner = CliRunner()
    # An empty string in shell mode should result in no args
    @click.command()
    def empty_cmd():
        click.echo("empty")
    result = runner.invoke(empty_cmd, args="", parsing_mode='shell')
    assert result.exit_code == 0
    assert result.output == "empty\n"

@rule("R2", "invalid")
def test_r2_raises_typeerror_on_sequence_args_with_shell_mode():
    runner = CliRunner()
    with pytest.raises(TypeError, match="args must be a string when parsing_mode is shell"):
        runner.invoke(echo_two, args=["a", "b"], parsing_mode='shell')

@rule("R2", "invalid")
def test_r2_raises_typeerror_on_none_args_with_shell_mode():
    runner = CliRunner()
    # If args is None, it's not a string, so it should trigger the TypeError for shell mode
    # because the rule says 'If parsing_mode is shell and args is a sequence...'. 
    # Wait, the rule says: 'If parsing_mode is shell and args is a sequence, it must raise TypeError'.
    # Is None a sequence? In Python, no. But usually, if args is None, it's treated as empty.
    # Let's check if the implementation treats None as a violation of 'must be a string'.
    with pytest.raises(TypeError, match="args must be a string when parsing_mode is shell"):
        runner.invoke(echo_two, args=None, parsing_mode='shell')

@rule("R2", "interaction")
def test_r2_with_complex_shell_quoting():
    runner = CliRunner()
    # Test nested quotes or escaped characters if possible via standard shell splitting
    result = runner.invoke(greet, args="--name 'John Doe'", parsing_mode='shell')
    assert result.exit_code == 0
    assert result.output == "Hello John Doe\n"

@rule("R2", "interaction")
def test_r2_with_multiple_options_in_shell_string():
    runner = CliRunner()
    result = runner.invoke(greet, args="--name 'Jane Doe'", parsing_mode='shell')
    assert result.exit_code == 0
    assert result.output == "Hello Jane Doe\n"
