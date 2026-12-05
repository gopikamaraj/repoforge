"""Feature tests: error messages name the env var derived from ``auto_envvar_prefix``.

When ``show_envvar=True`` and the option reads an environment variable derived from the
context's ``auto_envvar_prefix``, error messages must name that variable, exactly as the help
page does. Only click's public API is used. These tests are uploaded to the verifier and are
never visible to the agent.
"""

import click
from click.testing import CliRunner


def port_cli(**option_kwargs):
    option_kwargs = {"type": int, "required": True, "show_envvar": True, **option_kwargs}

    @click.command()
    @click.option("--port", **option_kwargs)
    def cli(port):
        click.echo(f"port={port}")

    return cli


def run(cli, args, prefix="MYAPP", env=None):
    kwargs = {} if prefix is None else {"auto_envvar_prefix": prefix}
    return CliRunner().invoke(cli, args, env=env, **kwargs)


# --- the fix ---------------------------------------------------------------------------


def test_missing_option_names_derived_envvar():
    result = run(port_cli(), [])
    assert result.exit_code == 2
    assert "Error: Missing option '--port' (env var: 'MYAPP_PORT')." in result.output


def test_invalid_value_names_derived_envvar():
    result = run(port_cli(), ["--port", "abc"])
    assert result.exit_code == 2
    assert "Error: Invalid value for '--port' (env var: 'MYAPP_PORT'): 'abc' is not a valid integer." in result.output


def test_invalid_value_read_from_the_envvar():
    result = run(port_cli(), [], env={"MYAPP_PORT": "abc"})
    assert result.exit_code == 2
    assert "Error: Invalid value for '--port' (env var: 'MYAPP_PORT'): 'abc' is not a valid integer." in result.output


def test_bad_parameter_from_callback_names_derived_envvar():
    def even(ctx, param, value):
        if value % 2:
            raise click.BadParameter("must be even")
        return value

    result = run(port_cli(callback=even), ["--port", "3"])
    assert result.exit_code == 2
    assert "Error: Invalid value for '--port' (env var: 'MYAPP_PORT'): must be even\n" in result.output


def test_error_uses_the_name_the_help_page_shows():
    cli = port_cli()
    help_result = run(cli, ["--help"])
    assert "env var: MYAPP_PORT" in help_result.output
    assert "(env var: 'MYAPP_PORT')" in run(cli, []).output


def test_dashes_in_option_and_prefix_become_underscores():
    result = run(port_cli(), [], prefix="my-app")
    assert "Error: Missing option '--port' (env var: 'MY_APP_PORT')." in result.output

    @click.command()
    @click.option("--max-retries", type=int, required=True, show_envvar=True)
    def cli(max_retries):
        pass

    result = run(cli, [])
    assert "Error: Missing option '--max-retries' (env var: 'MYAPP_MAX_RETRIES')." in result.output


def test_custom_parameter_name_is_used():
    @click.command()
    @click.option("--port", "listen_port", type=int, required=True, show_envvar=True)
    def cli(listen_port):
        pass

    result = run(cli, [])
    assert "Error: Missing option '--port' (env var: 'MYAPP_LISTEN_PORT')." in result.output


def test_nested_group_uses_the_subcommand_prefix():
    @click.group()
    def cli():
        pass

    @cli.command()
    @click.option("--port", type=int, required=True, show_envvar=True)
    def serve(port):
        pass

    help_result = run(cli, ["serve", "--help"])
    assert "env var: MYAPP_SERVE_PORT" in help_result.output
    result = run(cli, ["serve"])
    assert result.exit_code == 2
    assert "Error: Missing option '--port' (env var: 'MYAPP_SERVE_PORT')." in result.output
    result = run(cli, ["serve", "--port", "x"])
    assert "Error: Invalid value for '--port' (env var: 'MYAPP_SERVE_PORT'): 'x' is not a valid integer." in result.output


def test_get_error_hint_with_context():
    option = click.Option(["--port"], show_envvar=True)
    ctx = click.Context(click.Command("cli", params=[option]), auto_envvar_prefix="MYAPP")
    assert option.get_error_hint(ctx) == "'--port' (env var: 'MYAPP_PORT')"


# --- unchanged behaviour (guards) --------------------------------------------------------


def test_explicit_envvar_wins_over_derived_name():
    result = run(port_cli(envvar="PORT"), [])
    assert "Error: Missing option '--port' (env var: 'PORT')." in result.output
    assert "MYAPP_PORT" not in result.output


def test_explicit_envvar_list_unchanged():
    result = run(port_cli(envvar=["PORT", "APP_PORT"]), [])
    assert "Error: Missing option '--port' (env var: 'PORT', 'APP_PORT')." in result.output


def test_show_envvar_false_has_no_hint():
    result = run(port_cli(show_envvar=False), [])
    assert "Error: Missing option '--port'." in result.output
    assert "env var" not in result.output


def test_allow_from_autoenv_false_has_no_hint():
    result = run(port_cli(allow_from_autoenv=False), [])
    assert "Error: Missing option '--port'." in result.output
    assert "env var" not in result.output


def test_no_prefix_has_no_hint():
    result = run(port_cli(), [], prefix=None)
    assert "Error: Missing option '--port'." in result.output
    assert "env var" not in result.output


def test_get_error_hint_without_context_unchanged():
    option = click.Option(["--port"], show_envvar=True)
    assert option.get_error_hint(None) == "'--port'"
