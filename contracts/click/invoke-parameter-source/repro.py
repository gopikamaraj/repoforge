"""Reproduction: get_parameter_source() returns None inside a command run by ctx.forward / ctx.invoke.

Run by `repoforge task build` in the agent image, at the pin and with the reference patch.
Exit 1 + 'REPRODUCED:' = bug present. Exit 0 + 'FIXED:' = bug absent. Anything else = unexpected.
"""

import importlib.metadata
import sys

import click
from click.testing import CliRunner

seen = []


@click.group()
def cli():
    pass


@cli.command()
@click.option("--count", default=1)
@click.pass_context
def target(ctx, count):
    seen.append((ctx.info_name, count, ctx.get_parameter_source("count")))


@cli.command()
@click.option("--count", default=1)
@click.pass_context
def dist(ctx, count):
    ctx.forward(target)
    ctx.invoke(target, count=42)
    ctx.invoke(target)


direct = CliRunner().invoke(cli, ["target"])
via = CliRunner().invoke(cli, ["dist"])
print(f"click {importlib.metadata.version('click')}")
if direct.exception or via.exception:
    print("UNEXPECTED: a command raised", direct.exception or via.exception)
    sys.exit(2)

labels = ["direct call", "ctx.forward(target)", "ctx.invoke(target, count=42)", "ctx.invoke(target)"]
for label, (_, count, source) in zip(labels, seen):
    print(f"{label:30} count={count!r:4} source={source!r}")

direct_source = seen[0][2]
nested_sources = [s for _, _, s in seen[1:]]
if direct_source is not None and all(s is None for s in nested_sources):
    print("REPRODUCED: a direct call reports a source, forward/invoke report None")
    sys.exit(1)
if direct_source is not None and all(s is not None for s in nested_sources):
    print("FIXED: every call reports a parameter source")
    sys.exit(0)
print("UNEXPECTED: mixed results")
sys.exit(2)
