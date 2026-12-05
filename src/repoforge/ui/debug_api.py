"""The Debug tab's API: sessions of the step debugger (``repoforge.stepper``).

GET routes read; POST routes act (create, step, re-run, edit, fork, cancel, gate decisions, options). POSTs are
accepted only with the per-launch token the page carries and from the page's own origin (checked in
``ui/server.py``). Every value shown comes from the session's redacted checkpoints and call files.
"""

from __future__ import annotations

import functools
import json
import sqlite3
import time
from pathlib import Path
from typing import Any

from repoforge.stepper import starts
from repoforge.stepper.session import Session, sessions
from repoforge.stepper.store import valid_sid

MAX_VALUE_CHARS = 400_000


def _app(ctx: dict[str, Any]) -> dict[str, Any]:
    return ctx["debug"]


def _sid(q: dict[str, Any], key: str = "sid") -> str:
    sid = str(q.get(key) or "")
    if not valid_sid(sid):
        raise ValueError("bad session id")
    return sid


def _open(q: dict[str, Any], ctx: dict[str, Any], key: str = "sid") -> Session:
    return Session.open(_sid(q, key), _app(ctx))


# -- GET ------------------------------------------------------------------------------------------

def list_sessions(q: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    return {"sessions": sessions(_app(ctx))[:200]}


def start_options(q: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {"specs": starts.list_specs(), "flows": {k: f.name for k, f in starts.FLOWS.items()}}
    try:
        out["grid"] = starts.list_cells()
    except Exception as exc:  # noqa: BLE001 - the grid needs the clone; say why it is missing
        out["grid"] = {"cells": [], "areas": [], "next": None, "error": f"{type(exc).__name__}: {exc}"[:300]}
    out["units"] = _trace_units(ctx)
    return out


def _trace_units(ctx: dict[str, Any]) -> list[dict[str, Any]]:
    db = starts.trace_db(_app(ctx).get("trace_dir"))
    if db is None:
        return []
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        rows = con.execute(
            "SELECT u.unit_id, u.kind, u.label, u.grid_cell, u.data, r.flow, r.run_id FROM units u JOIN runs r "
            "ON r.run_id = u.run_id WHERE (r.flow IN ('localflow', 'localflow-tuned') AND u.kind = 'attempt') "
            "OR (r.flow = 'phase3' AND u.kind IN ('spec', 'task')) ORDER BY r.run_id DESC, u.seq LIMIT 1500").fetchall()
    finally:
        con.close()
    out = []
    for r in rows:
        d = json.loads(r["data"] or "{}")
        out.append({"unit_id": r["unit_id"], "kind": r["kind"], "label": r["label"], "cell": r["grid_cell"],
                    "flow": r["flow"], "run_id": r["run_id"], "verdict": d.get("verdict"), "stage": d.get("stage"),
                    "task_id": d.get("task_id")})
    return out


def session_view(q: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    return _open(q, ctx).view()


def session_state(q: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    s = _open(q, ctx)
    return s.state_keys(q.get("checkpoint") or None)


def session_value(q: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    s = _open(q, ctx)
    raw = s.value(str(q.get("sha") or ""))
    text = json.dumps(raw, indent=1, ensure_ascii=False)
    return {"value": raw if len(text) <= MAX_VALUE_CHARS else None, "cut": len(text) > MAX_VALUE_CHARS,
            "text": text[:MAX_VALUE_CHARS] if len(text) > MAX_VALUE_CHARS else None, "chars": len(text)}


def session_call(q: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    s = _open(q, ctx)
    rec = s.gate.load(str(q.get("id") or ""))
    if rec is None:
        raise ValueError("no such call")
    return {"call": rec}  # wrapped: a call record has its own "error" field, which is not an API error


def session_calls(q: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    s = _open(q, ctx)
    out = []
    for cid in s.gate.history[-500:]:
        rec = s.gate.load(cid)
        if rec:
            out.append({k: rec.get(k) for k in ("id", "step", "role", "n", "model", "state", "action", "seconds",
                                                 "tokens_in", "tokens_out", "parsed", "check", "error", "created")})
    return {"calls": out}


def session_substeps(q: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    s = _open(q, ctx)
    n = int(q["n"]) if str(q.get("n") or "").isdigit() else None
    return {"substeps": s.substeps(n)[-1500:]}


def session_log(q: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    """The step's printed output, and the tail of the newest files it wrote in the session (Docker / Harbor logs)."""
    s = _open(q, ctx)
    n = int(q["n"]) if str(q.get("n") or "").isdigit() else None
    logs = sorted(s.store.log_dir.glob(f"{n:03d}-*.log")) if n is not None else []
    text = logs[0].read_text(encoding="utf-8", errors="replace")[-20000:] if logs else ""
    since = logs[0].stat().st_ctime - 1 if logs else time.time() - 3600
    files = []
    skip = {"state", "checkpoints", "calls", "logs"}
    for p in s.store.dir.rglob("*"):
        rel = p.relative_to(s.store.dir)
        if rel.parts and rel.parts[0] in skip or not p.is_file():
            continue
        if p.name in ("events.jsonl", "substeps.jsonl", "model-calls.jsonl"):
            continue
        if p.suffix in (".txt", ".log", ".xml", ".jsonl", ".out") and p.stat().st_mtime >= since:
            files.append(p)
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    from repoforge.trace.redact import redact_text

    tails = []
    for p in files[:3]:
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()[-80:]
        tails.append({"path": p.relative_to(s.store.dir).as_posix(), "tail": redact_text("\n".join(lines))[0]})
    return {"log": redact_text(text)[0], "files": tails, "running": s.status in ("running", "paused-model")}


def session_recorded(q: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    """The source trace unit's recorded steps (canonical step -> events with artefacts), for comparison."""
    s = _open(q, ctx)
    unit = (s.meta.get("options") or {}).get("recorded_unit")
    if not unit:
        return {"unit": None, "steps": {}}
    return starts.trace_unit(unit, Path(_app(ctx)["trace_dir"]) if _app(ctx).get("trace_dir") else None)


def compare(q: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    """Two sessions aligned by step: each step's latest live run in each (status, reason, written values)."""
    a, b = _open(q, ctx, "a"), _open(q, ctx, "b")
    if a.meta["flow"] != b.meta["flow"]:
        raise ValueError("compare needs two sessions of the same flow")

    def latest(s: Session) -> dict[str, dict[str, Any]]:
        stale = set(s.meta.get("stale", []))
        out: dict[str, dict[str, Any]] = {}
        for c in s.store.checkpoints():
            if c["n"] == 0 or c["n"] in stale or not c["step"] or str(c["step"]).startswith("edit-"):
                continue
            step = s.flow.step(c["step"])
            r = c.get("result") or {}
            out[c["step"]] = {"n": c["n"], "status": r.get("status"), "reason_code": r.get("reason_code"),
                              "reason_text": r.get("reason_text"), "metrics": r.get("metrics"),
                              "values": {k: c["keys"].get(k) for k in step.writes if k in c["keys"]}}
        return out

    la, lb = latest(a), latest(b)
    rows = []
    for st in a.flow.steps:
        x, y = la.get(st.id), lb.get(st.id)
        if not x and not y:
            continue
        keys = sorted(set((x or {}).get("values", {})) | set((y or {}).get("values", {})))
        rows.append({"step": st.id, "name": st.name, "a": x, "b": y,
                     "same": {k: (x or {}).get("values", {}).get(k) == (y or {}).get("values", {}).get(k) for k in keys}})
    return {"a": a.sid, "b": b.sid, "flow": a.meta["flow"], "rows": rows}


def session_input(q: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    """A spec-compiled session's own copy of its spec (what the Spec step loads; editable)."""
    s = _open(q, ctx)
    if s.meta["flow"] != "spec_compiled":
        return {"spec": None}
    argv = s.ensure_engine().state.get("argv") or []
    p = Path(argv[0]) if argv else None
    if p is None or s.store.dir.resolve() not in p.resolve().parents or not p.is_file():
        return {"spec": None}
    return {"spec": p.read_text(encoding="utf-8"), "path": p.name}


# -- captured runs (complete capture) ------------------------------------------------------------

def _store(q: dict[str, Any], ctx: dict[str, Any]) -> Any:
    from repoforge.stepper.store import SessionStore

    st = SessionStore(_sid(q), _app(ctx).get("root"))
    if not st.meta():
        raise ValueError("no such session")
    return st


def runs(q: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    """Every captured run (a batch CLI or script run is a session) and every debug session, newest first."""
    from repoforge.stepper.maint import run_type

    out = []
    for m in sessions(_app(ctx))[:400]:
        v = None
        vp = Path(_app(ctx).get("root") or "") / m["sid"] / "verify.json" if _app(ctx).get("root") else None
        if vp is not None and vp.is_file():
            v = json.loads(vp.read_text(encoding="utf-8")).get("summary")
        out.append({"sid": m["sid"], "type": run_type(m), "kind": m.get("kind") or "debug", "flow": m.get("flow"),
                    "status": m.get("status"), "exit_code": m.get("exit_code"), "created": m.get("created"),
                    "seconds": m.get("seconds"), "tags": m.get("tags") or [], "capture": m.get("capture"),
                    "parent": m.get("parent"), "verify": v})
    return {"runs": out}


def run_view(q: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    """One run's steps: every checkpoint (nested flows included), each with what makes it re-runnable."""
    st = _store(q, ctx)
    meta = st.meta()
    rows = []
    for c in st.checkpoints():
        if not c.get("step"):
            continue
        flow = c.get("flow") or meta.get("flow")
        r = c.get("result") or {}
        has_flow = flow in starts.FLOWS
        why = None if has_flow and c.get("from") else ("no debugger flow for " + str(flow) if not has_flow
                                                        else "recorded before 'from' checkpoints existed")
        rows.append({"checkpoint": c["name"], "n": c["n"], "flow": flow, "scope": c.get("scope"),
                     "nested": bool(c.get("nested")), "step": c["step"], "status": r.get("status"),
                     "reason_code": r.get("reason_code"), "reason_text": r.get("reason_text"),
                     "seconds": r.get("seconds"), "rerunnable": why is None, "why_not": why,
                     "rerun": c.get("rerun"), "from": c.get("from"),
                     "not_stored": sorted((c.get("not_stored") or {}).keys()),
                     "help": step_help(flow, c["step"], meta.get("entry") or {})})
    sess = st.capture("session") or {}
    verify = json.loads((st.dir / "verify.json").read_text(encoding="utf-8")) if (st.dir / "verify.json").is_file() else None
    return {"meta": meta, "steps": rows, "environment": sess.get("environment"), "models": sess.get("models"),
            "tools": sess.get("tools"), "counts": sess.get("counts"), "verify": verify}


def step_help(flow: str | None, step: str, entry: dict[str, Any]) -> dict[str, Any] | None:
    """What a step does, for the run page's tooltip: the flow definition's own text (the session view shows the same).
    An entry point's single ``run`` step is described by the command's help or the script's docstring."""
    fl = starts.FLOWS.get(flow or "")
    s = next((x for x in fl.steps if x.id == step), None) if fl else None
    if s is None:
        return None
    out = {"name": s.name, "canonical": s.canonical, "explain": s.explain, "passes": s.passes, "model": s.model,
           "loops": s.loops, "harbor": s.harbor}
    if flow == "entry":
        what = entry_help(entry.get("kind"), entry.get("command") or entry.get("path") or "")
        if what:
            out["name"] = ("repoforge " + entry["command"]) if entry.get("kind") == "cli" else str(entry.get("path"))
            out["what"] = what
    return out


@functools.lru_cache(maxsize=256)
def entry_help(kind: str | None, which: str) -> str | None:
    """A CLI command's help text (Typer), or a script's module docstring: its first paragraph, on one line."""
    import ast
    import re

    text = None
    try:
        if kind == "cli" and which:
            import typer

            from repoforge import cli as rcli

            cmd: Any = typer.main.get_command(rcli.app)
            for w in which.split():
                cmd = cmd.commands[w]
            text = cmd.help or cmd.short_help
        elif kind == "script" and which:
            p = Path(which) if Path(which).is_absolute() else Path(__file__).resolve().parents[3] / which
            text = ast.get_docstring(ast.parse(p.read_text(encoding="utf-8")))
    except (KeyError, AttributeError, OSError, SyntaxError, ValueError):
        return None
    if not text:
        return None
    para = re.split(r"\n\s*\n", text.strip())[0]
    para = re.sub(r"\s+", " ", para.replace("``", "`")).strip()
    return para[:700] + ("…" if len(para) > 700 else "")


def capture_tree(q: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    st = _store(q, ctx)
    name = str(q.get("checkpoint") or "")
    tree = st.capture(name)
    m = st.manifest(name) if name != "session" else {}
    return {"tree": tree, "manifest": {k: m.get(k) for k in ("n", "step", "flow", "scope", "from", "rerun", "keys",
                                                              "not_stored", "runtime_opts", "result")}}


def blob(q: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    """A stored content blob (already redacted when stored), as text when it decodes, capped for display."""
    from repoforge.stepper.capture import Blobs
    from repoforge.trace.redact import redact_text

    root = _app(ctx).get("root")
    data = Blobs(Path(root)).get(str(q.get("sha") or "")) if root else None
    if data is None:
        return {"found": False}
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return {"found": True, "binary": True, "size": len(data)}
    return {"found": True, "size": len(data), "text": redact_text(text[:MAX_VALUE_CHARS])[0],
            "truncated": len(text) > MAX_VALUE_CHARS}


GET_ROUTES = {
    "debug/runs": runs, "debug/run": run_view, "debug/capture": capture_tree, "debug/blob": blob,
    "debug/input": session_input,
    "debug/sessions": list_sessions, "debug/starts": start_options, "debug/session": session_view,
    "debug/state": session_state, "debug/value": session_value, "debug/call": session_call,
    "debug/calls": session_calls, "debug/substeps": session_substeps, "debug/log": session_log,
    "debug/recorded": session_recorded, "debug/compare": compare,
}


# -- POST -----------------------------------------------------------------------------------------

def create(body: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    kind = body.get("kind")
    opts: dict[str, Any] = {"gate_mode": body.get("gate_mode") or "pause",
                            "skip_validation": bool(body.get("skip_validation")),
                            "breakpoints": list(body.get("breakpoints") or [])}
    if kind == "spec":
        s = Session.create(_app(ctx), "spec_compiled", {"kind": "spec", "spec": str(body["spec"]),
                                                       "model": bool(body.get("model"))}, options=opts)
    elif kind in ("cell", "planner"):
        lf = {k: body[k] for k in ("tuning", "seed", "idea_candidates") if body.get(k) not in (None, "")}
        start = {"kind": kind}
        if kind == "cell":
            start["cell"] = {k: body["cell"][k] for k in ("task_type", "area", "rule_kind", "api_surface", "rule_count")}
        s = Session.create(_app(ctx), "localflow", start, options={**opts, **lf})
    elif kind == "trace":
        flow, start, extra = trace_start(str(body["unit_id"]), body, ctx)
        s = Session.create(_app(ctx), flow, start, options={**opts, **extra})
    else:
        raise ValueError("kind must be spec, cell, planner or trace")
    return {"sid": s.sid}


def trace_start(unit_id: str, body: dict[str, Any], ctx: dict[str, Any]) -> tuple[str, dict[str, Any], dict[str, Any]]:
    """A session that starts where a past unit started, with its recorded outputs (and calls) to compare."""
    app = _app(ctx)
    info = starts.trace_unit(unit_id, Path(app["trace_dir"]) if app.get("trace_dir") else None)
    u, run = info["unit"], info["run"] or {}
    recorded_steps = sorted(info["steps"])
    if run.get("flow") in ("localflow", "localflow-tuned"):
        wt = Path(run["worktree"]) if run.get("worktree") else None
        if wt is None or not wt.is_absolute():
            wt = (starts.REPO_ROOT.parent / Path(run.get("worktree") or "")).resolve()
        run_dir = wt / "drafts" / str(run.get("label") or "")
        attempt = unit_id.rsplit(":", 1)[-1]
        brief = json.loads((run_dir / attempt / "brief.json").read_text(encoding="utf-8"))
        settings = json.loads((run_dir / "settings.json").read_text(encoding="utf-8")) \
            if (run_dir / "settings.json").is_file() else {}
        if not settings.get("plan_from"):
            # brief.json is written with sorted keys, but a run that planned in memory sent its cell to the model in
            # the planner's field order (B's prompt renders the cell without sorting); a run with --plan-from read a
            # sorted plan.json, so its order is the sorted one. Restore the order that run actually used.
            from dataclasses import fields

            from repoforge.generation.planner import Cell

            cell = brief["cell"]
            brief["cell"] = {f.name: cell[f.name] for f in fields(Cell) if f.name in cell} | \
                {k: v for k, v in cell.items() if k not in {f.name for f in fields(Cell)}}
        seed = None
        for p in sorted((run_dir / attempt).glob("*-1.json"))[:1]:
            seed = json.loads(p.read_text(encoding="utf-8")).get("seed")
        earlier = []
        for a in sorted(run_dir.glob("a[0-9]*")):
            if a.name >= attempt:
                break
            aj = a / "attempt.json"
            if aj.is_file():
                tid = json.loads(aj.read_text(encoding="utf-8")).get("task_id")
                if tid:
                    earlier.append(tid)
        extra = {"recorded_unit": unit_id, "recorded_steps": recorded_steps,
                 "recorded_attempt": {"run_dir": run_dir.as_posix(), "attempt": attempt},
                 "seed": int(body.get("seed") if body.get("seed") not in (None, "") else (seed or brief.get("seed") or 0)),
                 "tuning": (settings.get("tuning") or {}).get("profile") or body.get("tuning") or "none",
                 "idea_candidates": settings.get("idea_candidates", 8), "code_model": settings.get("code_model"),
                 "extra_existing_ids": earlier,
                 "clone": str(body.get("clone") or (wt / "workspace" / starts.default_adapter())),
                 "contract_roots": [str(x) for x in (body.get("contract_roots")
                                                    or [wt / "contracts" / starts.default_adapter()])],
                 "examples_root": str(body.get("examples_root") or (wt / "drafts"))}
        return "localflow", {"kind": "trace", "unit_id": unit_id, "brief": brief, "attempt_id": attempt}, extra
    if run.get("flow") == "phase3":
        tid = str(u["label"])
        cands = [starts.REPO_ROOT / "contracts" / "research-ir" / tid / "spec.ir.yaml",
                 *sorted((starts.REPO_ROOT / "specs").glob(f"**/{tid}.ir.yaml"))]
        spec = next((p for p in cands if p.is_file()), None)
        if spec is None:
            raise ValueError(f"no spec named {tid} in this repository (replay commits start from their spec file)")
        return ("spec_compiled", {"kind": "trace", "unit_id": unit_id, "spec": spec.relative_to(starts.REPO_ROOT).as_posix(),
                                  "model": True},
                {"recorded_unit": unit_id, "recorded_steps": recorded_steps})
    raise ValueError("sessions start from local-flow attempts and Phase 3 spec units")


def control(body: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    s = _open(body, ctx)
    action = body.get("action")
    if action in ("step", "run_to", "breakpoint", "first_failure", "rerun"):
        args = {"step": body["step"]} if action in ("run_to", "rerun") else {}
        s.start(action, **args)
    elif action == "cancel":
        s.cancel()
    elif action == "rewind":
        s.rewind(str(body["step"]))
    else:
        raise ValueError("unknown action")
    return {"ok": True, "status": s.status}


def edit(body: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    s = _open(body, ctx)
    s.edit(str(body["step"]), str(body["key"]), body["value"])
    return {"ok": True}


def fork(body: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    s = _open(body, ctx)
    child = s.fork(str(body["checkpoint"]))
    return {"sid": child.sid}


def option(body: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    s = _open(body, ctx)
    s.set_option(str(body["key"]), body.get("value"))
    return {"ok": True}


def decide(body: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    s = _open(body, ctx)
    data = {k: body[k] for k in ("system", "prompt", "params", "text") if k in body}
    s.gate.decide(str(body["call"]), str(body["action"]), **data)
    return {"ok": True}


def from_here(body: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    """Debug from here: a new debug session positioned just before the checkpoint's step (any run, any step)."""
    from repoforge.stepper import fromhere

    mode = str(body.get("gate_mode") or "pause")
    if mode not in ("pause", "auto", "recorded"):
        raise ValueError("gate_mode must be pause, auto or recorded")
    sess = fromhere.create(_app(ctx), _sid(body), str(body["checkpoint"]), gate_mode=mode,
                           skip_validation=bool(body.get("skip_validation")))
    return {"sid": sess.sid}


POST_ROUTES = {"debug/create": create, "debug/control": control, "debug/edit": edit, "debug/fork": fork,
               "debug/option": option, "debug/decide": decide, "debug/from-here": from_here}
