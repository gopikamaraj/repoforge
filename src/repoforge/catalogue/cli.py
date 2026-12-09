"""``repoforge ops ...`` (v2.0 Stage 1c): operation synthesis and the catalogue's versions."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer

ops_app = typer.Typer(no_args_is_help=True, help="Grow the spec language: draft, check and list operations.")


@ops_app.command("draft")
def draft_cmd(group: Annotated[str, typer.Option("--group", help="A gap group's purpose from an operation queue.")],
              from_run: Annotated[str, typer.Option("--from-run", help="The world update holding the queue.")],
              run_id: Annotated[str, typer.Option("--run-id")],
              source: Annotated[str, typer.Option("--source", help="local, anthropic, gemini, vertex or human")]
              = "local",
              model: Annotated[str, typer.Option("--model")] = "gemma4:31b",
              attempts: Annotated[int, typer.Option("--attempts")] = 5,
              from_dir: Annotated[Path | None, typer.Option("--from", help="--source human: a plug-in folder.")]
              = None,
              mode: Annotated[str, typer.Option("--mode", help="live or replay")] = "live") -> None:
    """Draft a whole operation for a gap group and run the checks in order (code decides)."""
    from repoforge.catalogue.draft import RUNS, DraftRun, DraftSettings

    if source in ("anthropic", "gemini", "vertex"):
        typer.echo("error: frontier sources are paid or billed to credits and need the owner's yes (v2.0 B3)",
                   err=True)
        raise typer.Exit(2)
    if source == "human":
        if from_dir is None:
            typer.echo("error: --source human needs --from <plug-in folder>", err=True)
            raise typer.Exit(2)
        from repoforge.catalogue.draft import HumanModel

        m = HumanModel(from_dir)
    else:
        m = None
    if mode == "replay":
        s = DraftSettings(**json.loads((RUNS / run_id / "run.json").read_text(encoding="utf-8")))
    else:
        s = DraftSettings(run_id=run_id, group=group, from_run=from_run, source=source, model=model,
                          attempts=attempts)
    typer.echo(json.dumps(DraftRun(s, mode=mode, model=m).run(), indent=1))


@ops_app.command("catalogue")
def catalogue_cmd() -> None:
    """The catalogue's versions, the active one, and the version-1 port check."""
    from repoforge import catalogue as C

    typer.echo(json.dumps({"active": C.active(), "versions": C.versions(),
                           "ops": C.manifest(C.active())["ops"], "port_check": C.check_port()}, indent=1))
