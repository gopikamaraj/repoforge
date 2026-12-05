"""Reproduction: the help page names the derived env var, error messages do not.

Run by `repoforge task build` in the agent image, at the pin and with the reference patch.
Exit 1 + 'REPRODUCED:' = bug present. Exit 0 + 'FIXED:' = bug absent. Anything else = unexpected.
"""

import importlib.metadata
import sys

import click
from click.testing import CliRunner


@click.command()
@click.option("--port", type=int, required=True, show_envvar=True)
def cli(port):
    click.echo(f"port={port}")


runner = CliRunner()
help_text = runner.invoke(cli, ["--help"], auto_envvar_prefix="MYAPP").output
missing = runner.invoke(cli, [], auto_envvar_prefix="MYAPP").output
invalid = runner.invoke(cli, ["--port", "abc"], auto_envvar_prefix="MYAPP").output

print(f"click {importlib.metadata.version('click')}")
print("--help line:     ", next((line.strip() for line in help_text.splitlines() if "--port" in line), "<none>"))
print("missing value:   ", missing.strip().splitlines()[-1])
print("invalid value:   ", invalid.strip().splitlines()[-1])

hint = "(env var: 'MYAPP_PORT')"
help_names_it = "env var: MYAPP_PORT" in help_text
errors_name_it = hint in missing and hint in invalid

if help_names_it and not errors_name_it:
    print("REPRODUCED: help shows MYAPP_PORT but the error messages do not name it")
    sys.exit(1)
if help_names_it and errors_name_it:
    print("FIXED: help and both error messages name MYAPP_PORT")
    sys.exit(0)
print("UNEXPECTED: the help page does not name MYAPP_PORT")
sys.exit(2)
