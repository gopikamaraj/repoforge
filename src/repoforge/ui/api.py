"""The trace UI's read-only JSON API over the sqlite index. Every function takes a connection and a dict of query
parameters and returns JSON-ready data. Nothing here writes, and nothing runs a command."""

from __future__ import annotations

import json
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from repoforge.trace import reasons, steps
from repoforge.trace.store import artifact_bytes

FAILS = ("fail", "error")
MAX_TEXT = 400_000


def _rows(cur: sqlite3.Cursor) -> list[dict[str, Any]]:
    return [dict(r) for r in cur.fetchall()]


def _list(q: dict[str, str], key: str) -> list[str]:
    v = q.get(key) or ""
    return [x for x in v.split(",") if x]


def _where(q: dict[str, str], cols: dict[str, str]) -> tuple[str, list[Any]]:
    """AND-ed ``col IN (...)`` filters for every query key in ``cols`` (key -> column)."""
    parts, args = [], []
    for key, col in cols.items():
        vals = _list(q, key)
        if vals:
            parts.append(f"{col} IN ({','.join('?' * len(vals))})")
            args += vals
    return (" AND ".join(parts) or "1=1"), args


def _seed_help(root: Path | None) -> dict[str, dict[str, str]]:
    """Help text per step: the explorer's seed.json when present, else the built-in text."""
    help_ = {k: dict(v) for k, v in steps.HELP.items()}
    for cand in ([root / "docs" / "research" / "explorer" / "seed.json"] if root else []):
        if cand.is_file():
            try:
                for s in json.loads(cand.read_text(encoding="utf-8")).get("steps", []):
                    if s.get("id") in help_:
                        help_[s["id"]].update({k: s[k] for k in ("plain", "detail") if s.get(k)})
            except ValueError:
                pass
    return help_


def meta(con: sqlite3.Connection, q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:
    flows = [r[0] for r in con.execute("SELECT DISTINCT flow FROM runs ORDER BY flow")]
    runs = [r[0] for r in con.execute("SELECT run_id FROM runs ORDER BY run_id")]
    used = [r[0] for r in con.execute("SELECT DISTINCT reason_code FROM steps WHERE reason_code IS NOT NULL "
                                      "UNION SELECT DISTINCT reason_code FROM model_calls WHERE reason_code IS NOT NULL")]
    return {"steps": steps.STEPS, "help": _seed_help(ctx.get("repo_root")), "rungs": steps.RUNGS,
            "statuses": steps.STATUSES, "reasons": reasons.CODES, "reasons_used": sorted(used), "flows": flows,
            "runs": runs}


# -- runs ---------------------------------------------------------------------------------------------


def _accepted_units(con: sqlite3.Connection, run_ids: list[str] | None = None) -> dict[str, set[str]]:
    """unit ids that ended ACCEPTED / encodable / agent-solved, per run."""
    out: dict[str, set[str]] = defaultdict(set)
    sql = ("SELECT run_id, unit_id, step, substep, status FROM steps WHERE "
           "((step='validate' AND substep='verdict') OR step='agents' OR "
           "(step='replay' AND substep LIKE 'complete%')) ORDER BY seq")
    last: dict[tuple[str, str, str], str] = {}
    for r in con.execute(sql):
        last[(r[0], r[1], r[2])] = r[4]
    for (rid, uid, _st), status in last.items():
        if status == "pass" and (run_ids is None or rid in run_ids):
            out[rid].add(uid)
    return out


def runs(con: sqlite3.Connection, q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:
    where, args = _where(q, {"flow": "flow", "run": "run_id", "source": "source"})
    rs = _rows(con.execute(f"SELECT * FROM runs WHERE {where} ORDER BY flow, started, run_id", args))
    acc = _accepted_units(con)
    units = Counter()
    top = Counter()
    for r in con.execute("SELECT run_id, parent_id FROM units"):
        units[r[0]] += 1
        if r[1] is None:
            top[r[0]] += 1
    calls = Counter(dict(con.execute("SELECT run_id, count(*) FROM model_calls GROUP BY run_id").fetchall()))
    fails = Counter(dict(con.execute("SELECT run_id, count(*) FROM steps WHERE status IN ('fail','error') "
                                     "GROUP BY run_id").fetchall()))
    for r in rs:
        for k in ("models", "settings", "missing", "extra"):
            r[k] = json.loads(r[k]) if r.get(k) else None
        r["units"] = units[r["run_id"]]
        r["units_in"] = top[r["run_id"]]
        r["accepted"] = len(acc.get(r["run_id"], ()))
        r["model_calls"] = calls[r["run_id"]]
        r["failures"] = fails[r["run_id"]]
    return {"runs": rs}


# -- trace grid ---------------------------------------------------------------------------------------


def _cell_status(evs: list[dict[str, Any]]) -> dict[str, Any]:
    verdicts = [e for e in evs if e["substep"] == "verdict"]
    sts = [e["status"] for e in evs]
    if verdicts:
        status = verdicts[-1]["status"]
    elif any(s in FAILS for s in sts):
        status = "error" if "error" in sts and "fail" not in sts else "fail"
    elif "pass" in sts:
        status = "pass"
    elif "reject" in sts:
        status = "reject"
    else:
        status = "skip"
    first_bad = next((e for e in evs if e["status"] in FAILS), None)
    reason_ev = (verdicts[-1] if verdicts and status in FAILS else first_bad) or next(
        (e for e in evs if e["status"] in ("reject", "skip") and e["reason_code"]), None)
    rungs = sorted({e["rung"] for e in evs if e["rung"]})
    return {"status": status, "rungs": rungs, "n": len(evs), "counts": dict(Counter(sts)),
            "reason_code": reason_ev["reason_code"] if reason_ev else None,
            "reason_text": (reason_ev["reason_text"] or "")[:300] if reason_ev else None,
            "first": evs[0]["step_id"]}


def trace(con: sqlite3.Connection, q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:
    run_ids = _list(q, "run")
    if not run_ids and q.get("flow"):
        run_ids = [r[0] for r in con.execute(
            f"SELECT run_id FROM runs WHERE flow IN ({','.join('?' * len(_list(q, 'flow')))})", _list(q, "flow"))]
    if not run_ids:
        return {"units": [], "error": "choose a run (or a flow)"}
    ph = ",".join("?" * len(run_ids))
    units = _rows(con.execute(f"SELECT unit_id, run_id, kind, label, grid_cell, parent_id, data FROM units "
                              f"WHERE run_id IN ({ph}) ORDER BY run_id, seq", run_ids))
    kinds = _list(q, "kind")
    if kinds:
        units = [u for u in units if u["kind"] in kinds]
    evs = _rows(con.execute(f"SELECT step_id, unit_id, step, substep, rung, status, reason_code, reason_text, seq "
                            f"FROM steps WHERE run_id IN ({ph}) ORDER BY run_id, seq", run_ids))
    cells: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for e in evs:
        cells[e["unit_id"]][e["step"]].append(e)
    out = []
    f_step, f_rung, f_status, f_reason = _list(q, "step"), _list(q, "rung"), _list(q, "status"), _list(q, "reason")
    for u in units:
        row = {k: u[k] for k in ("unit_id", "run_id", "kind", "label", "grid_cell", "parent_id")}
        data = json.loads(u["data"] or "{}")
        row["verdict"] = data.get("verdict") or data.get("stop")
        row["cells"] = {st: _cell_status(e) for st, e in cells.get(u["unit_id"], {}).items()}
        cs = row["cells"]
        if f_step or f_rung or f_status or f_reason:
            keep = False
            for st, c in cs.items():
                if f_step and st not in f_step:
                    continue
                if f_rung and not set(c["rungs"]) & set(f_rung):
                    continue
                if f_status and c["status"] not in f_status:
                    continue
                if f_reason and c["reason_code"] not in f_reason:
                    continue
                keep = True
            if not keep:
                continue
        out.append(row)
    limit = int(q.get("limit") or 3000)
    used_steps = [s for s in steps.STEPS if any(s in r["cells"] for r in out)]
    return {"units": out[:limit], "total": len(out), "steps": used_steps, "runs": run_ids}


# -- step / cell detail -------------------------------------------------------------------------------


def _artifacts(con: sqlite3.Connection, step_ids: list[str]) -> dict[str, list[dict[str, Any]]]:
    if not step_ids:
        return {}
    ph = ",".join("?" * len(step_ids))
    out: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in _rows(con.execute(f"SELECT sa.step_id, sa.role, sa.pos, sa.sha256, sa.kind, sa.name, a.size, "
                               f"a.original_path, a.truncated FROM step_artifacts sa LEFT JOIN artifacts a "
                               f"ON a.sha256 = sa.sha256 WHERE sa.step_id IN ({ph}) ORDER BY sa.step_id, sa.role, "
                               f"sa.pos", step_ids)):
        out[r["step_id"]].append(r)
    return out


def _rerun(run: dict[str, Any], unit: dict[str, Any], ev: dict[str, Any], arts: list[dict[str, Any]]) -> str:
    """The command that would re-run this step, as text. Never executed."""
    flow = run["flow"] or ""
    spec = next((a["original_path"] for a in arts if a.get("kind") == "ir" and a.get("original_path")), None)
    raw = (unit or {}).get("data") or {}
    data = json.loads(raw) if isinstance(raw, str) else raw
    if flow.startswith("localflow") or flow == "step3":
        label = (run.get("label") or "").removeprefix("dev/")
        tuning = "all" if flow == "localflow-tuned" else "none"
        extra = f" --tuning {tuning}" if flow != "step3" else ""
        flow_opt = " --flow local" if flow != "step3" else ""
        return (f"repoforge factory generate{flow_opt}{extra} --plan-from drafts/{label} --seed <seed of {label}> "
                f"--max-attempts <attempt number of {unit.get('label', '').split()[0] if unit else '?'}>  "
                f"# attempt-level re-run; steps are not re-runnable alone")
    if ev["step"] == "validate":
        pkg = unit.get("label") if unit else "<package>"
        return f"repoforge task validate tasks/<dir>/{pkg}"
    if flow.startswith("phase"):
        if unit and unit.get("kind") == "commit" and spec:
            return f"uv run --no-sync python scripts/research/replay.py {spec}"
        if unit and unit.get("kind") in ("spec", "mutant"):
            model = " --model" if flow == "phase3" else ""
            return f"uv run --no-sync python scripts/research/pipeline.py {spec or '<spec.ir.yaml>'}{model}"
    if flow == "wave1":
        return f"python scripts/research/w1_agent.py {data.get('package') or '<package>'} {data.get('agent') or 'A1'} 1"
    return "(no re-run command known for this step)"


def cell(con: sqlite3.Connection, q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:
    """Everything about one (unit, step) cell, or one step event (``id``)."""
    sid = q.get("id")
    if sid:
        ev0 = con.execute("SELECT unit_id, step FROM steps WHERE step_id=?", (sid,)).fetchone()
        if not ev0:
            return {"error": "no such step"}
        unit_id, step = ev0[0], ev0[1]
    else:
        unit_id, step = q.get("unit"), q.get("step")
    unit = con.execute("SELECT * FROM units WHERE unit_id=?", (unit_id,)).fetchone()
    unit = dict(unit) if unit else {"unit_id": unit_id, "run_id": None}
    evs = _rows(con.execute("SELECT * FROM steps WHERE unit_id=? AND step=? ORDER BY seq", (unit_id, step)))
    if not evs:
        return {"error": "no events for this cell", "unit": unit}
    run = dict(con.execute("SELECT * FROM runs WHERE run_id=?", (evs[0]["run_id"],)).fetchone())
    arts = _artifacts(con, [e["step_id"] for e in evs])
    for e in evs:
        e["metrics"] = json.loads(e["metrics"] or "{}")
        e["artifacts"] = arts.get(e["step_id"], [])
    calls = _rows(con.execute("SELECT call_id, role, substep, model, round, tokens_in, tokens_out, hit_output_cap, "
                              "parse_ok, accepted, reason_code, reason_text, status FROM model_calls "
                              "WHERE unit_id=? AND (step=? OR step IS NULL) ORDER BY seq", (unit_id, step)))
    timeline = _rows(con.execute("SELECT step, substep, status, rung, reason_code, step_id FROM steps "
                                 "WHERE unit_id=? ORDER BY seq", (unit_id,)))
    children = _rows(con.execute("SELECT unit_id, kind, label FROM units WHERE parent_id=? ORDER BY seq", (unit_id,)))
    parent = None
    if unit.get("parent_id"):
        p = con.execute("SELECT unit_id, kind, label FROM units WHERE unit_id=?", (unit["parent_id"],)).fetchone()
        parent = dict(p) if p else None
    all_arts = [a for e in evs for a in e["artifacts"]]
    unit["data"] = json.loads(unit.get("data") or "{}") if isinstance(unit.get("data"), str) else unit.get("data")
    return {"unit": unit, "step": step, "events": evs, "calls": calls, "timeline": timeline, "children": children,
            "parent": parent, "run": {k: run[k] for k in ("run_id", "flow", "label", "source", "completeness")},
            "status": _cell_status(evs), "rerun": _rerun(run, unit, evs[0], all_arts)}


def artifact(con: sqlite3.Connection, q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:
    sha = q.get("sha") or ""
    row = con.execute("SELECT * FROM artifacts WHERE sha256=?", (sha,)).fetchone()
    data = artifact_bytes(sha, ctx.get("trace_root"))
    if data is None:
        return {"error": "no such artefact"}
    text = data.decode("utf-8", errors="replace")
    cut = len(text) > MAX_TEXT
    return {"sha256": sha, "meta": dict(row) if row else None, "text": text[:MAX_TEXT], "cut": cut,
            "size": len(data)}


# -- model calls --------------------------------------------------------------------------------------


CALL_FILTERS = {"run": "c.run_id", "step": "c.step", "role": "c.role", "model": "c.model", "reason": "c.reason_code",
                "template": "c.prompt_template_sha", "flow": "r.flow", "unit": "c.unit_id"}


def calls(con: sqlite3.Connection, q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:
    where, args = _where(q, CALL_FILTERS)
    for key, col in (("accepted", "c.accepted"), ("cap", "c.hit_output_cap"), ("parse", "c.parse_ok")):
        if q.get(key) in ("0", "1"):
            where += f" AND {col} = ?"
            args.append(int(q[key]))
    total = con.execute(f"SELECT count(*) FROM model_calls c JOIN runs r ON r.run_id=c.run_id WHERE {where}",
                        args).fetchone()[0]
    limit, offset = min(int(q.get("limit") or 500), 5000), int(q.get("offset") or 0)
    rows = _rows(con.execute(f"SELECT c.call_id, c.run_id, r.flow, c.unit_id, c.step, c.substep, c.role, c.model, "
                             f"c.round, c.tokens_in, c.tokens_out, c.hit_output_cap, c.parse_ok, c.accepted, "
                             f"c.reason_code, c.reason_text, c.duration_ms, c.prompt_template_sha, c.status "
                             f"FROM model_calls c JOIN runs r ON r.run_id=c.run_id WHERE {where} "
                             f"ORDER BY c.run_id, c.seq LIMIT ? OFFSET ?", args + [limit, offset]))
    return {"calls": rows, "total": total, "limit": limit, "offset": offset}


def call(con: sqlite3.Connection, q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:
    r = con.execute("SELECT c.*, r.flow FROM model_calls c JOIN runs r ON r.run_id=c.run_id WHERE call_id=?",
                    (q.get("id"),)).fetchone()
    if not r:
        return {"error": "no such call"}
    d = dict(r)
    d["params"] = json.loads(d["params"] or "{}")
    for k in ("system", "prompt", "response"):
        b = artifact_bytes(d.get(f"{k}_sha") or "", ctx.get("trace_root")) if d.get(f"{k}_sha") else None
        txt = b.decode("utf-8", errors="replace") if b is not None else None
        d[k] = txt[:MAX_TEXT] if txt is not None else None
    d["reason_help"] = reasons.CODES.get(d.get("reason_code") or "")
    return d


def templates(con: sqlite3.Connection, q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:
    where, args = _where(q, CALL_FILTERS)
    rows = _rows(con.execute(
        f"SELECT c.prompt_template_sha AS template, c.role, c.step, group_concat(DISTINCT r.flow) AS flows, "
        f"group_concat(DISTINCT c.model) AS models, count(*) AS n, "
        f"sum(c.accepted = 1) AS accepted, sum(c.accepted IS NOT NULL) AS judged, "
        f"sum(c.hit_output_cap = 1) AS capped, avg(c.tokens_in) AS mean_in, avg(c.tokens_out) AS mean_out, "
        f"min(c.t_start) AS first_seen, max(c.t_start) AS last_seen, min(c.call_id) AS sample "
        f"FROM model_calls c JOIN runs r ON r.run_id=c.run_id WHERE {where} AND c.prompt_template_sha IS NOT NULL "
        f"GROUP BY c.prompt_template_sha, c.role, c.step ORDER BY c.role, c.step, first_seen", args))
    for r in rows:
        r["acceptance"] = (r["accepted"] / r["judged"]) if r["judged"] else None
        r["cap_rate"] = r["capped"] / r["n"] if r["n"] else None
    return {"templates": rows}


# -- breaks -------------------------------------------------------------------------------------------


def _cells_for(con: sqlite3.Connection, q: dict[str, str]) -> tuple[dict[tuple[str, str], list[dict[str, Any]]],
                                                                     dict[str, str]]:
    where, args = _where(q, {"run": "s.run_id", "flow": "r.flow", "rung": "s.rung"})
    evs = _rows(con.execute(f"SELECT s.step_id, s.run_id, s.unit_id, s.step, s.substep, s.rung, s.status, "
                            f"s.reason_code, s.reason_text, s.seq FROM steps s JOIN runs r ON r.run_id=s.run_id "
                            f"WHERE {where} AND NOT (s.status='skip' AND s.reason_code='not_recorded') "
                            f"ORDER BY s.run_id, s.seq", args))
    cells: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for e in evs:
        cells[(e["unit_id"], e["step"])].append(e)
    labels = dict(con.execute("SELECT unit_id, label FROM units").fetchall())
    return cells, labels


def breaks(con: sqlite3.Connection, q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:
    cells, _labels = _cells_for(con, q)
    funnel: dict[str, dict[str, Any]] = {s: {"step": s, "entered": 0, "passed": 0, "failed": 0, "rejected": 0,
                                             "skipped": 0, "reasons": Counter()} for s in steps.STEPS}
    first_fail: dict[str, tuple[int, str, str | None]] = {}
    rung_tab: dict[str, dict[str, dict[str, int]]] = defaultdict(lambda: defaultdict(lambda: {"events": 0,
                                                                                               "passed": 0}))
    for (uid, st), evs in cells.items():
        c = _cell_status(evs)
        f = funnel.setdefault(st, {"step": st, "entered": 0, "passed": 0, "failed": 0, "rejected": 0, "skipped": 0,
                                   "reasons": Counter()})
        f["entered"] += 1
        key = {"pass": "passed", "fail": "failed", "error": "failed", "reject": "rejected", "skip": "skipped"}[c["status"]]
        f[key] += 1
        if c["status"] in FAILS:
            f["reasons"][c["reason_code"] or "unclassified"] += 1
        for e in evs:
            if e["status"] in FAILS and (uid not in first_fail or e["seq"] < first_fail[uid][0]):
                first_fail[uid] = (e["seq"], st, e["reason_code"])
            r = e["rung"] or "?"
            rung_tab[st][r]["events"] += 1
            rung_tab[st][r]["passed"] += e["status"] == "pass"
    ff = Counter((st, rc) for _seq, st, rc in first_fail.values())
    first = defaultdict(Counter)
    for (st, rc), n in ff.items():
        first[st][rc or "unclassified"] += n
    out = []
    for s in steps.STEPS:
        f = funnel[s]
        if f["entered"]:
            out.append({**f, "reasons": f["reasons"].most_common(), "first_fail": first[s].most_common(),
                        "rungs": {k: dict(v) for k, v in rung_tab[s].items()}})
    return {"funnel": out, "units_with_failure": len(first_fail)}


def break_units(con: sqlite3.Connection, q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:
    """Units whose cell at ``step`` failed for ``reason`` (``first=1``: only where it was the unit's first failure)."""
    cells, labels = _cells_for(con, q)
    want_step, want_reason = q.get("step"), q.get("reason")
    firsts: dict[str, tuple[int, str]] = {}
    if q.get("first") == "1":
        for (uid, st), evs in cells.items():
            for e in evs:
                if e["status"] in FAILS and (uid not in firsts or e["seq"] < firsts[uid][0]):
                    firsts[uid] = (e["seq"], st)
    out = []
    for (uid, st), evs in cells.items():
        if want_step and st != want_step:
            continue
        c = _cell_status(evs)
        if c["status"] not in FAILS:
            continue
        if want_reason and (c["reason_code"] or "unclassified") != want_reason:
            continue
        if firsts and firsts.get(uid, (0, None))[1] != st:
            continue
        out.append({"unit_id": uid, "label": labels.get(uid), "step": st, "run_id": evs[0]["run_id"],
                    "reason_code": c["reason_code"], "reason_text": c["reason_text"], "step_id": c["first"]})
    out.sort(key=lambda r: (r["run_id"], r["unit_id"]))
    return {"units": out[:2000], "total": len(out)}


# -- coverage -----------------------------------------------------------------------------------------


def _facts(con: sqlite3.Connection, kind: str, q: dict[str, str]) -> list[dict[str, Any]]:
    where, args = _where(q, {"run": "f.run_id", "flow": "r.flow"})
    out = []
    for r in con.execute(f"SELECT f.run_id, f.key, f.data, r.flow FROM facts f JOIN runs r ON r.run_id=f.run_id "
                         f"WHERE f.kind=? AND {where} ORDER BY f.run_id, f.seq", [kind] + args):
        d = json.loads(r[2] or "{}")
        d.update(run_id=r[0], key=r[1], flow=r[3])
        out.append(d)
    return out


def coverage(con: sqlite3.Connection, q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:
    binds = _facts(con, "binding", q)
    matrix: dict[tuple[str, str], dict[str, Any]] = {}
    for b in binds:
        key = (b.get("op"), b.get("repo") or "?")
        m = matrix.setdefault(key, {"op": key[0], "repo": key[1], "deterministic": 0, "search": 0, "model": 0,
                                    "none": 0, "tasks": set(), "commits": set(), "anchors": set()})
        m[b.get("binding_kind") or "none"] += 1
        (m["tasks"] if b.get("source") == "task" else m["commits"]).add(b.get("ref"))
        m["anchors"].update(b.get("anchors") or [])
    mat = []
    for m in matrix.values():
        best = next((k for k in ("deterministic", "search", "model") if m[k]), "none")
        mat.append({**{k: v for k, v in m.items() if k not in ("tasks", "commits", "anchors")}, "best": best,
                    "tasks": len(m["tasks"]), "commits": len(m["commits"]), "anchors": sorted(m["anchors"])[:12]})
    mat.sort(key=lambda m: (m["repo"], m["op"]))
    reps = _facts(con, "replay", q)
    # latest record per commit (runs sorted by id; later evidence folders win)
    latest: dict[str, dict[str, Any]] = {}
    for r in reps:
        k = r.get("commit") or r.get("key")
        latest[k] = {**latest.get(k, {}), **{kk: vv for kk, vv in r.items() if vv not in (None, [], "")}}
    replays = sorted(latest.values(), key=lambda r: (r.get("verdict") or "", r.get("sha") or ""))
    # unlock: missing ops / bindings ranked by the distinct commits they block
    blocked_by: dict[tuple[str, str], set[str]] = defaultdict(set)
    for r in latest.values():
        if r.get("verdict") in ("encodable", "encodable (hand label)", "behaviour-preserving"):
            continue
        for op in r.get("missing_ops") or []:
            blocked_by[("missing op", op)].add(r.get("sha") or r.get("key"))
        for b in r.get("missing_bindings") or []:
            blocked_by[("missing binding", b)].add(r.get("sha") or r.get("key"))
        if r.get("multi_site"):
            blocked_by[("multi-site binding", "multi-site template")].add(r.get("sha") or r.get("key"))
    failed_specs = Counter()
    for t in _facts(con, "task", q):
        if (t.get("rungs") or {}).get("reference") == "none":
            for op in t.get("ops") or []:
                failed_specs[op] += 1
    unlock = [{"kind": k, "item": i, "commits": len(v), "examples": sorted(v)[:8],
               "failed_specs_with_op": failed_specs.get(i, 0) if k == "missing op" else None}
              for (k, i), v in blocked_by.items()]
    unlock.sort(key=lambda u: (-u["commits"], u["kind"], u["item"]))
    # grid cells filled by accepted units
    acc = _accepted_units(con)
    accepted = {u for s in acc.values() for u in s}
    grid: dict[str, dict[str, Any]] = {}
    for r in con.execute("SELECT unit_id, run_id, grid_cell, label, parent_id FROM units WHERE grid_cell IS NOT NULL"):
        g = grid.setdefault(r[2], {"cell": r[2], "units": 0, "accepted": 0, "tasks": []})
        if r[4] is None:
            g["units"] += 1
        if r[0] in accepted:
            g["accepted"] += 1
            g["tasks"].append(r[3])
    tasks = _facts(con, "task", q)
    return {"matrix": mat, "replays": replays, "unlock": unlock[:60], "grid": sorted(grid.values(),
                                                                                     key=lambda g: g["cell"]),
            "tasks": tasks}


ROUTES = {"meta": meta, "runs": runs, "trace": trace, "cell": cell, "artifact": artifact, "calls": calls,
          "call": call, "templates": templates, "breaks": breaks, "break_units": break_units, "coverage": coverage}
