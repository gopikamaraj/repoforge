"""``repoforge lean``: Lean certificates for the IR (gen, check, certify, crosscheck)."""

from __future__ import annotations

import json

import typer

lean_app = typer.Typer(no_args_is_help=True, help="Lean certificates: test answers, wrong solutions and laws of the IR.")


@lean_app.command("gen")
def gen_cmd(spec: str = typer.Argument(..., help="A task name (contracts/research-ir/<task>), contract dir or spec")) -> None:
    """Write the task's Lean module and manifest (deterministic; no Lean needed)."""
    from repoforge.lean import certify as C

    ts = C.contract_task(spec)
    g, man = C.gen(ts)
    typer.echo(json.dumps({"task": ts.task, "module": man["module"], "counts": man["counts"],
                           "unmodelled": len(man["unmodelled"])}, indent=1))


@lean_app.command("check")
def check_cmd(task: str = typer.Argument(None, help="Task to check (default: every generated task)")) -> None:
    """Kernel-check certificates and print their axioms; fills the manifests."""
    from repoforge.lean import certify as C

    tasks = [task] if task else sorted(p.stem for p in C.CERTS.glob("*.json") if p.stem not in ("summary", "check-times"))
    results = [C.check(t) for t in tasks]
    banned = C.scan_banned()
    typer.echo(json.dumps({"results": results, "banned_constructs": banned}, indent=1))
    if banned or any(r.get("error") or r.get("failed") for r in results):
        raise typer.Exit(1)


@lean_app.command("certify")
def certify_cmd(task: str = typer.Argument(..., help="Task name or contract dir")) -> None:
    """gen + check + manifest for one task."""
    from repoforge.lean import certify as C

    ts = C.contract_task(task)
    C.gen(ts)
    r = C.check(ts.task)
    typer.echo(json.dumps(r, indent=1))
    if r.get("error") or r.get("failed"):
        raise typer.Exit(1)


@lean_app.command("crosscheck")
def crosscheck_cmd(task: str = typer.Argument(None, help="Task (default: every certified task)"),
                   random_rows: int = typer.Option(1000, help="Seeded random invocations per task")) -> None:
    """Compare the Lean interpreter (rfeval) with the Python one on every test case and seeded random inputs."""
    from repoforge.lean import certify as C
    from repoforge.lean import crosscheck as X

    tasks = [task] if task else sorted(p.stem for p in C.CERTS.glob("*.json") if p.stem not in ("summary", "check-times")
                                       and json.loads(p.read_text(encoding="utf-8")).get("module"))
    out_dir = C.LEAN / "crosscheck"
    out_dir.mkdir(exist_ok=True)
    bad = 0
    for t in tasks:
        r = X.crosscheck(t, random_rows)
        (out_dir / f"{t}.json").write_text(json.dumps(r, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        bad += len(r["disagreements"])
        typer.echo(json.dumps({"task": t, "compared": r["compared"], "random_available": r["random_available"],
                               "disagreements": len(r["disagreements"]), "skipped": len(r["skipped"])}))
    if bad:
        raise typer.Exit(1)


@lean_app.command("summary")
def summary_cmd() -> None:
    """Write lean/certificates/summary.json (per task status, counts, laws, axioms, cross-check)."""
    from repoforge.lean import certify as C

    out = C.summary()
    typer.echo(json.dumps(out["totals"]))
    for t in out["tasks"]:
        typer.echo(f"{t['task']:22} {t['status']:11} cases {t['cases']['certified']}/{t['cases']['total']} "
                   f"mutants {t['mutants']['certified']}/{t['mutants']['total']}  {'; '.join(t['reasons'])}")
