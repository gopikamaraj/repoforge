"""``repoforge repo model`` and ``repoforge intent propose`` (the research factory; nothing it builds is counted)."""

from __future__ import annotations

import json
from typing import Annotated

import typer

_REPO = Annotated[str, typer.Option("--repo", help="A name in docs/research/ir-loop/repos.json.")]


def register(app: typer.Typer, repo_app: typer.Typer) -> None:
    @repo_app.command("model")
    def model_cmd(repo: _REPO, force: Annotated[bool, typer.Option("--force")] = False) -> None:
        """The structured repo model (deterministic, no model, cached by hash)."""
        from repoforge.intent import model

        typer.echo(json.dumps(model.build(repo, force=force), indent=1))

    intent_app = typer.Typer(no_args_is_help=True, help="Intent synthesis: the factory's first step.")
    app.add_typer(intent_app, name="intent")

    @intent_app.command("propose")
    def propose_cmd(repo: _REPO, n: Annotated[int, typer.Option("--n")] = 30,
                    run_id: Annotated[str, typer.Option("--run-id")] = "dev",
                    mode: Annotated[str, typer.Option("--mode", help="live or replay (decision log only).")] = "live",
                    temperature: Annotated[float, typer.Option("--temperature")] = 0.0,
                    seed: Annotated[int, typer.Option("--seed")] = 20261201) -> None:
        """Stages 3 and 4: the model chooses from code-built lists; code assembles and verifies."""
        from repoforge.drafting.base import EndpointError
        from repoforge.intent import factory, propose

        if mode == "live" and factory.committed(run_id):
            raise typer.BadParameter(f"{run_id} is a committed run (read only): choose another --run-id")
        out = factory.run_dir(run_id)
        try:
            done = propose.run(repo, n, out, mode=mode, temperature=temperature, seed=seed)
        except EndpointError as exc:
            typer.echo(f"error [{exc.code}]: {exc.message}", err=True)
            raise typer.Exit(code=exc.exit_code) from None
        typer.echo(json.dumps(done, indent=1))
