import pytest
import click
import click.testing


def rule(rule_id, kind):
    """RepoForge coverage tag: the contract rule and case kind this test pins (checked statically)."""

    def tag(fn):
        fn.repoforge_rules = getattr(fn, "repoforge_rules", ()) + ((rule_id, kind),)
        return fn

    return tag


@rule("*", "guard")
def test_guard_cli_runner_invoke_success():
    @click.command()
    def cmd():
        click.echo("all good")

    runner = click.testing.CliRunner()
    res = runner.invoke(cmd)
    assert res.exit_code == 0
    assert res.output == "all good\n"
    assert res.exception is None


@rule("*", "guard")
def test_guard_cli_runner_invoke_exception():
    @click.command()
    def cmd():
        raise ValueError("guard error")

    runner = click.testing.CliRunner()
    res = runner.invoke(cmd)
    assert res.exit_code == 1
    assert isinstance(res.exception, ValueError)


@rule("R1", "boundary")
def test_format_result_no_exception_no_output():
    runner = click.testing.CliRunner()
    result = click.testing.Result(
        runner=runner,
        stdout_bytes=b"",
        stderr_bytes=b"",
        output_bytes=b"",
        return_value=None,
        exit_code=0,
        exception=None,
    )
    expected = "Exit code: 0\nException: None\nOutput: (no output)"
    assert click.testing.format_result(result) == expected


@rule("R1", "normal")
def test_format_result_no_exception_with_output():
    runner = click.testing.CliRunner()
    result = click.testing.Result(
        runner=runner,
        stdout_bytes=b"hello world\n",
        stderr_bytes=b"",
        output_bytes=b"hello world\n",
        return_value=None,
        exit_code=0,
        exception=None,
    )
    expected = "Exit code: 0\nException: None\nOutput:\nhello world\n"
    assert click.testing.format_result(result) == expected


@rule("R1", "normal")
def test_format_result_exception_with_message_no_output():
    runner = click.testing.CliRunner()
    exc = ValueError("bad input provided")
    result = click.testing.Result(
        runner=runner,
        stdout_bytes=b"",
        stderr_bytes=b"",
        output_bytes=b"",
        return_value=None,
        exit_code=1,
        exception=exc,
    )
    expected = "Exit code: 1\nException: ValueError: bad input provided\nOutput: (no output)"
    assert click.testing.format_result(result) == expected


@rule("R1", "normal")
def test_format_result_exception_with_message_and_output():
    runner = click.testing.CliRunner()
    exc = RuntimeError("task failed")
    result = click.testing.Result(
        runner=runner,
        stdout_bytes=b"step 1 complete\n",
        stderr_bytes=b"",
        output_bytes=b"step 1 complete\n",
        return_value=None,
        exit_code=1,
        exception=exc,
    )
    expected = "Exit code: 1\nException: RuntimeError: task failed\nOutput:\nstep 1 complete\n"
    assert click.testing.format_result(result) == expected


@rule("R1", "boundary")
def test_format_result_exception_empty_message_no_output():
    runner = click.testing.CliRunner()
    exc = RuntimeError()
    assert str(exc) == ""
    result = click.testing.Result(
        runner=runner,
        stdout_bytes=b"",
        stderr_bytes=b"",
        output_bytes=b"",
        return_value=None,
        exit_code=1,
        exception=exc,
    )
    expected = "Exit code: 1\nException: RuntimeError\nOutput: (no output)"
    assert click.testing.format_result(result) == expected


@rule("R1", "boundary")
def test_format_result_exception_empty_message_with_output():
    runner = click.testing.CliRunner()
    exc = Exception()
    assert str(exc) == ""
    result = click.testing.Result(
        runner=runner,
        stdout_bytes=b"processing\n",
        stderr_bytes=b"",
        output_bytes=b"processing\n",
        return_value=None,
        exit_code=1,
        exception=exc,
    )
    expected = "Exit code: 1\nException: Exception\nOutput:\nprocessing\n"
    assert click.testing.format_result(result) == expected


@rule("R1", "boundary")
def test_format_result_non_zero_exit_code_without_exception():
    runner = click.testing.CliRunner()
    result = click.testing.Result(
        runner=runner,
        stdout_bytes=b"",
        stderr_bytes=b"",
        output_bytes=b"",
        return_value=None,
        exit_code=127,
        exception=None,
    )
    expected = "Exit code: 127\nException: None\nOutput: (no output)"
    assert click.testing.format_result(result) == expected


@rule("R1", "boundary")
def test_format_result_whitespace_only_output():
    runner = click.testing.CliRunner()
    result = click.testing.Result(
        runner=runner,
        stdout_bytes=b"\n",
        stderr_bytes=b"",
        output_bytes=b"\n",
        return_value=None,
        exit_code=0,
        exception=None,
    )
    expected = "Exit code: 0\nException: None\nOutput:\n\n"
    assert click.testing.format_result(result) == expected


@rule("R1", "normal")
def test_format_result_invoked_command_success():
    @click.command()
    def cli():
        click.echo("hello from cli")

    runner = click.testing.CliRunner()
    result = runner.invoke(cli)
    expected = "Exit code: 0\nException: None\nOutput:\nhello from cli\n"
    assert click.testing.format_result(result) == expected


@rule("R1", "normal")
def test_format_result_invoked_command_exception():
    @click.command()
    def cli():
        raise ValueError("boom")

    runner = click.testing.CliRunner()
    result = runner.invoke(cli)
    expected = "Exit code: 1\nException: ValueError: boom\nOutput: (no output)"
    assert click.testing.format_result(result) == expected
