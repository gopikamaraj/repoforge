"""Feature tests: repeatable options (``multiple=True``) show ``...`` after their metavar.

Only click's public API is used. These tests are uploaded to the verifier and are
never visible to the agent.
"""

import click
from click.testing import CliRunner


def help_spec(*decls, **kwargs):
    """The left column of the option's help row, as the help page prints it."""
    option = click.Option(list(decls), **kwargs)
    ctx = click.Context(click.Command("cli", params=[option]))
    return option.get_help_record(ctx)[0]


def metavar(*decls, **kwargs):
    option = click.Option(list(decls), **kwargs)
    ctx = click.Context(click.Command("cli", params=[option]))
    return option.make_metavar(ctx)


def help_output(*params):
    command = click.Command("cli", params=list(params), callback=lambda **kw: None)
    result = CliRunner().invoke(command, ["--help"])
    assert result.exit_code == 0, result.output
    return result.output


# --- repeatable options gain one ellipsis ----------------------------------------------


def test_repeatable_option_help_page_shows_ellipsis():
    output = help_output(click.Option(["--name"], multiple=True, help="A name."))
    assert "--name TEXT...  A name." in output


def test_repeatable_option_help_spec_exact():
    assert help_spec("--name", multiple=True) == "--name TEXT..."
    assert help_spec("-n", "--count", type=int, multiple=True) == "-n, --count INTEGER..."


def test_repeatable_choice_option():
    assert help_spec("--mode", type=click.Choice(["fast", "slow"]), multiple=True) == "--mode [fast|slow]..."


def test_explicit_metavar_gets_ellipsis():
    assert help_spec("--tag", metavar="NAME", multiple=True) == "--tag NAME..."
    output = help_output(click.Option(["--tag"], metavar="NAME", multiple=True, help="Tag it."))
    assert "--tag NAME...  Tag it." in output


def test_explicit_metavar_with_nargs_gets_ellipsis():
    assert help_spec("--pt", metavar="X Y", nargs=2, multiple=True) == "--pt X Y..."


def test_make_metavar_returns_ellipsis_form():
    assert metavar("--name", multiple=True) == "TEXT..."
    assert metavar("--tag", metavar="NAME", multiple=True) == "NAME..."
    assert metavar("--mode", type=click.Choice(["a", "b"]), multiple=True) == "[a|b]..."


# --- never more than one ellipsis ------------------------------------------------------


def test_explicit_metavar_ending_in_ellipsis_is_not_doubled():
    assert help_spec("--item", metavar="ITEM...", multiple=True) == "--item ITEM..."
    assert metavar("--item", metavar="ITEM...", multiple=True) == "ITEM..."


def test_nargs_and_multiple_have_single_ellipsis():
    assert help_spec("--point", type=float, nargs=2, multiple=True) == "--point FLOAT..."
    assert metavar("--point", type=float, nargs=2, multiple=True) == "FLOAT..."


# --- everything else is unchanged ------------------------------------------------------


def test_single_value_option_unchanged():
    assert help_spec("--name") == "--name TEXT"
    assert help_spec("--tag", metavar="NAME") == "--tag NAME"
    assert help_spec("--mode", type=click.Choice(["fast", "slow"])) == "--mode [fast|slow]"


def test_nargs_without_multiple_unchanged():
    assert help_spec("--point", type=float, nargs=2) == "--point FLOAT..."
    assert help_spec("--pt", metavar="X Y", nargs=2) == "--pt X Y"


def test_repeatable_flags_and_counters_unchanged():
    assert help_spec("--verbose", is_flag=True, multiple=True) == "--verbose"
    assert help_spec("-v", count=True) == "-v"
    assert help_spec("--shout/--no-shout", multiple=True) == "--shout / --no-shout"
    output = help_output(click.Option(["--verbose"], is_flag=True, multiple=True, help="Louder."))
    assert "--verbose  Louder." in output
    assert "--verbose..." not in output


def test_arguments_unchanged():
    files = click.Argument(["files"], nargs=-1)
    output = help_output(files)
    assert "Usage: cli [OPTIONS] [FILES]..." in output
    required = click.Argument(["src"], nargs=-1, required=True)
    assert "Usage: cli [OPTIONS] SRC..." in help_output(required)


def test_values_are_still_collected():
    @click.command()
    @click.option("--tag", metavar="NAME", multiple=True)
    def cli(tag):
        click.echo(repr(tag))

    result = CliRunner().invoke(cli, ["--tag", "a", "--tag", "b"])
    assert result.exit_code == 0, result.output
    assert result.output == "('a', 'b')\n"
