"""Feature tests for ``conflicts_with`` on click options (mutually exclusive options).

Only click's public API is used. These tests are uploaded to the verifier and are
never visible to the agent.
"""

import pytest

import click
from click.testing import CliRunner


def make_cli(json_kwargs=None, yaml_kwargs=None, **command_kwargs):
    json_kwargs = {"is_flag": True, "conflicts_with": ["yaml"], **(json_kwargs or {})}
    yaml_kwargs = {"is_flag": True, **(yaml_kwargs or {})}

    @click.command(**command_kwargs)
    @click.option("--json", "json_", **json_kwargs)
    @click.option("--yaml", **yaml_kwargs)
    def cli(json_, yaml):
        click.echo(f"json={json_!r} yaml={yaml!r}")

    return cli


def conflict_message(first="'--json'", second="'--yaml'"):
    return f"Error: Option {first} cannot be used together with option {second}."


# --- explicit command-line use -------------------------------------------------


def test_both_on_command_line_is_usage_error():
    result = CliRunner().invoke(make_cli(), ["--json", "--yaml"])
    assert result.exit_code == 2
    assert conflict_message() in result.output
    assert "Usage:" in result.output
    assert "json=" not in result.output


def test_order_on_command_line_does_not_change_message():
    result = CliRunner().invoke(make_cli(), ["--yaml", "--json"])
    assert result.exit_code == 2
    assert conflict_message() in result.output


def test_declared_on_later_option_only_is_symmetric():
    @click.command()
    @click.option("--json", "json_", is_flag=True)
    @click.option("--yaml", is_flag=True, conflicts_with=["json_"])
    def cli(json_, yaml):
        click.echo("ran")

    result = CliRunner().invoke(cli, ["--yaml", "--json"])
    assert result.exit_code == 2
    # Options are listed in declaration order, not in the order they were typed
    # and not by which side declared the conflict.
    assert conflict_message() in result.output


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        ([], "json=False yaml=False"),
        (["--json"], "json=True yaml=False"),
        (["--yaml"], "json=False yaml=True"),
    ],
)
def test_single_or_no_option_runs_normally(args, expected):
    result = CliRunner().invoke(make_cli(), args)
    assert result.exit_code == 0, result.output
    assert result.output.strip() == expected


def test_value_options_and_short_names_in_message():
    @click.command()
    @click.option("-o", "--output", conflicts_with=["dry_run"])
    @click.option("-n", "--dry-run", is_flag=True)
    def cli(output, dry_run):
        click.echo("ran")

    result = CliRunner().invoke(cli, ["-n", "-o", "out.txt"])
    assert result.exit_code == 2
    assert (
        "Error: Option '-o' / '--output' cannot be used together with option"
        " '-n' / '--dry-run'." in result.output
    )


def test_secondary_flag_counts_as_explicit_regardless_of_value():
    # --no-json was typed by the user, so it is explicit even though its value is False.
    @click.command()
    @click.option("--json/--no-json", "json_", default=False, conflicts_with="yaml")
    @click.option("--yaml", is_flag=True)
    def cli(json_, yaml):
        click.echo(f"json={json_!r} yaml={yaml!r}")

    result = CliRunner().invoke(cli, ["--no-json", "--yaml"])
    assert result.exit_code == 2
    assert conflict_message() in result.output


def test_multiple_and_count_options_conflict_when_given():
    @click.command()
    @click.option("--tag", multiple=True, conflicts_with=["verbose"])
    @click.option("-v", "--verbose", count=True)
    def cli(tag, verbose):
        click.echo(f"tag={tag!r} verbose={verbose!r}")

    runner = CliRunner()
    result = runner.invoke(cli, ["--tag", "a", "-vv"])
    assert result.exit_code == 2
    assert (
        "Error: Option '--tag' cannot be used together with option '-v' / '--verbose'."
        in result.output
    )

    ok = runner.invoke(cli, ["--tag", "a", "--tag", "b"])
    assert ok.exit_code == 0, ok.output
    assert ok.output.strip() == "tag=('a', 'b') verbose=0"


# --- where the value came from -------------------------------------------------


def test_environment_variable_counts_as_explicit():
    cli = make_cli(yaml_kwargs={"envvar": "APP_FORMAT_YAML"})
    result = CliRunner().invoke(cli, ["--json"], env={"APP_FORMAT_YAML": "1"})
    assert result.exit_code == 2
    assert conflict_message() in result.output


def test_auto_envvar_prefix_counts_as_explicit():
    result = CliRunner().invoke(
        make_cli(),
        ["--json"],
        env={"APP_YAML": "true"},
        auto_envvar_prefix="APP",
    )
    assert result.exit_code == 2
    assert conflict_message() in result.output


def test_both_from_environment_conflict():
    cli = make_cli(
        json_kwargs={"envvar": "APP_JSON"}, yaml_kwargs={"envvar": "APP_YAML"}
    )
    result = CliRunner().invoke(cli, [], env={"APP_JSON": "1", "APP_YAML": "1"})
    assert result.exit_code == 2
    assert conflict_message() in result.output


def test_default_value_never_conflicts():
    cli = make_cli(yaml_kwargs={"default": True})
    result = CliRunner().invoke(cli, ["--json"])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == "json=True yaml=True"


def test_default_map_never_conflicts():
    cli = make_cli(context_settings={"default_map": {"yaml": True}})
    result = CliRunner().invoke(cli, ["--json"])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == "json=True yaml=True"


def test_prompted_value_never_conflicts():
    @click.command()
    @click.option("--json", "json_", is_flag=True, conflicts_with=["name"])
    @click.option("--name", prompt=True)
    def cli(json_, name):
        click.echo(f"json={json_!r} name={name!r}")

    result = CliRunner().invoke(cli, ["--json"], input="bob\n")
    assert result.exit_code == 0, result.output
    assert "json=True name='bob'" in result.output


# --- declaration rules --------------------------------------------------------


def test_single_string_is_one_name():
    @click.command()
    @click.option("--json", "json_", is_flag=True, conflicts_with="yaml")
    @click.option("--yaml", is_flag=True)
    def cli(json_, yaml):
        pass

    result = CliRunner().invoke(cli, ["--json", "--yaml"])
    assert result.exit_code == 2
    assert conflict_message() in result.output


def test_conflicts_are_not_transitive():
    @click.command()
    @click.option("--a", is_flag=True, conflicts_with=["b", "c"])
    @click.option("--b", is_flag=True)
    @click.option("--c", is_flag=True)
    def cli(a, b, c):
        click.echo(f"a={a} b={b} c={c}")

    result = CliRunner().invoke(cli, ["--b", "--c"])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == "a=False b=True c=True"


def test_first_conflicting_pair_in_declaration_order_is_reported():
    @click.command()
    @click.option("--a", is_flag=True)
    @click.option("--b", is_flag=True, conflicts_with=["d"])
    @click.option("--c", is_flag=True, conflicts_with=["a"])
    @click.option("--d", is_flag=True)
    def cli(a, b, c, d):
        pass

    result = CliRunner().invoke(cli, ["--d", "--c", "--b", "--a"])
    assert result.exit_code == 2
    assert conflict_message("'--a'", "'--c'") in result.output


def test_callback_does_not_run_on_conflict():
    calls = []

    @click.command()
    @click.option("--json", "json_", is_flag=True, conflicts_with=["yaml"])
    @click.option("--yaml", is_flag=True)
    def cli(json_, yaml):
        calls.append((json_, yaml))

    CliRunner().invoke(cli, ["--json", "--yaml"])
    assert calls == []


@pytest.mark.parametrize("bad", [["nope"], ["json_"], ["path"]])
def test_invalid_conflict_name_raises_type_error(bad):
    @click.command()
    @click.option("--json", "json_", is_flag=True, conflicts_with=bad)
    @click.option("--yaml", is_flag=True)
    @click.argument("path", required=False)
    def cli(json_, yaml, path):
        pass

    # Raised even when neither option is used: it is a programming error.
    result = CliRunner().invoke(cli, [])
    assert isinstance(result.exception, TypeError), result.output


def test_conflict_inside_group_subcommand():
    @click.group()
    @click.option("--json", "json_", is_flag=True)
    def cli(json_):
        pass

    @cli.command()
    @click.option("--json", "json_", is_flag=True, conflicts_with=["yaml"])
    @click.option("--yaml", is_flag=True)
    def show(json_, yaml):
        click.echo("shown")

    runner = CliRunner()
    # Same name on the group and the subcommand: different commands, no conflict.
    ok = runner.invoke(cli, ["--json", "show", "--yaml"])
    assert ok.exit_code == 0, ok.output
    assert ok.output.strip() == "shown"

    bad = runner.invoke(cli, ["show", "--json", "--yaml"])
    assert bad.exit_code == 2
    assert conflict_message() in bad.output
    assert "Usage: cli show" in bad.output


# --- integration with the rest of click -----------------------------------------


def test_help_still_works_with_conflicting_options():
    result = CliRunner().invoke(make_cli(), ["--json", "--yaml", "--help"])
    assert result.exit_code == 0, result.output
    assert "--json" in result.output and "--yaml" in result.output


def test_resilient_parsing_skips_the_check():
    ctx = make_cli().make_context("cli", ["--json", "--yaml"], resilient_parsing=True)
    assert ctx.params["json_"] is True
    assert ctx.params["yaml"] is True


def test_make_context_raises_usage_error():
    with pytest.raises(click.UsageError) as exc_info:
        make_cli().make_context("cli", ["--json", "--yaml"])
    assert exc_info.value.exit_code == 2
    assert "cannot be used together with" in exc_info.value.format_message()


def test_info_dict_lists_conflicts_only_when_declared():
    with_conflicts = click.Option(["--json"], is_flag=True, conflicts_with=["yaml", "xml"])
    single = click.Option(["--json"], is_flag=True, conflicts_with="yaml")
    plain = click.Option(["--yaml"], is_flag=True)

    assert with_conflicts.to_info_dict()["conflicts_with"] == ["yaml", "xml"]
    assert single.to_info_dict()["conflicts_with"] == ["yaml"]
    assert "conflicts_with" not in plain.to_info_dict()
