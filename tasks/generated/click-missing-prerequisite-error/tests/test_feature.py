import collections.abc as cabc
import pytest
import click
from click.testing import CliRunner


def rule(rule_id, kind):
    """RepoForge coverage tag: the contract rule and case kind this test pins (checked statically)."""

    def tag(fn):
        fn.repoforge_rules = getattr(fn, "repoforge_rules", ()) + ((rule_id, kind),)
        return fn

    return tag


@rule("*", "guard")
def test_guard_usage_error():
    err = click.UsageError("invalid option")
    assert isinstance(err, click.ClickException)
    assert err.format_message() == "invalid option"
    assert err.exit_code == 2

@rule("*", "guard")
def test_guard_cli_runner_success():
    runner = CliRunner()

    @click.command()
    @click.option("--name", default="world")
    def greet(name):
        click.echo(f"Hello, {name}!")

    result = runner.invoke(greet, ["--name", "Alice"])
    assert result.exit_code == 0
    assert result.output == "Hello, Alice!\n"

@rule("R1", "normal")
def test_missing_prerequisite_inheritance():
    assert issubclass(click.MissingPrerequisite, click.UsageError)
    exc = click.MissingPrerequisite("--format", "--output")
    assert isinstance(exc, click.UsageError)
    assert isinstance(exc, click.ClickException)

@rule("R1", "normal")
def test_missing_prerequisite_single_string_prereq():
    exc = click.MissingPrerequisite("--format", "--output")
    assert exc.param_name == "--format"
    assert exc.prerequisites == ("--output",)
    assert isinstance(exc.prerequisites, tuple)
    assert exc.ctx is None

@rule("R1", "normal")
def test_missing_prerequisite_sequence_prereq():
    exc_list = click.MissingPrerequisite("--format", ["--output", "--schema"])
    assert exc_list.param_name == "--format"
    assert exc_list.prerequisites == ("--output", "--schema")
    assert isinstance(exc_list.prerequisites, tuple)

    exc_tuple = click.MissingPrerequisite("--cert", ("--key",))
    assert exc_tuple.prerequisites == ("--key",)
    assert isinstance(exc_tuple.prerequisites, tuple)

@rule("R1", "normal")
def test_missing_prerequisite_ctx_storage():
    ctx = click.Context(click.Command("dummy"))
    exc = click.MissingPrerequisite("--format", "--output", ctx=ctx)
    assert exc.ctx is ctx

@rule("R1", "invalid")
def test_missing_prerequisite_empty_string_raises():
    with pytest.raises(ValueError) as exc_info:
        click.MissingPrerequisite("--format", "")
    assert str(exc_info.value) == "At least one prerequisite must be provided."

@rule("R1", "invalid")
def test_missing_prerequisite_empty_list_raises():
    with pytest.raises(ValueError) as exc_info:
        click.MissingPrerequisite("--format", [])
    assert str(exc_info.value) == "At least one prerequisite must be provided."

@rule("R1", "invalid")
def test_missing_prerequisite_empty_tuple_raises():
    with pytest.raises(ValueError) as exc_info:
        click.MissingPrerequisite("--format", ())
    assert str(exc_info.value) == "At least one prerequisite must be provided."

@rule("R2", "normal")
def test_missing_prerequisite_default_message_single():
    exc = click.MissingPrerequisite("--format", "--output")
    assert exc.message == "Missing prerequisite for '--format': --output"
    assert exc.format_message() == "Missing prerequisite for '--format': --output"

@rule("R2", "normal")
def test_missing_prerequisite_default_message_multiple():
    exc = click.MissingPrerequisite("--format", ["--output", "--key", "--cert"])
    assert exc.message == "Missing prerequisite for '--format': --output, --key, --cert"
    assert exc.format_message() == "Missing prerequisite for '--format': --output, --key, --cert"

@rule("R2", "normal")
def test_missing_prerequisite_format_message_returns_message():
    exc = click.MissingPrerequisite("param", ("dep1", "dep2"))
    assert exc.format_message() == exc.message

@rule("R2", "invalid")
def test_missing_prerequisite_custom_message():
    custom = "You cannot specify --format without specifying --output first."
    exc = click.MissingPrerequisite("--format", "--output", message=custom)
    assert exc.message == custom
    assert exc.format_message() == custom

@rule("R2", "invalid")
def test_missing_prerequisite_empty_custom_message():
    exc = click.MissingPrerequisite("--format", "--output", message="")
    assert exc.message == ""
    assert exc.format_message() == ""

@rule("R1", "invalid")
@rule("R2", "invalid")
def test_missing_prerequisite_empty_prerequisites_error_text():
    with pytest.raises(ValueError) as exc_info:
        click.MissingPrerequisite("--opt", [] , message="custom")
    assert str(exc_info.value) == "At least one prerequisite must be provided."

@rule("R1", "interaction")
def test_missing_prerequisite_cli_runner_exit_code():
    runner = CliRunner()

    @click.command()
    @click.option("--output")
    @click.option("--format")
    def cmd(output, format):
        if format and not output:
            raise click.MissingPrerequisite("--format", "--output")

    result = runner.invoke(cmd, ["--format", "json"])
    assert result.exit_code == 2

@rule("R1", "interaction")
def test_missing_prerequisite_cli_runner_ctx_passed():
    runner = CliRunner()

    @click.command()
    @click.option("--output")
    @click.option("--format")
    @click.pass_context
    def cmd(ctx, output, format):
        if format and not output:
            raise click.MissingPrerequisite("--format", "--output", ctx=ctx)

    result = runner.invoke(cmd, ["--format", "json"])
    assert result.exit_code == 2
    assert "Missing prerequisite for '--format': --output" in result.output

@rule("R2", "interaction")
def test_missing_prerequisite_cli_runner_message_in_output():
    runner = CliRunner()

    @click.command()
    @click.option("--cert")
    @click.option("--key")
    @click.option("--ca")
    def secure_cmd(cert, key, ca):
        if cert and (not key or not ca):
            raise click.MissingPrerequisite("--cert", ["--key", "--ca"])

    result = runner.invoke(secure_cmd, ["--cert", "cert.pem"])
    assert result.exit_code == 2
    assert "Missing prerequisite for '--cert': --key, --ca" in result.output

@rule("R2", "interaction")
def test_missing_prerequisite_cli_runner_custom_message_output():
    runner = CliRunner()

    @click.command()
    @click.option("--output")
    @click.option("--format")
    def cmd(output, format):
        if format and not output:
            raise click.MissingPrerequisite(
                "--format", "--output", message="Please supply --output when using --format"
            )

    result = runner.invoke(cmd, ["--format", "json"])
    assert result.exit_code == 2
    assert "Please supply --output when using --format" in result.output
