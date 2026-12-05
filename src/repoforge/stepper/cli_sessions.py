"""``repoforge sessions ...``: list, show, du, gc, tag, verify, rerun and run (wrap any command line)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Any

import typer

sessions_app = typer.Typer(no_args_is_help=True, help="Captured runs and debug sessions (.repoforge/sessions).")

_ROOT = Annotated[Path | None, typer.Option("--sessions-dir", help="Sessions root (default REPOFORGE_SESSIONS_DIR "
                                                                   "or <repo>/.repoforge/sessions).")]


def _root(p: Path | None) -> Path:
    from repoforge.stepper.entry import sessions_dir

    return p or sessions_dir()


def _app(ctx: typer.Context, root: Path | None) -> dict[str, Any]:
    return {"root": _root(root), "data_dir": (ctx.obj or {}).get("data_dir"), "trace_dir": None, "env_file": None}


def _mb(n: int) -> str:
    return f"{n / 1e6:.1f} MB"


@sessions_app.command("list")
def list_cmd(root: _ROOT = None, limit: int = 30, as_json: Annotated[bool, typer.Option("--json")] = False) -> None:
    """The newest sessions (captured runs and debug sessions)."""
    from repoforge.stepper.maint import run_type
    from repoforge.stepper.store import list_sessions

    rows = list_sessions(_root(root))[:limit]
    if as_json:
        typer.echo(json.dumps(rows, indent=1, default=str))
        return
    for m in rows:
        typer.echo(f"{m['sid']}  {run_type(m):40s} {str(m.get('status') or ''):8s} exit={m.get('exit_code')} "
                   f"tags={','.join(m.get('tags') or [])}")


@sessions_app.command("show")
def show_cmd(sid: str, root: _ROOT = None) -> None:
    """A session's steps (every checkpoint, nested flows included) and how to re-run each."""
    from repoforge.stepper.maint import show

    typer.echo(json.dumps(show(sid, _root(root)), indent=1, default=str))


@sessions_app.command("du")
def du_cmd(root: _ROOT = None, as_json: Annotated[bool, typer.Option("--json")] = False) -> None:
    """Storage used per session and per run type (session folders + the shared, deduplicated blob store)."""
    from repoforge.stepper.maint import du

    r = du(_root(root))
    if as_json:
        typer.echo(json.dumps(r, indent=1))
        return
    for t, v in sorted(r["by_type"].items()):
        typer.echo(f"{t:48s} {v['sessions']:4d} sessions  own {_mb(v['own_bytes'])}  unique blobs "
                   f"{_mb(v['unique_blob_bytes'])}")
    b = r["blobs"]
    typer.echo(f"blobs: {b['count']} ({_mb(b['bytes'])}), unreferenced {b['unreferenced']} "
               f"({_mb(b['unreferenced_bytes'])}); total {_mb(r['total_bytes'])}")


@sessions_app.command("gc")
def gc_cmd(keep_last: Annotated[int, typer.Option("--keep-last")] = 50,
           keep_tagged: Annotated[bool, typer.Option("--keep-tagged/--no-keep-tagged")] = True,
           apply: Annotated[bool, typer.Option("--apply", help="Delete (default: dry run).")] = False,
           root: _ROOT = None) -> None:
    """Delete old untagged sessions and unreferenced blobs (dry run unless --apply)."""
    from repoforge.stepper.maint import gc

    r = gc(keep_last=keep_last, keep_tagged=keep_tagged, apply=apply, root=_root(root))
    typer.echo(json.dumps({k: v for k, v in r.items() if k != "keep"} | {"kept": len(r["keep"])}, indent=1))


@sessions_app.command("tag")
def tag_cmd(sid: str, tags: Annotated[list[str], typer.Argument()],
            remove: Annotated[bool, typer.Option("--remove")] = False, root: _ROOT = None) -> None:
    """Tag a session (e.g. pitch, phase4-baseline); tagged sessions survive gc --keep-tagged."""
    from repoforge.stepper.maint import tag

    typer.echo(" ".join(tag(sid, [] if remove else tags, tags if remove else [], _root(root))))


@sessions_app.command("verify")
def verify_cmd(ctx: typer.Context, sid: str, root: _ROOT = None,
               docker: Annotated[str, typer.Option("--docker", help="auto (only when no container runs) | yes | no")] = "auto",
               no_rerun: Annotated[bool, typer.Option("--no-rerun", help="Check capture only.")] = False,
               step: Annotated[list[str] | None, typer.Option("--step", help="Only these checkpoints/steps.")] = None,
               as_json: Annotated[bool, typer.Option("--json")] = False) -> None:
    """For each step: captured? re-runnable from its checkpoint (test mode)? reproducible?"""
    from repoforge.stepper.verify import verify

    def log(r: dict[str, Any]) -> None:
        if not as_json:
            typer.echo(f"{r['checkpoint']:42s} {r['kind']:6s} captured={'yes' if r['captured'] else 'NO'}  "
                       f"rerun={r.get('rerunnable')}  reproducible={r.get('reproducible')}"
                       + (f"  missing={r['missing']}" if r["missing"] else "")
                       + (f"  why={r['why'][:160]}" if r.get("why") else ""))

    rep = verify(_app(ctx, root), sid, rerun=not no_rerun, docker=docker, only=step or None, log=log)
    typer.echo(json.dumps(rep if as_json else rep["summary"], indent=1, default=str))
    if rep["summary"]["captured"] < rep["summary"]["steps"]:
        raise typer.Exit(1)


@sessions_app.command("rerun")
def rerun_cmd(ctx: typer.Context, sid: str, checkpoint: str, root: _ROOT = None,
              mode: Annotated[str, typer.Option("--gate", help="recorded (answer from this run's calls) | auto "
                                                              "(send live to the local model) | pause")] = "recorded") -> None:
    """Re-run one step alone from its checkpoint, in a new debug session ("Debug from here")."""
    from repoforge.stepper import fromhere

    if mode not in ("recorded", "auto"):
        raise typer.BadParameter("the command line re-runs with --gate recorded or auto; pause needs the UI")
    sess = fromhere.create(_app(ctx, root), sid, checkpoint, gate_mode=mode)
    sess.start("step")
    sess.wait()
    v = sess.view()
    last = [t for t in v["timeline"] if t["step"] and not t["nested"]][-1:]
    typer.echo(json.dumps({"session": sess.sid, "result": last, "message": v["message"]}, indent=1, default=str))


@sessions_app.command("run", context_settings={"allow_extra_args": True, "ignore_unknown_options": True})
def run_cmd(ctx: typer.Context, tag: Annotated[list[str] | None, typer.Option("--tag")] = None) -> None:
    """Run any command line as a captured session: ``repoforge sessions run -- bash scripts/research/p2_tasks.sh``."""
    import sys

    from repoforge.stepper.entry import run_entry, resolve

    argv = list(ctx.args)
    if not argv:
        raise typer.BadParameter("give the command after --")
    entry = {"kind": "command", "argv0": Path(argv[0]).name, "slug": "cmd-" + Path(argv[0]).stem[:30]}
    code = run_entry(entry, argv, resolve(entry), tags=tag or [])
    sys.exit(int(code or 0))
