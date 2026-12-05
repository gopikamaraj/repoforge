"""``repoforge export pairs`` and ``repoforge score``."""

from __future__ import annotations

import json
from pathlib import Path

import typer

export_app = typer.Typer(no_args_is_help=True, help="Exports built from committed evidence.")


@export_app.command("pairs")
def pairs_cmd(out: Path = typer.Option(Path("dist/pairs"), "--out")) -> None:
    """Chosen/rejected pairs from the shipped tasks, and scored agent patches, as JSONL."""
    from repoforge.pairs.export import export

    typer.echo(json.dumps(export(out), indent=1))


def score_cmd(task: str = typer.Option(..., "--task"),
              patch: Path = typer.Option(None, "--patch", help="Run the task's verifier on this patch (needs Docker)"),
              junit: Path = typer.Option(None, "--junit", help="Or read an existing feature JUnit report"),
              as_json: bool = typer.Option(False, "--json")) -> None:
    """A per-rule score card for one shipped task, with the official reward."""
    from repoforge.pairs import score as S

    if (patch is None) == (junit is None):
        raise typer.BadParameter("give exactly one of --patch or --junit")
    p = S.from_patch(task, patch) if patch else S.from_junit(task, junit)
    typer.echo(json.dumps(p, indent=1) if as_json else S.card(p))
