"""``repoforge promote ...``: tier promotion's commands. Both run with no model and no network."""

from __future__ import annotations

import json
from typing import Annotated

import typer

promote_app = typer.Typer(no_args_is_help=True, help="Tier promotion: gate status and Gate A calibration.")

_GROUP = Annotated[str | None, typer.Option("--group", help="Promotion group id (default: Stage 1's choice).")]


@promote_app.command("status")
def status(group: _GROUP = None) -> None:
    """One screen: the group's demand items, every gate (pass, fail or not run) and the key numbers."""
    from repoforge.promote import status as S

    typer.echo(S.render(S.collect(group)))


@promote_app.command("calibrate")
def calibrate(group: Annotated[str, typer.Option("--group", help="Promotion group id.")],
              as_json: Annotated[bool, typer.Option("--json", help="Print the full result as JSON.")] = False) -> None:
    """Re-run Gate A from committed files: every item's cases through its spec, the frozen-op check, the verdict."""
    from repoforge.promote import gate

    r = gate.run(group)
    if as_json:
        typer.echo(json.dumps(r, indent=1, ensure_ascii=False))
        raise typer.Exit(0 if r["verdict"] == "pass" else 1)
    typer.echo(f"Gate A  {r['group']}  op {r['op']}")
    for it in r["items"]:
        before = f"  (before fixes {it['before']['agree']}/{it['before']['cases']})" if it.get("before") else ""
        typer.echo(f"  {it['role']:<12} {it['id']:<34} {it.get('agree', '-')}/{it.get('cases', '-')}  "
                   f"{it['status'].upper()}{before}")
        for d in it.get("disagreements", []):
            typer.echo(f"      {d['id']}: expected {d['expected']!r}")
            typer.echo(f"      {' ' * len(d['id'])}  got      {d['got']!r}" + (f"  ({d['error']})" if d["error"] else ""))
    typer.echo(f"  op unchanged since freeze ({str(r['frozen_commit'])[:12]}): "
               f"{'yes' if r['op_unchanged_since_freeze'] else 'NO'}")
    typer.echo(f"  calibration {r['calibration'].upper()}   held-out {r['held_out'].upper()}   "
               f"VERDICT {r['verdict'].upper()}")
    raise typer.Exit(0 if r["verdict"] == "pass" else 1)
