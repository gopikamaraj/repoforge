"""Where a debug session starts, and how each flow's runtime is built for a session.

Three kinds of start:

1. ``spec``: a spec in the repository (the 11 task specs, dev specs, replay commits' specs: ``specs/**.ir.yaml``
   and ``contracts/research-ir/*/spec.ir.yaml``) -> the spec-compiled flow. The spec is copied into the session
   (``inputs/``), so editing it never touches the repository; evidence and the contract go into the session too.
2. ``cell``: a local-flow grid cell, picked from the planner's grid, or ``planner``: the planner's next choice ->
   the local flow, one attempt.
3. ``trace``: a past trace run's unit -> the same flow with the same initial inputs (a local-flow attempt's
   brief.json, or a spec unit's spec), plus the recorded outputs per canonical step for comparison, and the
   recorded model responses (the gate offers them by prompt hash; test mode answers from them in order).

Every local-flow session refuses any backend but Ollama (``require_local``); live calls go to the Ollama the
drafting settings name. The settings loader reads the env file itself; nothing here opens it.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
from pathlib import Path
from typing import Any

from repoforge.stepper.flows import localflow as lf_mod
from repoforge.stepper.flows import spec_compiled as sc_mod

REPO_ROOT = sc_mod.REPO_ROOT
from repoforge.stepper.entry import ENTRY_FLOW  # noqa: E402

FLOWS = {"spec_compiled": sc_mod.FLOW, "localflow": lf_mod.FLOW, "entry": ENTRY_FLOW}


def default_adapter(root: Path = REPO_ROOT) -> str:
    """The repository adapter sessions use: ``REPOFORGE_DEBUG_ADAPTER``, else the first registered adapter that has a
    ``contracts/<name>/`` folder (repository names live in adapters/ and in data, never in this module)."""
    import os

    from repoforge.adapters import ADAPTERS

    env = os.environ.get("REPOFORGE_DEBUG_ADAPTER")
    if env:
        return env
    names = [n for n in ADAPTERS if (root / "contracts" / n).is_dir()]  # registration order: primary first
    if not names:
        raise ValueError("set REPOFORGE_DEBUG_ADAPTER (no registered adapter has contracts here)")
    return names[0]


def full_clone(root: Path = REPO_ROOT) -> Path:
    """The full clone (pin + upstream history) the research scripts keep in workspace/<adapter>-full."""
    return root / "workspace" / f"{default_adapter(root)}-full"


# -- listing what a session can start from ----------------------------------------------------------

def list_specs(root: Path = REPO_ROOT) -> list[dict[str, Any]]:
    out = []
    excluded = set()
    ex = root / "docs" / "research" / "phase2" / "excluded-tasks.json"
    if ex.is_file():
        prefix = default_adapter(root) + "-"
        excluded = {k.removeprefix(prefix) for k in json.loads(ex.read_text(encoding="utf-8")) if k != "note"}
    for p in sorted((root / "contracts" / "research-ir").glob("*/spec.ir.yaml")):
        tid = p.parent.name
        out.append({"path": p.relative_to(root).as_posix(), "group": "task (accepted)" if tid not in excluded
                    else "task (excluded)", "id": tid})
    for p in sorted((root / "specs").glob("**/*.ir.yaml")):
        group = p.parent.relative_to(root / "specs").as_posix()
        out.append({"path": p.relative_to(root).as_posix(), "group": group, "id": p.name.removesuffix(".ir.yaml")})
    return out


def list_cells(root: Path = REPO_ROOT) -> dict[str, Any]:
    from repoforge.adapters import get_adapter
    from repoforge.generation import planner
    from repoforge.generation.generate import existing_contracts

    ad = get_adapter(default_adapter(root))
    croot = root / "contracts" / ad.name
    covered, listing, _ids = existing_contracts([croot])
    cells = planner.grid(list(ad.areas), ("feature", "change"))
    nxt = planner.plan(1, seed=0, areas={a: list(f) for a, f in ad.areas.items()}, covered=covered, existing=listing)
    return {"cells": [c.__dict__ if hasattr(c, "__dict__") else dict(c) for c in cells][:2000],
            "areas": sorted(ad.areas), "next": nxt[0]}


# -- building a session's initial state ---------------------------------------------------------------

def spec_start(sdir: Path, spec: str, *, model: bool = False, args: list[str] | None = None) -> dict[str, Any]:
    src = (REPO_ROOT / spec).resolve()
    if REPO_ROOT.resolve() not in src.parents or not src.is_file() or not src.name.endswith(".ir.yaml"):
        raise ValueError("spec must be an .ir.yaml file inside the repository")
    inputs = sdir / "inputs"
    inputs.mkdir(parents=True, exist_ok=True)
    copy = inputs / src.name
    shutil.copyfile(src, copy)
    # specgen (SG-D9): extra pipeline arguments such as --advisor <ranker>; none for every earlier start
    argv = [copy.as_posix()] + (["--model"] if model else []) + [str(x) for x in (args or [])]
    return {"argv": argv, "evidence_root": (sdir / "evidence").as_posix(), "contracts_root": (sdir / "contracts").as_posix()}


def cell_brief(cell: dict[str, Any] | None, *, seed: int = 0, root: Path = REPO_ROOT) -> dict[str, Any]:
    """A brief for ``cell`` (or the planner's next choice when None), as the planner writes it."""
    from repoforge.adapters import get_adapter
    from repoforge.generation import planner
    from repoforge.generation.generate import existing_contracts

    ad = get_adapter(default_adapter(root))
    covered, listing, _ids = existing_contracts([root / "contracts" / ad.name])
    areas = {a: list(f) for a, f in ad.areas.items()}
    if cell is None:
        return planner.plan(1, seed=seed, areas=areas, covered=covered, existing=listing)[0]
    c = planner.Cell(**{k: cell[k] for k in ("task_type", "area", "rule_kind", "api_surface", "rule_count")})
    if not planner.valid_cell(c) or c.area not in areas:
        raise ValueError("not a valid grid cell")
    return planner.brief_for(c, index=0, seed=seed, best=planner.score(c, covered), ties=1,
                             area_files=areas[c.area], existing=listing)


# -- trace units ------------------------------------------------------------------------------------

def trace_db(trace_dir: Path | None) -> Path | None:
    from repoforge.trace import index as tindex
    from repoforge.trace.store import trace_root

    p = tindex.default_path(trace_root(trace_dir).resolve())
    return p if p.is_file() else None


def trace_unit(unit_id: str, trace_dir: Path | None) -> dict[str, Any]:
    """The unit, its run, and its recorded outputs per canonical step (artefact references)."""
    db = trace_db(trace_dir)
    if db is None:
        raise ValueError("no trace index; run `repoforge trace import --all` first")
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    u = con.execute("SELECT * FROM units WHERE unit_id = ?", (unit_id,)).fetchone()
    if u is None:
        raise ValueError("no such unit")
    run = con.execute("SELECT * FROM runs WHERE run_id = ?", (u["run_id"],)).fetchone()
    steps: dict[str, list[dict[str, Any]]] = {}
    # the unit's own steps and its child units' (a local-flow attempt keeps C1..G on one child unit per idea)
    ids = [unit_id] + [r[0] for r in con.execute("SELECT unit_id FROM units WHERE parent_id = ? ORDER BY seq", (unit_id,))]
    marks = ",".join("?" * len(ids))
    for s in con.execute(f"SELECT * FROM steps WHERE unit_id IN ({marks}) ORDER BY seq", ids):  # noqa: S608
        arts = [dict(a) for a in con.execute(
            "SELECT sa.sha256, sa.kind, sa.name, a.original_path, a.size, sa.role FROM step_artifacts sa "
            "LEFT JOIN artifacts a ON a.sha256 = sa.sha256 WHERE sa.step_id = ? ORDER BY sa.pos", (s["step_id"],))]
        steps.setdefault(s["step"], []).append({"substep": s["substep"], "status": s["status"], "rung": s["rung"],
                                                "reason_code": s["reason_code"], "reason_text": s["reason_text"],
                                                "artifacts": arts})
    out = {"unit": dict(u), "run": dict(run) if run else None, "steps": steps}
    con.close()
    return out


def recorded_calls_for_attempt(run_dir: Path, attempt: str) -> dict[str, list[dict[str, Any]]]:
    """A recorded local-flow attempt's model calls, per role in call order (``<role>-<n>.json``), for test mode."""
    d = run_dir / attempt
    by: dict[str, list[tuple[int, dict[str, Any]]]] = {}
    for p in d.glob("*.json"):
        stem = p.stem
        role, _, n = stem.rpartition("-")
        if not n.isdigit() or not role:
            continue
        try:
            rec = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if rec.get("schema") != "repoforge-draft-call/1":
            continue
        by.setdefault(role, []).append((int(n), rec))
    return {r: [rec for _n, rec in sorted(xs, key=lambda x: x[0])] for r, xs in by.items()}


class Recorded:
    """Recorded model responses a session may use.

    * by prompt hash (any run in the trace index): what the gate offers as "use recorded";
    * per call (attempt, role, n) for test mode, including the recorded failures (infrastructure error, context
      overflow), so the flow takes the same path. Sources: a recorded local-flow attempt's call records, or a
      captured session's model calls (``from_session``: re-running any of its steps answers from its own calls).
    """

    def __init__(self, by_role: dict[str, list[dict[str, Any]]] | None = None, trace_dir: Path | None = None,
                 by_key: dict[tuple[str | None, str, int], dict[str, Any]] | None = None) -> None:
        self.by_role = by_role or {}
        self.by_key: dict[tuple[str | None, str, int], dict[str, Any]] = dict(by_key or {})
        for role, recs in self.by_role.items():
            for r in recs:
                if r.get("n") is not None:
                    self.by_key.setdefault((None, role, int(r["n"])), r)
        self.pos: dict[str, int] = {}
        self.trace_dir = trace_dir
        self._sha: dict[str, dict[str, Any]] = {}
        for r in list(self.by_key.values()):
            if r.get("status") == "ok" and r.get("raw_response") is not None:
                self._sha.setdefault(r["prompt_sha256"], {"source": "this run's recorded call",
                                                          "response": r["raw_response"],
                                                          "record": f"{r.get('attempt_id')}/{r.get('role')}-{r.get('n')}"})

    def available(self) -> bool:
        return bool(self.by_key)

    @classmethod
    def from_drafts(cls, run_dir: Path, trace_dir: Path | None = None) -> "Recorded":
        """Every call record of a drafts run (``<run>/<attempt>/<role>-<n>.json``), all attempts."""
        by_key: dict[tuple[str | None, str, int], dict[str, Any]] = {}
        for a in sorted(p for p in Path(run_dir).iterdir() if p.is_dir()):
            for role, recs in recorded_calls_for_attempt(Path(run_dir), a.name).items():
                for r in recs:
                    by_key[(a.name, role, int(r["n"]))] = r
        return cls(None, trace_dir, by_key)

    @classmethod
    def from_session(cls, store: Any, trace_dir: Path | None = None) -> "Recorded":
        """Every model call a captured session recorded (prompt hash, status, response from the blob store)."""
        from repoforge.stepper.capture import Blobs

        blobs = Blobs(store.root)
        by_key: dict[tuple[str | None, str, int], dict[str, Any]] = {}

        def walk(node: dict[str, Any]) -> None:
            for e in node.get("events") or []:
                if e.get("type") == "model_call" and e.get("role") and e.get("n") is not None:
                    resp = None
                    if e.get("response") and e["response"].get("sha"):
                        data = blobs.get(e["response"]["sha"])
                        resp = data.decode("utf-8") if data is not None else None
                    rec = {"attempt_id": e.get("attempt"), "role": e["role"], "n": int(e["n"]),
                           "status": e.get("status"), "prompt_sha256": e.get("prompt_sha256"),
                           "raw_response": resp, "error": e.get("error"), "tokens_in": e.get("tokens_in"),
                           "tokens_out": e.get("tokens_out"), "model_requested": e.get("model"),
                           "model_digest": e.get("model_digest"), "context": e.get("context") or {}}
                    by_key.setdefault((e.get("attempt"), e["role"], int(e["n"])), rec)
                elif "events" in e:
                    walk(e)

        d = store.dir / "capture"
        for p in sorted(d.glob("*.json")) if d.is_dir() else []:
            try:
                walk(json.loads(p.read_text(encoding="utf-8")))
            except (OSError, json.JSONDecodeError):
                continue
        return cls(None, trace_dir, by_key)

    def by_hash(self, sha: str, system: str = "", prompt: str = "") -> dict[str, Any] | None:
        """``sha`` is the drafter's prompt hash. The trace index stores the system and user prompts as artefacts
        hashed after redaction, so a past call with the same prompt is found by those two hashes."""
        if sha in self._sha:
            return self._sha[sha]
        db = trace_db(self.trace_dir)
        if db is None or not prompt:
            return None
        from repoforge.core.hashing import sha256_bytes
        from repoforge.trace.redact import redact_text

        sys_sha = sha256_bytes(redact_text(system)[0].encode("utf-8"))
        usr_sha = sha256_bytes(redact_text(prompt)[0].encode("utf-8"))
        con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
        try:
            row = con.execute("SELECT call_id, run_id, response_sha FROM model_calls WHERE prompt_sha = ? AND "
                              "(system_sha = ? OR system_sha IS NULL) AND response_sha IS NOT NULL "
                              "ORDER BY accepted DESC LIMIT 1", (usr_sha, sys_sha)).fetchone()
        except sqlite3.Error:
            row = None
        finally:
            con.close()
        if not row:
            return None
        from repoforge.trace.store import artifact_bytes, trace_root

        data = artifact_bytes(row[2], trace_root(self.trace_dir))
        if data is None:
            return None
        return {"source": f"trace {row[1]} ({row[0]})", "response": data.decode("utf-8", "replace"), "record": row[0]}

    def next_for(self, attempt: str, role: str, n: int, sha: str) -> dict[str, Any] | None:
        """Test mode: the recorded record of this call (attempt, role, n); its prompt must match (checked by the
        gate). Falls back to the next unused record of the role when the call numbering is not known."""
        rec = self.by_key.get((attempt, role, int(n))) or self.by_key.get((None, role, int(n)))
        if rec is not None and (rec.get("prompt_sha256") == sha or not sha):
            return rec
        # the same prompt recorded under another attempt id or number (a script that names its attempts per run)
        same = [r for r in self.by_key.values() if r.get("role") == role and r.get("prompt_sha256") == sha]
        if same:
            return same[0]
        if rec is not None:
            return rec  # the gate reports where the prompt diverged
        recs = self.by_role.get(role) or []
        i = self.pos.get(role, 0)
        if i >= len(recs):
            return None
        self.pos[role] = i + 1
        return recs[i]
