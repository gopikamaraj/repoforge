"""``repoforge world ...``: the world context engine's commands."""

from __future__ import annotations

import contextlib
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Annotated

import typer

from repoforge.adapters.world_targets import DEFAULT_TARGETS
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


# --- v2.0: versions, the active pointer and the audit log ---------------------------------------------------------

@world_app.command("versions")
def versions_cmd(init: Annotated[bool, typer.Option("--init", help="Record today's world as version 1 (once).")] = False,
                 as_json: Annotated[bool, typer.Option("--json")] = False) -> None:
    """List the world versions (the active one marked); with --init, record version 1."""
    from repoforge.world.versions import VersionError, default

    s = default()
    try:
        if init:
            typer.echo(f"version {s.init()} recorded")
        rows = []
        for n in s.numbers():
            m = s.manifest(n)
            rows.append({"version": n, "active": n == s.active(), "parent": m["parent"], "created": m["created"],
                         "by": m["by"], "reason": m["reason"], "files": len(m["files"])})
    except VersionError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1) from None
    if as_json:
        typer.echo(json.dumps(rows, indent=1))
        return
    for r in rows:
        typer.echo(f"{'*' if r['active'] else ' '} {r['version']:>3}  parent {r['parent']}  {r['created']}  "
                   f"{r['files']} files  by {r['by']}: {r['reason']}")


@world_app.command("revert")
def revert_cmd(to: Annotated[int, typer.Option("--to", help="The version to make active (back or forward).")],
               reason: Annotated[str, typer.Option("--reason", help="Why (goes in the audit log).")] = "") -> None:
    """Move ACTIVE to version N and rewrite the working world to match it. Undo with another revert."""
    from repoforge.world.versions import VersionError, default

    try:
        out = default().revert(to, reason=reason)
    except VersionError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1) from None
    typer.echo(f"active: version {out['to']} (was {out['from']})")


@world_app.command("audit")
def audit_cmd(last: Annotated[int, typer.Option("--last")] = 20) -> None:
    """The append-only audit log (world/AUDIT.jsonl), newest last."""
    from repoforge.world.versions import default

    for e in default().audit_log()[-last:]:
        typer.echo(json.dumps(e, sort_keys=True))


# --- v2.0 Stage 1: the update pipeline --------------------------------------------------------------------------

def _update_settings(run_id: str, mode: str, resume: bool = False, **kw):  # noqa: ANN202
    from repoforge.world.update.pipeline import RUNS, Settings

    if mode == "replay" or resume:
        rj = RUNS / run_id / "run.json"
        if not rj.is_file():
            typer.echo(f"error: no run {run_id} to replay", err=True)
            raise typer.Exit(1)
        return Settings(**json.loads(rj.read_text(encoding="utf-8")))
    return Settings(run_id=run_id, **kw)


def _visitor(credential: str, provider: str | None):  # noqa: ANN202
    """A visitor's key reaches this process only in the REPOFORGE_VISITOR_KEY variable, set by the UI server for
    this child alone; it is removed from the environment at once and never written."""
    import os

    if credential == "house":
        os.environ.pop("REPOFORGE_VISITOR_KEY", None)
        return None
    if credential != "visitor":
        typer.echo("error: --credential is house or visitor", err=True)
        raise typer.Exit(1)
    key = os.environ.pop("REPOFORGE_VISITOR_KEY", "")
    if not key or provider not in ("anthropic", "gemini"):
        typer.echo("error: a visitor credential needs --provider anthropic|gemini and a key from the UI", err=True)
        raise typer.Exit(1)
    from repoforge.world.providers import make

    return make(provider, key=key, credential="visitor key")


def _csv(v: str | None) -> list[str]:
    return [x.strip() for x in (v or "").split(",") if x.strip()]


@world_app.command("update")
def update_cmd(run_id: Annotated[str, typer.Option("--run-id")],
               domain: Annotated[str, typer.Option("--domain", help='An existing domain id, or new:"name".')] = "",
               peers: Annotated[str | None, typer.Option("--peers", help="owner/repo or GitHub URLs, comma-separated."
                                                         )] = None,
               sources: Annotated[str, typer.Option("--sources", help="auto,local,frontier")] = "auto,local",
               provider: Annotated[str | None, typer.Option("--provider", help="anthropic|gemini|vertex")] = None,
               review: Annotated[str, typer.Option("--review", help="auto or queue")] = "auto",
               targets: Annotated[str, typer.Option("--targets")] = ",".join(DEFAULT_TARGETS),
               top_n: Annotated[int, typer.Option("--top-n", help="Peers to keep from discovery.")] = 4,
               k_sections: Annotated[int, typer.Option("--sections", help="Sections read per library.")] = 4,
               budget: Annotated[int, typer.Option("--budget", help="Local model calls for the run.")] = 120,
               credential: Annotated[str, typer.Option("--credential", help="house, or visitor (the UI passes a "
                                                       "visitor's key in memory; never on the command line)")] = "house",
               resume: Annotated[bool, typer.Option("--resume", help="Continue a live run that stopped before its "
                                                    "report, with its saved settings and recorded answers.")] = False,
               entered_by: Annotated[str, typer.Option("--entered-by", help="Who typed the --peers: 'person' (the UI "
                                                       "passes this), else recorded as the Claude Code session at "
                                                       "the owner's request.")] = "",
               mode: _MODE = "live") -> None:
    """Stage 1: domain, discovery, fetch, extraction, merge, review, version n+1, re-fit, operation queue, report.
    ``--mode replay`` re-runs a finished run from the caches and its decision log and compares byte for byte."""
    from repoforge.world.update.pipeline import UpdateError, UpdateRun

    from repoforge.world.update.pipeline import ENTERED_BY_SESSION

    if entered_by not in ("", "person"):
        typer.echo("error: --entered-by takes only 'person' (leave it out for a command-line run)", err=True)
        raise typer.Exit(1)
    s = _update_settings(run_id, mode, resume, domain=domain, peers=_csv(peers), sources=_csv(sources), provider=provider,
                         review=review, targets=_csv(targets), top_n=top_n, k_sections=k_sections, budget=budget,
                         entered_by="person" if entered_by == "person" else ENTERED_BY_SESSION)
    try:
        with _loud():
            res = UpdateRun(s, mode=mode, resume=resume, frontier=_visitor(credential, provider)).run()
    except UpdateError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1) from None
    typer.echo(json.dumps(res, indent=1, sort_keys=True))


# --- v2.0 Stage 1b: experiments, adopt, demo base, reset, compare ------------------------------------------------

INPUTS = ("peers", "discovery", "local", "frontier", "human")


@world_app.command("experiment")
def experiment_cmd(run_id: Annotated[str, typer.Option("--run-id")],
                   domain: Annotated[str, typer.Option("--domain")] = "",
                   base: Annotated[int | None, typer.Option("--base", help="Version to start from (default: active).")]
                   = None,
                   inputs: Annotated[str, typer.Option("--inputs", help="peers,discovery,local,frontier,human")] = "",
                   peers: Annotated[str | None, typer.Option("--peers")] = None,
                   human: Annotated[Path | None, typer.Option("--human", help="JSON: peers, capabilities "
                                                              "(library, name, given/when/then, examples, source_url, "
                                                              "quote), approve, reject.")] = None,
                   provider: Annotated[str | None, typer.Option("--provider")] = None,
                   targets: Annotated[str, typer.Option("--targets")] = ",".join(DEFAULT_TARGETS),
                   top_n: Annotated[int, typer.Option("--top-n")] = 4,
                   k_sections: Annotated[int, typer.Option("--sections")] = 4,
                   budget: Annotated[int, typer.Option("--budget")] = 120,
                   refetch: Annotated[bool, typer.Option("--refetch")] = False,
                   credential: Annotated[str, typer.Option("--credential", help="house, or visitor (the UI passes a "
                                                       "visitor's key in memory; never on the command line)")] = "house",
                   entered_by: Annotated[str, typer.Option("--entered-by", help="Who typed the human input: 'person' "
                                                       "(the UI passes this), else recorded as the Claude Code "
                                                       "session at the owner's request.")] = "",
                   mode: _MODE = "live") -> None:
    """Stage 1b: steps 1-8 in a sandbox from version --base; never moves ACTIVE. Adopt it with `world adopt`."""
    from repoforge.world.update.pipeline import UpdateError, UpdateRun

    from repoforge.world.update.pipeline import ENTERED_BY_SESSION

    if entered_by not in ("", "person"):
        typer.echo("error: --entered-by takes only 'person' (leave it out for a command-line run)", err=True)
        raise typer.Exit(1)
    tog = _csv(inputs)
    bad = [t for t in tog if t not in INPUTS]
    if bad and mode == "live":
        typer.echo(f"error: unknown inputs {bad}; use {', '.join(INPUTS)}", err=True)
        raise typer.Exit(1)
    if "peers" in tog and not peers and mode == "live":
        typer.echo("error: the peers input needs --peers", err=True)
        raise typer.Exit(1)
    if "human" in tog and human is None and mode == "live":
        typer.echo("error: the human input needs --human <file>", err=True)
        raise typer.Exit(1)
    sources = (["auto"] if "discovery" in tog else []) + (["local"] if "local" in tog else []) + \
              (["frontier"] if "frontier" in tog else [])
    s = _update_settings(run_id, mode, domain=domain, peers=_csv(peers) if "peers" in tog else [], sources=sources,
                         provider=provider, review="auto", targets=_csv(targets), top_n=top_n, k_sections=k_sections,
                         budget=budget, base=base, experiment=True, inputs=",".join(tog),
                         human=str(human) if human else None, refetch=refetch,
                         entered_by="person" if entered_by == "person" else ENTERED_BY_SESSION)
    try:
        with _loud():
            res = UpdateRun(s, mode=mode, frontier=_visitor(credential, provider)).run()
    except UpdateError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1) from None
    typer.echo(json.dumps(res, indent=1, sort_keys=True))


@world_app.command("adopt")
def adopt_cmd(experiment: Annotated[str, typer.Option("--experiment")],
              reason: Annotated[str, typer.Option("--reason")] = "") -> None:
    """Make a finished experiment the next world version and move ACTIVE to it (undo: world revert)."""
    from repoforge.world.update.pipeline import UpdateError
    from repoforge.world.update.stage1b import adopt

    try:
        typer.echo(json.dumps(adopt(experiment, reason=reason), indent=1))
    except UpdateError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1) from None


@world_app.command("queue")
def queue_cmd(run: Annotated[str, typer.Option("--run")]) -> None:
    """A finished run's review queue, with each item's evidence."""
    from repoforge.world.update.pipeline import UpdateError
    from repoforge.world.update.stage1b import queue

    try:
        typer.echo(json.dumps(queue(run), indent=1, ensure_ascii=False))
    except UpdateError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1) from None


@world_app.command("review")
def review_cmd(run: Annotated[str, typer.Option("--run")],
               approve: Annotated[str, typer.Option("--approve", help="Queue ids (q:...), comma-separated.")] = "",
               reject: Annotated[str, typer.Option("--reject", help="Queue ids (q:...), comma-separated.")] = "",
               verdict: Annotated[str, typer.Option("--verdict", help="Absences only, when both sides are wrong: "
                                                    "q:...=full|partial|absent|undetermined, comma-separated.")] = "",
               by: Annotated[str, typer.Option("--by", help="Who decided: 'person' (the UI passes this); left "
                                               "out, the Claude Code session at the owner's request (C3).")] = "",
               session: Annotated[str, typer.Option("--session", help="Anonymous session id (UI).")] = "cli") -> None:
    """A person's decisions on a run's queue, as a review run <run>-r<k> (recorded answers reused; audited)."""
    from repoforge.world.update.pipeline import UpdateError
    from repoforge.world.update.stage1b import review

    from repoforge.world.update.pipeline import ENTERED_BY_SESSION

    if by not in ("", "person", ENTERED_BY_SESSION):
        typer.echo("error: --by takes only 'person' (leave it out for a command-line review)", err=True)
        raise typer.Exit(1)
    by = "" if by == "person" else ENTERED_BY_SESSION  # "": recorded as a person, as the page's reviews always were
    try:
        pairs = dict(p.split("=", 1) for p in _csv(verdict))
    except ValueError:
        typer.echo("error: --verdict takes q:...=status pairs", err=True)
        raise typer.Exit(1) from None
    try:
        with _loud():
            out = review(run, approve=_csv(approve), reject=_csv(reject), verdict=pairs, session=session, by=by)
    except UpdateError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1) from None
    typer.echo(json.dumps(out, indent=1, sort_keys=True))


@world_app.command("correct")
def correct_cmd(run_id: Annotated[str, typer.Option("--run-id")],
                spec: Annotated[Path | None, typer.Option("--spec", help="Correction spec (JSON).")] = None,
                mode: Annotated[str, typer.Option("--mode", help="live or replay")] = "live") -> None:
    """A recorded, code-only correction of the active world, as a new version (V20-D33); history is not rewritten."""
    from repoforge.world.update.correct import CorrectionError, correct, replay
    from repoforge.world.versions import VersionError

    try:
        if mode == "replay":
            out = replay(run_id)
        else:
            if spec is None:
                raise CorrectionError("--spec is required")
            out = correct(spec, run_id)
    except (CorrectionError, VersionError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1) from None
    typer.echo(json.dumps(out, indent=1, sort_keys=True))


@world_app.command("demo-base")
def demo_base_cmd(domain: Annotated[str, typer.Option("--domain")],
                  version: Annotated[int | None, typer.Option("--version", help="Default: the active one.")] = None,
                  reason: Annotated[str, typer.Option("--reason")] = "") -> None:
    """Record the version a domain's demo starts from (used by reset-demo)."""
    from repoforge.world.update.stage1b import set_demo_base
    from repoforge.world.versions import default

    typer.echo(f"demo base for {domain}: version {set_demo_base(domain, version, st=default(), reason=reason)}")


@world_app.command("reset-demo")
def reset_demo_cmd(domain: Annotated[str, typer.Option("--domain")],
                   reason: Annotated[str, typer.Option("--reason")] = "") -> None:
    """Discard the domain's unadopted experiments (marked, never deleted) and point ACTIVE at its demo base."""
    from repoforge.world.update.pipeline import UpdateError
    from repoforge.world.update.stage1b import reset_demo
    from repoforge.world.versions import VersionError, default

    try:
        typer.echo(json.dumps(reset_demo(domain, st=default(), reason=reason), indent=1))
    except (UpdateError, VersionError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1) from None


@world_app.command("compare")
def compare_cmd(run_ids: Annotated[list[str], typer.Argument(help="Finished update or experiment run ids.")],
                out: Annotated[Path | None, typer.Option("--out")] = None) -> None:
    """Stage 1b: libraries, capabilities, peers, drops, review, gaps, unique contributions, overlap, time, tokens."""
    from repoforge.world.update.pipeline import UpdateError
    from repoforge.world.update.stage1b import compare

    try:
        res = compare(run_ids, out=out)
    except UpdateError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1) from None
    typer.echo(f"written: {res['written']}/COMPARE.md and compare.json")


@world_app.command("prune-cache")
def prune_cache_cmd(days: Annotated[int, typer.Option("--days", help="Prune unreferenced files older than this.")] = 30,
                    apply: Annotated[bool, typer.Option("--apply", help="Delete (default: a dry run).")] = False,
                    include_http: Annotated[bool, typer.Option("--include-http", help="Also prune http/ (replays "
                                                                 "of recorded runs read it).")] = False) -> None:
    """Stage 5.3: prune world/cache/, keeping every file a world version references (the VM's daily cron)."""
    from repoforge.world.prune import prune
    from repoforge.world.versions import default

    res = prune(default(), days=days, apply=apply, include_http=include_http)
    typer.echo(json.dumps({k: v for k, v in res.items() if k != "examples"}, indent=1))
