"""``repoforge instance``: new, list."""

from __future__ import annotations

import json

import typer

instance_app = typer.Typer(no_args_is_help=True, help="Fresh sealed instances of spec-compiled tasks (not counted).")


@instance_app.command("new")
def new_cmd(task: str = typer.Option(..., "--task", help="Parent task id, e.g. max-uses"),
            seed: int = typer.Option(..., "--seed"),
            spec_only: bool = typer.Option(False, "--spec-only", help="Print the refilled spec and checks; no Docker"),
            no_validate: bool = typer.Option(False, "--no-validate", help="Skip the Harbor runs")) -> None:
    """Re-fill the parent spec's names, limits and messages with a seed, then compile, certify, build and validate."""
    from repoforge.instance import run

    if spec_only:
        _, _, text, checks = run.make_spec(task, seed)
        typer.echo(text)
        typer.echo(json.dumps(checks, indent=1))
        return
    record = run.new(task, seed, validate=not no_validate)
    typer.echo(json.dumps({k: record.get(k) for k in ("id", "lean", "determinism", "accepted", "seconds")}, indent=1))
    if not no_validate and not record.get("accepted"):
        raise typer.Exit(1)


@instance_app.command("list")
def list_cmd() -> None:
    """Each instance: parent, seed, slot changes, Lean and Harbor results."""
    from repoforge.instance import run

    typer.echo(run.listing())
