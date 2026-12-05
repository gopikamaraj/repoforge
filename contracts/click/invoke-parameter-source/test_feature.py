"""Feature tests: ``Context.get_parameter_source`` inside commands run by ``ctx.invoke`` / ``ctx.forward``.

Only click's public API is used. These tests are uploaded to the verifier and are
never visible to the agent.
"""

import click
from click.core import ParameterSource
from click.testing import CliRunner

PS = ParameterSource


def make_cli(dist_body, dist_option=True, **dist_option_kwargs):
    """A group with ``target`` (records what it sees) and ``dist`` (calls dist_body(ctx))."""
    seen = []

    @click.group()
    def cli():
        pass

    @cli.command()
    @click.option("--count", type=int, default=1)
    @click.option("--name", default="x")
    @click.pass_context
    def target(ctx, count, name):
        seen.append((count, ctx.get_parameter_source("count"), name, ctx.get_parameter_source("name")))

    def dist(ctx, **kwargs):
        dist_body(ctx, target)

    dist = click.pass_context(dist)
    if dist_option:
        dist = click.option("--count", type=int, default=1, **dist_option_kwargs)(dist)
    cli.command("dist")(dist)
    return cli, seen


def run(cli, args, **kwargs):
    result = CliRunner().invoke(cli, args, **kwargs)
    assert result.exit_code == 0, (result.output, result.exception)
    return result


# --- the new enum member ------------------------------------------------------------------


def test_invoke_member_is_ordered_between_environment_and_default_map():
    assert click.ParameterSource.INVOKE is PS.INVOKE
    assert list(PS) == [PS.PROMPT, PS.COMMANDLINE, PS.ENVIRONMENT, PS.INVOKE, PS.DEFAULT_MAP, PS.DEFAULT]
    assert PS.ENVIRONMENT < PS.INVOKE < PS.DEFAULT_MAP
    assert PS.INVOKE < PS.DEFAULT_MAP  # counts as explicitly provided


# --- (i) keyword arguments passed to ctx.invoke ------------------------------------------


def test_invoke_keyword_argument_reports_invoke():
    cli, seen = make_cli(lambda ctx, t: ctx.invoke(t, count=42))
    run(cli, ["dist"])
    assert seen == [(42, PS.INVOKE, "x", PS.DEFAULT)]


def test_invoke_keyword_argument_ignores_the_callers_own_source():
    cli, seen = make_cli(lambda ctx, t: ctx.invoke(t, count=42))
    run(cli, ["dist", "--count", "5"])
    assert seen[0][:2] == (42, PS.INVOKE)


def test_invoke_keyword_argument_equal_to_default_still_reports_invoke():
    cli, seen = make_cli(lambda ctx, t: ctx.invoke(t, count=1, name="x"))
    run(cli, ["dist"])
    assert seen == [(1, PS.INVOKE, "x", PS.INVOKE)]


def test_invoke_arguments_too():
    seen = []

    @click.command()
    @click.argument("src", default="a")
    @click.argument("dst", required=False)
    @click.pass_context
    def copy(ctx, src, dst):
        seen.append((ctx.get_parameter_source("src"), ctx.get_parameter_source("dst")))

    @click.command()
    @click.pass_context
    def main(ctx):
        ctx.invoke(copy, dst="b")

    run(main, [])
    assert seen == [(PS.DEFAULT, PS.INVOKE)]


# --- (ii) parameters filled in during ctx.invoke -----------------------------------------


def test_invoke_filled_default_reports_default():
    cli, seen = make_cli(lambda ctx, t: ctx.invoke(t))
    run(cli, ["dist"])
    assert seen == [(1, PS.DEFAULT, "x", PS.DEFAULT)]


def test_invoke_filled_from_default_map_reports_default_map():
    cli, seen = make_cli(lambda ctx, t: ctx.invoke(t))
    run(cli, ["dist"], default_map={"dist": {"target": {"count": 7}}})
    assert seen == [(7, PS.DEFAULT_MAP, "x", PS.DEFAULT)]


# --- (iii) values passed through ctx.forward -----------------------------------------------


def test_forward_copies_commandline_source():
    cli, seen = make_cli(lambda ctx, t: ctx.forward(t))
    run(cli, ["dist", "--count", "5"])
    assert seen[0][:2] == (5, PS.COMMANDLINE)


def test_forward_copies_default_source():
    cli, seen = make_cli(lambda ctx, t: ctx.forward(t))
    run(cli, ["dist"])
    assert seen == [(1, PS.DEFAULT, "x", PS.DEFAULT)]


def test_forward_copies_environment_and_default_map_sources():
    cli, seen = make_cli(lambda ctx, t: ctx.forward(t), envvar="DIST_COUNT")
    run(cli, ["dist"], env={"DIST_COUNT": "9"})
    assert seen[0][:2] == (9, PS.ENVIRONMENT)
    cli, seen = make_cli(lambda ctx, t: ctx.forward(t))
    run(cli, ["dist"], default_map={"dist": {"count": 4}})
    assert seen[0][:2] == (4, PS.DEFAULT_MAP)


def test_forward_keyword_argument_reports_invoke():
    cli, seen = make_cli(lambda ctx, t: ctx.forward(t, count=8))
    run(cli, ["dist", "--count", "5"])
    assert seen[0][:2] == (8, PS.INVOKE)


def test_forward_value_without_a_recorded_source_reports_invoke():
    def body(ctx, t):
        ctx.params["count"] = 11  # set by code, not by any click parameter of dist
        ctx.forward(t)

    cli, seen = make_cli(body, dist_option=False)
    run(cli, ["dist"])
    assert seen == [(11, PS.INVOKE, "x", PS.DEFAULT)]


def test_forward_after_invoke_keeps_invoke():
    seen = []

    @click.group()
    def cli():
        pass

    @cli.command()
    @click.option("--count", type=int, default=1)
    @click.pass_context
    def target(ctx, count):
        seen.append((count, ctx.get_parameter_source("count")))

    @cli.command()
    @click.option("--count", type=int, default=1)
    @click.pass_context
    def middle(ctx, count):
        ctx.forward(target)

    @cli.command()
    @click.pass_context
    def top(ctx):
        ctx.invoke(middle, count=42)
        ctx.invoke(middle)

    run(cli, ["top"])
    assert seen == [(42, PS.INVOKE), (1, PS.DEFAULT)]


# --- boundaries and unchanged behaviour -----------------------------------------------------


def test_calling_context_sources_are_not_changed():
    after = []

    def body(ctx, t):
        ctx.invoke(t, count=42)
        ctx.forward(t, count=3)
        after.append(ctx.get_parameter_source("count"))

    cli, seen = make_cli(body)
    run(cli, ["dist", "--count", "5"])
    assert after == [PS.COMMANDLINE]


def test_names_that_are_not_exposed_parameters_have_no_source():
    seen = []

    @click.command()
    @click.option("--secret", expose_value=False, default="s")
    @click.option("--count", type=int, default=1)
    @click.pass_context
    def target(ctx, count):
        seen.append((ctx.get_parameter_source("secret"), ctx.get_parameter_source("nope")))

    @click.command()
    @click.pass_context
    def main(ctx):
        ctx.invoke(target)

    run(main, [])
    assert seen == [(None, None)]


def test_invoking_a_plain_callback_does_not_record_sources():
    record = []

    @click.command()
    @click.option("--count", type=int, default=1)
    @click.pass_context
    def main(ctx, count):
        ctx.invoke(lambda value: record.append(value), 5)
        record.append(ctx.get_parameter_source("count"))
        record.append(ctx.get_parameter_source("value"))

    run(main, [])
    assert record == [5, PS.DEFAULT, None]


def test_command_line_parsing_unchanged():
    seen = []

    @click.command()
    @click.option("--count", type=int, default=1)
    @click.pass_context
    def main(ctx, count):
        seen.append(ctx.get_parameter_source("count"))

    run(main, ["--count", "3"])
    run(main, [])
    run(main, [], default_map={"count": 2})
    assert seen == [PS.COMMANDLINE, PS.DEFAULT, PS.DEFAULT_MAP]


def test_invoke_and_forward_values_unchanged():
    cli, seen = make_cli(lambda ctx, t: (ctx.forward(t), ctx.invoke(t, count=42), ctx.invoke(t)))
    run(cli, ["dist", "--count", "5"])
    assert [(c, n) for c, _, n, _ in seen] == [(5, "x"), (42, "x"), (1, "x")]
