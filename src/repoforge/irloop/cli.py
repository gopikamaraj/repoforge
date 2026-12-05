"""``repoforge brief|propose|irfunnel`` (research branch only)."""

from __future__ import annotations

import json
from typing import Annotated

import typer

from repoforge.irloop import common as K

_REPO = Annotated[str, typer.Option("--repo", help="A name in docs/research/ir-loop/repos.json.")]


def register(app: typer.Typer) -> None:
    @app.command("brief")
    def brief_cmd(repo: _REPO, force: Annotated[bool, typer.Option("--force")] = False) -> None:
        """Stage 1: the structured brief of a repository (deterministic, cached by hash)."""
        from repoforge.irloop import brief

        typer.echo(json.dumps(brief.build(repo, force=force), indent=1))

    @app.command("propose")
    def propose_cmd(repo: _REPO, n: Annotated[int, typer.Option("--n")] = 30,
                    mode: Annotated[str, typer.Option("--mode", help="live or replay (decision log only).")] = "live",
                    out: Annotated[str | None, typer.Option("--out", help="Output folder (default: the run's).")] = None,
                    pass_name: Annotated[str, typer.Option("--pass", help="Name of an extra sampling pass.")] = "",
                    temperature: Annotated[float, typer.Option("--temperature")] = 0.0,
                    seed: Annotated[int, typer.Option("--seed")] = 20261201,
                    specs_only: Annotated[bool, typer.Option("--specs-only", help="Exploratory: no needs_new_op.")] = False,
                    schema_version: Annotated[int, typer.Option("--schema-version", help="1: the first runs'.")] = 2,
                    ) -> None:
        """Stage 2: the local model proposes IR specs from the brief."""
        from pathlib import Path

        from repoforge.irloop import propose

        r = propose.run(repo, n, mode=mode, out=Path(out) if out else None, pass_name=pass_name,
                        temperature=temperature, seed=seed,
                        kinds=("spec",) if specs_only else ("spec", "needs_new_op"),
                        version=schema_version)
        typer.echo(json.dumps(r, indent=1))
        prefix = f"{repo}-{pass_name}" if pass_name else repo
        K.write((Path(out) if out else K.RESEARCH / "propose" / prefix) / "summary.json", K.dumps(r))

    @app.command("irfunnel")
    def funnel_cmd(repo: _REPO,
                   stage: Annotated[str, typer.Option("--stage", help="static | code | build")] = "static",
                   source: Annotated[str, typer.Option("--source", help="llm | enum | a named candidate set")] = "llm",
                   no_model: Annotated[bool, typer.Option("--no-model", help="code: the no-model ladder.")] = False,
                   pid: Annotated[str | None, typer.Option("--pid", help="build: the candidate.")] = None,
                   minutes: Annotated[float, typer.Option("--minutes")] = 600.0) -> None:
        """Stage 3: the funnel (code decides at every step)."""
        from repoforge.irloop import funnel, stages

        if stage == "static":
            if source == "llm" or source.startswith("llm-"):
                funnel.static(repo, source, funnel.llm_candidates(repo, source.removeprefix("llm").lstrip("-")),
                              minutes=minutes)
            elif source == "enum":
                from repoforge.irloop import baseline

                funnel.static(repo, source, baseline.candidates(repo), gate_grounded=False, minutes=minutes)
            else:
                raise typer.BadParameter(f"no static candidate list for source {source}")
        elif stage == "code":
            stages.code(repo, source, use_model=not no_model, minutes=minutes)
        elif stage == "build":
            if not pid:
                raise typer.BadParameter("--pid is required")
            stages.build(repo, source, pid)
        else:
            raise typer.BadParameter(stage)

    @app.command("irrepair")
    def repair_cmd(repo: _REPO, mode: Annotated[str, typer.Option("--mode")] = "live",
                   minutes: Annotated[float, typer.Option("--minutes")] = 9.0) -> None:
        """Exploratory: one repair round for the specs the checker rejected."""
        from repoforge.irloop import propose

        r = propose.repair(repo, mode=mode, minutes=minutes)
        K.write(K.RESEARCH / "propose" / f"{repo}-repair" / "summary.json", K.dumps(r))
        typer.echo(json.dumps(r, indent=1))
