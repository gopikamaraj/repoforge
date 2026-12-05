"""``repoforge world ...``: the world context engine's commands."""

from __future__ import annotations

import contextlib
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Annotated

import typer

from repoforge.core.exceptions import RepoForgeError

world_app = typer.Typer(no_args_is_help=True, help="World context engine: inventory, capabilities, fitting, gaps.")

_MODE = Annotated[str, typer.Option("--mode", help="live (model and, in Stage 2, network) or replay (decision log "
                                                    "and cache only).")]


@contextlib.contextmanager
def _loud() -> Iterator[None]:
    """A missing or unreachable endpoint: the message and its exit code, not a traceback."""
    try:
        yield
    except RepoForgeError as exc:
        typer.echo(f"error [{exc.code}]: {exc.message}", err=True)
        raise typer.Exit(exc.exit_code) from None


def _use(env_file: Path | None) -> None:
    if env_file is not None:
        from repoforge.drafting.settings import use_env_file

        use_env_file(env_file)


_ENV = Annotated[Path | None, typer.Option("--env-file", callback=_use, help="Settings file for live mode. Default: "
                                           "REPOFORGE_ENV_FILE, else .env in the repository root.")]


@world_app.command("inventory")
def inventory(mode: _MODE = "live", env_file: _ENV = None) -> None:
    """Stage 2: domains and applications (the only stage that uses the network)."""
    from repoforge.world import stage2

    with _loud():
        r = stage2.run(mode)
    typer.echo(json.dumps({k: r[k] for k in ("kept_domains", "domains_dropped", "kept_apps", "invalid_answers")},
                          indent=1))


@world_app.command("extract")
def extract(mode: _MODE = "live",
            sections: Annotated[int, typer.Option("--sections", help="Sections read per application.")] = 5,
            env_file: _ENV = None) -> None:
    """Stage 3: capabilities from the cached docs, verified quotes, canonicalised."""
    from repoforge.world import stage3

    with _loud():
        typer.echo(json.dumps(stage3.run(mode, sections), indent=1))


@world_app.command("fit")
def fit(repo: Annotated[Path, typer.Option("--repo", help="A git clone of the target.")],
        pin: Annotated[str, typer.Option("--pin", help="The commit (or tag) to fit.")],
        language: Annotated[str, typer.Option("--language")] = "python",
        name: Annotated[str | None, typer.Option("--name", help="Target name (default: the clone's folder).")] = None,
        out: Annotated[str | None, typer.Option("--out", help="Output name under world/fits/.")] = None,
        domains: Annotated[str | None, typer.Option("--domains", help="Comma-separated domain ids (skip the "
                                                                       "model's domain choice).")] = None,
        mode: _MODE = "live", env_file: _ENV = None) -> None:
    """Stage 4: fit a target repository into the world at a pin."""
    from repoforge.world import stage4

    with _loud():
        r = stage4.fit(name or repo.name, repo, pin, language, mode=mode, out_name=out,
                       domains=domains.split(",") if domains else None)
    typer.echo(json.dumps({k: r[k] for k in ("target", "pin", "domains", "counts", "disagreements",
                                             "invalid_answers")}, indent=1))


@world_app.command("gaps")
def gaps(target: Annotated[str, typer.Option("--target", help="The fit's name under world/fits/.")],
         adapter: Annotated[str | None, typer.Option("--adapter", help="contracts/<adapter> holds its existing "
                                                                         "tasks (spread).")] = None,
         full_clone: Annotated[Path | None, typer.Option("--full-clone", help="A clone with upstream history.")] = None,
         src: Annotated[str, typer.Option("--src", help="Comma-separated source paths for the upstream check.")] = "",
         scenarios: Annotated[int, typer.Option("--scenarios")] = 10,
         mode: _MODE = "live", env_file: _ENV = None) -> None:
    """Stage 5: ranked gaps with flags and scenarios."""
    from repoforge.world import stage5

    with _loud():
        r = stage5.run(target, mode=mode, full_clone=full_clone, src_paths=[s for s in src.split(",") if s],
                       scenarios=scenarios, adapter=adapter)
    typer.echo(json.dumps(r["counts"], indent=1))
