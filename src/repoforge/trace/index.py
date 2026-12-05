"""The sqlite index over the trace JSONL files. Derived data: :func:`rebuild` recreates it from the JSONL alone,
in a fixed order (runs sorted by id, events in file order), so two rebuilds of the same files are identical."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from repoforge.trace.store import read_events, run_dirs, trace_root

SCHEMA = """
CREATE TABLE runs (run_id TEXT PRIMARY KEY, flow TEXT, prompt_doc TEXT, branch TEXT, commit_sha TEXT, worktree TEXT,
  started TEXT, ended TEXT, models TEXT, settings TEXT, source TEXT, completeness REAL, status TEXT, label TEXT,
  notes TEXT, missing TEXT, redactions INTEGER, extra TEXT);
CREATE TABLE units (unit_id TEXT PRIMARY KEY, run_id TEXT, kind TEXT, label TEXT, grid_cell TEXT, parent_id TEXT,
  data TEXT, seq INTEGER);
CREATE TABLE steps (step_id TEXT PRIMARY KEY, run_id TEXT, unit_id TEXT, step TEXT, substep TEXT, rung TEXT,
  status TEXT, reason_code TEXT, reason_text TEXT, metrics TEXT, round INTEGER, t_start TEXT, duration_ms INTEGER,
  seq INTEGER);
CREATE TABLE step_artifacts (step_id TEXT, role TEXT, pos INTEGER, sha256 TEXT, kind TEXT, name TEXT);
CREATE TABLE artifacts (sha256 TEXT PRIMARY KEY, kind TEXT, original_path TEXT, size INTEGER, truncated INTEGER,
  binary INTEGER);
CREATE TABLE model_calls (call_id TEXT PRIMARY KEY, run_id TEXT, unit_id TEXT, step TEXT, substep TEXT, role TEXT,
  model TEXT, params TEXT, system_sha TEXT, prompt_sha TEXT, response_sha TEXT, tokens_in INTEGER,
  tokens_out INTEGER, hit_output_cap INTEGER, duration_ms INTEGER, parse_ok INTEGER, validator TEXT,
  accepted INTEGER, reason_code TEXT, reason_text TEXT, round INTEGER, prompt_template_sha TEXT, record_path TEXT,
  status TEXT, t_start TEXT, seq INTEGER);
CREATE TABLE facts (fact_id TEXT PRIMARY KEY, run_id TEXT, kind TEXT, key TEXT, data TEXT, seq INTEGER);
CREATE INDEX steps_run ON steps(run_id, unit_id);
CREATE INDEX steps_step ON steps(step, status, reason_code);
CREATE INDEX calls_run ON model_calls(run_id, step);
CREATE INDEX calls_tpl ON model_calls(prompt_template_sha);
CREATE INDEX units_run ON units(run_id);
CREATE INDEX facts_kind ON facts(kind, key);
CREATE INDEX sa_step ON step_artifacts(step_id);
"""

RUN_COLS = ["flow", "prompt_doc", "branch", "commit", "worktree", "started", "ended", "models", "settings", "source",
            "completeness", "status", "label", "notes", "missing", "redactions"]


def default_path(root: Path | str | None = None) -> Path:
    return trace_root(root) / "index.sqlite"


def _j(v: Any) -> str | None:
    return None if v is None else json.dumps(v, sort_keys=True, ensure_ascii=False, default=str)


def _b(v: Any) -> int | None:
    return None if v is None else int(bool(v))


def _ref_sha(r: Any) -> str | None:
    return r.get("sha256") if isinstance(r, dict) else r


def _apply(con: sqlite3.Connection, ev: dict[str, Any], seq: int, runs: dict[str, dict[str, Any]]) -> None:
    t = ev.get("type")
    rid = ev.get("run_id")
    if t == "run":
        cur = runs.setdefault(rid, {})
        cur.update({k: v for k, v in ev.items() if k not in ("type", "run_id")})
    elif t == "unit":
        con.execute("INSERT OR REPLACE INTO units VALUES (?,?,?,?,?,?,?,?)",
                    (ev["unit_id"], rid, ev.get("kind"), ev.get("label"), ev.get("grid_cell"), ev.get("parent_id"),
                     _j(ev.get("data") or {}), seq))
    elif t == "step":
        sid = ev["step_id"]
        con.execute("INSERT OR REPLACE INTO steps VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (sid, rid, ev.get("unit_id"), ev.get("step"), ev.get("substep"), ev.get("rung"), ev.get("status"),
                     ev.get("reason_code"), ev.get("reason_text"), _j(ev.get("metrics") or {}), ev.get("round"),
                     ev.get("t_start"), ev.get("duration_ms"), seq))
        for role in ("inputs", "outputs"):
            for i, ref in enumerate(ev.get(role) or []):
                con.execute("INSERT INTO step_artifacts VALUES (?,?,?,?,?,?)",
                            (sid, role[:-1], i, ref.get("sha256"), ref.get("kind"), ref.get("name")))
    elif t == "artifact":
        con.execute("INSERT OR IGNORE INTO artifacts VALUES (?,?,?,?,?,?)",
                    (ev["sha256"], ev.get("kind"), ev.get("original_path"), ev.get("size"), _b(ev.get("truncated")),
                     _b(ev.get("binary"))))
    elif t == "model_call":
        con.execute("INSERT OR REPLACE INTO model_calls VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (ev["call_id"], rid, ev.get("unit_id"), ev.get("step"), ev.get("substep"), ev.get("role"),
                     ev.get("model"), _j(ev.get("params") or {}), _ref_sha(ev.get("system")),
                     _ref_sha(ev.get("prompt")), _ref_sha(ev.get("response")), ev.get("tokens_in"),
                     ev.get("tokens_out"), _b(ev.get("hit_output_cap")), ev.get("duration_ms"), _b(ev.get("parse_ok")),
                     ev.get("validator"), _b(ev.get("accepted")), ev.get("reason_code"), ev.get("reason_text"),
                     ev.get("round"), ev.get("prompt_template_sha"), ev.get("record_path"), ev.get("status"),
                     ev.get("t_start"), seq))
    elif t == "model_call_update":
        cols = ["unit_id", "step", "substep", "accepted", "reason_code", "reason_text", "round", "validator"]
        sets = [(c, _b(ev[c]) if c == "accepted" else ev[c]) for c in cols if c in ev]
        if sets:
            con.execute(f"UPDATE model_calls SET {', '.join(c + '=?' for c, _ in sets)} WHERE call_id=?",
                        [v for _, v in sets] + [ev["call_id"]])
    elif t == "fact":
        con.execute("INSERT OR REPLACE INTO facts VALUES (?,?,?,?,?,?)",
                    (f"{rid}:f{seq:07d}", rid, ev.get("kind"), ev.get("key"), _j(ev.get("data") or {}), seq))


def rebuild(root: Path | str | None = None, db: Path | str | None = None) -> Path:
    """Recreate the index from every ``<root>/<run>/events.jsonl``. Returns the index path."""
    db = Path(db) if db else default_path(root)
    tmp = db.with_suffix(".sqlite.tmp")
    if tmp.exists():
        tmp.unlink()
    con = sqlite3.connect(tmp)
    con.executescript(SCHEMA)
    runs: dict[str, dict[str, Any]] = {}
    for d in run_dirs(root):
        for seq, ev in enumerate(read_events(d / "events.jsonl")):
            _apply(con, ev, seq, runs)
    for rid in sorted(runs):
        r = runs[rid]
        extra = {k: v for k, v in r.items() if k not in RUN_COLS}
        con.execute("INSERT INTO runs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (rid, r.get("flow"), r.get("prompt_doc"), r.get("branch"), r.get("commit"), r.get("worktree"),
                     r.get("started"), r.get("ended"), _j(r.get("models") or []), _j(r.get("settings") or {}),
                     r.get("source"), r.get("completeness"), r.get("status"), r.get("label"), r.get("notes"),
                     _j(r.get("missing") or []), r.get("redactions"), _j(extra)))
    con.commit()
    con.close()
    if db.exists():
        db.unlink()
    tmp.replace(db)
    return db


def dump(db: Path | str) -> str:
    """A canonical text dump of the index (for comparing two rebuilds)."""
    con = sqlite3.connect(db)
    try:
        return "\n".join(con.iterdump())
    finally:
        con.close()


def connect(db: Path | str) -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{Path(db).as_posix()}?mode=ro", uri=True, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con
