"""``repoforge promote status``: one screen per group: its demand items, each gate, the key numbers.

Calibration and the held-out check are recomputed from committed files (``gate.run``: no model, no network). The
slower gates (the law run, Lean) are read from ``promote/records.json``, which ``scripts/research/promote_records.py``
writes from real runs.
"""

from __future__ import annotations

import json
from typing import Any

from repoforge.promote import gate
from repoforge.promote import paths as P

MARK = {"pass": "PASS", "fail": "FAIL", "not run": "not run", "skipped": "skipped"}


def _load(p: Any) -> Any:
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}


def calls_used() -> tuple[int, set[str]]:
    if not P.CALLS_LOG.is_file():
        return 0, set()
    rows = [json.loads(x) for x in P.CALLS_LOG.read_text(encoding="utf-8").splitlines() if x.strip()]
    return len(rows), {r.get("model", "?") for r in rows}


def collect(group: str | None = None) -> dict[str, Any]:
    choice = _load(P.DATA / "demand" / "choice.json")
    group = group or choice.get("group")
    if not group or not gate.group_file(group).is_file():
        raise SystemExit(f"no promotion group {group!r} (see promote/groups/)")
    g = json.loads(gate.group_file(group).read_text(encoding="utf-8"))
    rec = _load(P.DATA / "records.json").get(group, {})
    ga = gate.run(group)
    items = {it["id"]: it for it in _load(P.DATA / "demand" / "items.json") or []}
    sc = choice.get("score", {}) if choice.get("group") == group else {}
    laws = rec.get("laws", {})
    lean = rec.get("lean", {})
    hybrid = rec.get("hybrid", {"status": "not run"})
    gates = [
        ("demand", "pass" if sc.get("items", 0) >= 2 or choice.get("single_item_exception") else "fail",
         f"{sc.get('items', '?')} items, {sc.get('verified', '?')} verified, score {sc.get('score', '?')}"),
        ("operation", "pass" if laws.get("failed") == 0 and laws.get("passed", 0) > 0 else
         ("fail" if laws else "not run"),
         f"{g['op']}: laws+unit {laws.get('passed', '?')} passed, {laws.get('failed', '?')} failed"),
        ("calibration", ga["calibration"], "; ".join(
            f"{r['before']['agree']}/{r['before']['cases']} -> {r['agree']}/{r['cases']}" if r.get("before")
            else f"{r.get('agree')}/{r.get('cases')}" for r in ga["items"] if r["role"] == "calibration")),
        ("held-out", ga["held_out"], "; ".join(
            f"{r.get('agree')}/{r.get('cases')}, op unchanged: {'yes' if ga['op_unchanged_since_freeze'] else 'NO'}"
            for r in ga["items"] if r["role"] == "held-out")),
        ("hybrid task", hybrid.get("status", "not run"), hybrid.get("why", "")),
        ("lean", lean.get("status", "not run"),
         f"laws {lean.get('proved', '?')}/{lean.get('laws', '?')} proved, cross-check "
         f"{lean.get('disagreements', '?')} diffs on {lean.get('inputs', '?')}" if lean else ""),
    ]
    n, models = calls_used()
    return {"group": group, "op": g["op"], "items": g["items"], "item_info": items, "gates": gates,
            "verdict": ga["verdict"], "frozen_commit": g.get("frozen_commit"), "calls": n, "models": sorted(models),
            "held_out_misses": [d["id"] for r in ga["items"] if r["role"] == "held-out"
                                for d in r.get("disagreements", [])]}


def render(s: dict[str, Any]) -> str:
    w = 78
    out = [f"Promotion  {s['group']}  ->  op {s['op']}", "-" * w, "Demand items"]
    for it in s["items"]:
        info = s["item_info"].get(it["id"], {})
        src = info.get("source", "")
        ver = "verified" if info.get("verified") else ""
        out.append(f"  {it['role']:<12} {it['id']:<34} {src:<15} {ver}")
    out += ["-" * w, f"{'Gate':<13} {'Result':<8} Numbers"]
    for name, st, num in s["gates"]:
        out.append(f"{name:<13} {MARK.get(st, st):<8} {num}"[:w])
    out += ["-" * w,
            f"Gate A (model-led -> hybrid): {MARK.get(s['verdict'], s['verdict'])}"
            + (f"   held-out misses: {', '.join(s['held_out_misses'])}" if s["held_out_misses"] else ""),
            f"Op frozen at {str(s['frozen_commit'])[:12]}   model calls {s['calls']}/{P.BUDGET} "
            f"({', '.join(s['models']) or 'none'})"]
    return "\n".join(out)
