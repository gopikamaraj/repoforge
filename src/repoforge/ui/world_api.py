"""v2.0 Stage 4: the "World engine" section's API.

Reads (GET, open): the overview (every count from the active world's files, each with its source), browse, versions
and the audit log, runs, a run's review queue, compare, gaps per repo, the catalogue, and the job/quota state.

Actions (POST, open to every visitor, each audited with the anonymous session id and limited in rate):
* jobs, one world job at a time on the whole server (a lock file): ``world/update/start``,
  ``world/experiment/start``, ``world/review`` (a review run), ``ops/draft/start``, and ``world/job/cancel`` (with
  the key its start returned). A job is a child ``repoforge`` process; its steps stream as server-sent events.
* global actions, refused while a world job runs: ``world/revert`` (also "move forward"), ``world/adopt``,
  ``world/reset``.

Inputs are validated here (fixed lists, ids, bounded free text); free text is data, never executed; URLs must be
https. A frontier run on house credentials takes one of the 2 free runs of the day (global); a visitor's key goes to
the child process in its environment only (see ``world.cli._visitor``) and is never written.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
from collections import defaultdict, deque
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from repoforge.adapters.world_targets import DEFAULT_TARGETS
from repoforge.ui import keystore, runner, sources

REPO = sources.REPO
WORLD = REPO / "world"
WRUNS = REPO / "runs" / "world"
ORUNS = REPO / "runs" / "ops"
JOBS = REPO / "runs" / "ui-world"
LOCK = JOBS / ".lock"
QUOTA = JOBS / "frontier-quota.json"
FREE_PER_DAY = 2
RATE_PER_MIN = 6
MAX_JOB_SECONDS = 60 * 60
COMMAND_PREFIX: list[str] | None = None  # tests only: run this instead of the repoforge command
TODAY = date.today  # tests replace it
EXIT_ENDPOINT = 6
TARGETS = DEFAULT_TARGETS  # the re-fitted repositories (adapters/world_targets.py)

_RE_RUN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,60}")
_RE_REPO = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9._-]{1,100}")
_RE_NEWDOM = re.compile(r"new:[A-Za-z0-9][A-Za-z0-9 ,&()/+'-]{2,59}")
_RE_Q = re.compile(r"q:[0-9a-f]{6,20}")


# ------------------------------------------------------------------------------------------------ helpers

def _store() -> Any:
    from repoforge.world.versions import Store

    return Store(WORLD)


def _graph(root: Path | None = None) -> Any:
    from repoforge.world.schema import WorldGraph

    return WorldGraph.load((root or WORLD) / "graph")


def _json(p: Path) -> Any:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _session(body: dict[str, Any]) -> str:
    sid = str(body.pop("_session", "") or "")
    if not re.fullmatch(r"s-[A-Za-z0-9_-]{8,40}", sid):
        raise ValueError("no session: reload the page")
    return sid


def anon(sid: str) -> str:
    """The audit log's session id: a short, stable, non-reversible label (the cookie value never leaves memory)."""
    import hashlib

    return "s-" + hashlib.sha256(("rf-audit:" + sid).encode()).hexdigest()[:10]


_RATE: dict[tuple[str, str], deque[float]] = defaultdict(deque)
_RATE_LOCK = threading.Lock()


def rate_check(sid: str, route: str, now: float | None = None) -> None:
    now = time.monotonic() if now is None else now
    with _RATE_LOCK:
        q = _RATE[(sid, route)]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= RATE_PER_MIN:
            raise ValueError(f"too many requests: at most {RATE_PER_MIN} a minute; wait a moment")
        q.append(now)


# ------------------------------------------------------------------------------------------------ quota

def quota() -> dict[str, Any]:
    d = _json(QUOTA) or {}
    used = int(d.get("used", 0)) if d.get("date") == TODAY().isoformat() else 0
    return {"date": TODAY().isoformat(), "used": used, "free_per_day": FREE_PER_DAY,
            "left": max(0, FREE_PER_DAY - used), "house_frontier": house_frontier()}


def _take_quota() -> None:
    q = quota()
    if q["left"] <= 0:
        raise ValueError("today's free frontier runs are used up: run without the frontier model, come back "
                         "tomorrow, or add your own Anthropic or Gemini key on the Settings page")
    JOBS.mkdir(parents=True, exist_ok=True)
    QUOTA.write_text(json.dumps({"date": q["date"], "used": q["used"] + 1}), encoding="utf-8")


def house_frontier() -> str | None:
    """The house frontier provider, only when the owner turned paid calls on (``REPOFORGE_ALLOW_PAID=1``) AND named
    the provider (``REPOFORGE_HOUSE_PROVIDER``); else None, and the pages do not show it at all (post-submission
    Step 0.5: a house source that was never proven live is hidden, not offered)."""
    if os.environ.get("REPOFORGE_ALLOW_PAID") != "1":
        return None
    return os.environ.get("REPOFORGE_HOUSE_PROVIDER") or None


# ------------------------------------------------------------------------------------------------ reads

def overview(q: dict[str, str]) -> dict[str, Any]:  # noqa: ARG001
    g = _graph()
    peers: dict[str, set[str]] = defaultdict(set)
    for e in g.edges:
        peers[e.capability].add(e.application)
    fits = sorted(p.stem for p in (WORLD / "fits").glob("*.json") if not p.stem.startswith("blind-"))
    src = "world/graph/"
    counts = [
        {"key": "domains", "label": "Domains", "value": len(g.domains), "source": src + "domains.json"},
        {"key": "libraries", "label": "Libraries", "value": len(g.applications), "source": src + "applications.json"},
        {"key": "languages", "label": "Languages", "value": len({a.language for a in g.applications}),
         "source": src + "applications.json (distinct language)"},
        {"key": "capabilities", "label": "Capabilities", "value": len(g.capabilities),
         "source": src + "capabilities.json"},
        {"key": "quotes", "label": "Verified quotes", "value": len(g.evidence),
         "source": src + "evidence.json (each quote found verbatim in a cached document by code)"},
        {"key": "peers2", "label": "Capabilities with 2+ peers",
         "value": sum(1 for v in peers.values() if len(v) >= 2), "source": src + "edges.json (distinct libraries)"},
        {"key": "fitted", "label": "Fitted repos", "value": len(fits), "source": "world/fits/*.json: " + ", ".join(fits)},
    ]
    return {"active": _store().active(), "counts": counts, "timeline": timeline()}


def timeline() -> list[dict[str, Any]]:
    st = _store()
    out = []
    for n in st.numbers():
        m = st.manifest(n)
        diff = _json(st.root / "versions" / str(n) / "diff.json") or {}
        added = {k: len(v) for k, v in diff.items() if isinstance(v, list) and k.endswith("added")}
        out.append({"version": n, "parent": m.get("parent"), "by": m.get("by"), "reason": m.get("reason"),
                    "created": m.get("created"), "source": m.get("source"), "added": added,
                    "files": len(m.get("files", {}))})
    return out


def _provenance() -> dict[str, Any]:
    return _json(WORLD / "graph" / "provenance.json") or {}


def browse(q: dict[str, str]) -> dict[str, Any]:
    g = _graph()
    prov = _provenance()
    dom = q.get("domain", "")
    text = q.get("q", "").strip().lower()[:100]
    lang = q.get("language", "")
    apps_of: dict[str, list[Any]] = defaultdict(list)
    for a in g.applications:
        for d in a.domain_ids:
            apps_of[d].append(a)
    if not dom:
        return {"domains": [{"id": d.id, "name": d.name, "description": d.description,
                             "libraries": len(apps_of[d.id]),
                             "capabilities": sum(1 for c in g.capabilities if c.domain_id == d.id)} for d in g.domains],
                "languages": sorted({a.language for a in g.applications})}
    if dom not in {d.id for d in g.domains}:
        raise ValueError("no such domain")
    ev = {e.id: e for e in g.evidence}
    has: dict[str, list[Any]] = defaultdict(list)
    for e in g.edges:
        has[e.capability].append(e)
    pa = prov.get("applications", {})
    libs = [{"id": a.id, "name": a.name, "language": a.language, "repo_url": a.repo_url, "licence": a.licence,
             "stars": (pa.get(a.id) or {}).get("stars"),
             "provenance": (pa.get(a.id) or {}).get("proposed_by", "v1 build")}
            for a in apps_of[dom] if not lang or a.language == lang]
    lib_ids = {x["id"] for x in libs}
    pc = prov.get("capabilities", {})
    caps = []
    for c in g.capabilities:
        if c.domain_id != dom:
            continue
        edges = [e for e in has[c.id] if e.application in lib_ids]
        if lang and not edges:
            continue
        if text and text not in (c.name + " " + c.description).lower():
            continue
        quotes = []
        for e in edges[:3]:
            for i in e.evidence_ids[:1]:
                if i in ev:
                    quotes.append({"library": e.application, "excerpt": ev[i].excerpt[:400],
                                   "source": ev[i].cache_entry})
        caps.append({"id": c.id, "name": c.name, "description": c.description, "peers": sorted({e.application for e in
                                                                                             has[c.id]}),
                     "quotes": quotes, "provenance": (pc.get(c.id) or {}).get("proposed_by", "v1 build"),
                     "decided_by": (pc.get(c.id) or {}).get("decided_by")})
    return {"domain": dom, "libraries": libs, "capabilities": caps[:300], "total": len(caps)}


def versions(q: dict[str, str]) -> dict[str, Any]:  # noqa: ARG001
    st = _store()
    from repoforge.world import audit_view as AV

    log = AV.render(st.audit_log()[-200:])  # C3: old lines shown through the recorded audit corrections, never edited
    return {"active": st.active(), "timeline": timeline(), "audit": list(reversed(log))}


def _run_summary(d: Path) -> dict[str, Any] | None:
    rj = _json(d / "run.json")
    if rj is None:
        return None
    res = _json(d / "result.json")
    steps = sorted(p.stem for p in (d / "steps").glob("*.json")) if (d / "steps").is_dir() else []
    return {"run": d.name, "domain": rj.get("domain"), "experiment": rj.get("experiment"), "inputs": rj.get("inputs"),
            "sources": rj.get("sources"), "base": rj.get("base"), "review_of": rj.get("review_of", ""),
            "started": rj.get("started"), "finished": res is not None, "version": (res or {}).get("version"),
            "steps": steps, "discarded": (d / "DISCARDED").exists(), "adopted": (res or {}).get("adopted")}


def runs(q: dict[str, str]) -> dict[str, Any]:  # noqa: ARG001
    out = []
    if WRUNS.is_dir():
        for d in sorted(WRUNS.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
            if d.is_dir() and not d.name.startswith("."):
                s = _run_summary(d)
                if s:
                    out.append(s)
    return {"runs": out[:100]}


def _run_id(v: Any) -> str:
    v = str(v or "")
    if not _RE_RUN.fullmatch(v) or not (WRUNS / v).is_dir():
        raise ValueError("no such run")
    return v


def review_queue(q: dict[str, str]) -> dict[str, Any]:
    from repoforge.world.update import stage1b as B

    rid = _run_id(q.get("run"))
    return {"run": rid, "queue": B.queue(rid, runs=WRUNS)}


def compare(q: dict[str, str]) -> dict[str, Any]:
    from repoforge.world.update import stage1b as B

    ids = [_run_id(x) for x in (q.get("runs") or "").split(",") if x][:4]
    if len(ids) < 2:
        raise ValueError("pick 2 to 4 finished runs")
    return B.compare(ids, runs=WRUNS)


def gaps(q: dict[str, str]) -> dict[str, Any]:
    repo = q.get("repo") or TARGETS[0]
    if repo not in TARGETS:
        raise ValueError("repo is one of " + ", ".join(TARGETS))
    from repoforge.world.update import refit as RF

    # computed from the active version's fit and study, exactly as step 8 ranks them (the gaps/ files are v1's and
    # are not rewritten by an update, so reading them would show stale gaps after any re-fit)
    fit = _json(WORLD / "fits" / f"{repo}.json")
    study = _json(WORLD / "studies" / f"{repo}.json")
    maps = _json(WORLD / "mappings" / f"{repo}.json")
    if fit is None or study is None:
        return {"repo": repo, "targets": list(TARGETS), "fitted": False, "gaps": [], "why": "no world fit for this repo yet"}
    gp = RF.gap_rows(_graph(), fit, study, RF.policy(WORLD))
    rows = [{"capability": r["capability"], "name": r["name"], "rank": r.get("rank"), "peers": r.get("peers", []),
             "peer_languages": r.get("peer_languages", []), "covered_by": RF.catalogue_status(maps, r["capability"]),
             "covered": RF.catalogue_status(maps, r["capability"]).startswith("fits")}
            for r in gp]
    return {"repo": repo, "targets": list(TARGETS), "fitted": True, "pin": fit.get("pin"), "gaps": rows,
            "version": _store().active(), "source": f"world/fits/{repo}.json (active version), ranked as in step 8",
            "uncovered": sum(1 for r in rows if not r["covered_by"].startswith("fits"))}


def groups(q: dict[str, str]) -> dict[str, Any]:
    """A finished update's uncovered gap groups (step 9), for "Draft an operation"."""
    rid = _run_id(q.get("run"))
    ops = _json(WRUNS / rid / "steps" / "09-operations.json") or {"groups": []}
    return {"run": rid, "groups": [{"purpose": g["purpose"], "gaps": g.get("gaps"),
                                    "items": g.get("items", [])[:8]} for g in ops["groups"]]}


def catalogue(q: dict[str, str]) -> dict[str, Any]:  # noqa: ARG001
    from repoforge import catalogue as C

    act = C.active()
    ops = []
    for o in C.manifest(act)["ops"]:
        pv = _json(C.CATALOGUE / "versions" / str(act) / "ops" / o["op"] / "PROVENANCE.json") or {}
        ops.append({**o, "provenance": pv.get("by") or pv.get("provenance") or "hand-written",
                    "checks": pv.get("checks"), "gate_a": pv.get("gate_a")})
    drafts = []
    if ORUNS.is_dir():
        for d in sorted(ORUNS.iterdir()):
            pv = _json(d / "PROVENANCE.json")
            if pv:
                drafts.append({"run": d.name, "group": pv.get("group"), "verdict": pv.get("verdict"),
                               "stopped_at": pv.get("stopped_at"), "source": pv.get("source")})
    return {"active": act, "versions": C.versions(), "ops": ops, "drafts": drafts}


# ------------------------------------------------------------------------------------------------ jobs

class Job:
    def __init__(self, jid: str, kind: str, cmd: list[str], run_id: str, run_dir: Path, session: str,
                 env_extra: dict[str, str] | None = None) -> None:
        self.id, self.kind, self.cmd, self.run_id, self.run_dir, self.session = jid, kind, cmd, run_id, run_dir, session
        self._env_extra = env_extra or {}  # a visitor key lives here (memory) until the child starts
        self.key = secrets.token_urlsafe(16)
        self.events: list[dict[str, Any]] = []
        self.cond = threading.Condition()
        self.status = "starting"
        self.proc: subprocess.Popen[bytes] | None = None
        self.exit: int | None = None
        self.t0 = time.monotonic()
        self.cancelled = False
        self.view: dict[str, Any] | None = None

    def __reduce__(self) -> Any:
        raise TypeError("jobs are never serialised")

    def emit(self, typ: str, **kw: Any) -> None:
        with self.cond:
            self.events.append({"n": len(self.events), "type": typ, "t": round(time.monotonic() - self.t0, 1), **kw})
            self.cond.notify_all()

    def info(self) -> dict[str, Any]:
        return {"job": self.id, "kind": self.kind, "run": self.run_id, "status": self.status,
                "command": " ".join(self.cmd), "events": len(self.events)}


class Jobs:
    _jobs: dict[str, Job] = {}
    _lock = threading.Lock()

    @classmethod
    def active(cls) -> Job | None:
        return next((j for j in cls._jobs.values() if j.status in ("starting", "running")), None)


def lock_state() -> dict[str, Any] | None:
    d = _json(LOCK)
    if d is None:
        return None
    if d.get("pid") == os.getpid() and Jobs.active() is not None:
        return d
    if d.get("pid") != os.getpid() and runner.pid_alive(int(d.get("pid") or 0)):
        return d
    LOCK.unlink(missing_ok=True)
    return None


def busy() -> str | None:
    lk = lock_state()
    return f"a world job is running ({lk.get('kind')} {lk.get('run')}, started {lk.get('started')})" if lk else None


def _start(kind: str, cmd: list[str], run_id: str, run_dir: Path, sid: str, *, frontier_house: bool = False,
           env_extra: dict[str, str] | None = None) -> dict[str, Any]:
    JOBS.mkdir(parents=True, exist_ok=True)
    jid = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + secrets.token_hex(2)
    with Jobs._lock:
        why = busy()
        if why:
            a = Jobs.active()
            return {"busy": True, "why": why, "active": a.info() if a else None}
        if run_dir.exists():
            return {"busy": True, "why": "that run id exists; try again"}
        if frontier_house:
            _take_quota()
        try:
            fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            return {"busy": True, "why": "another job holds the lock"}
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"job": jid, "kind": kind, "run": run_id, "pid": os.getpid(), "started": jid[:16]}, f)
        job = Job(jid, kind, cmd, run_id, run_dir, sid, env_extra)
        Jobs._jobs[jid] = job
    _store().audit(f"ui-{kind}", run_id, "started from the page", session=anon(sid), command=" ".join(cmd))
    threading.Thread(target=_drive_safe, args=(job,), daemon=True, name=f"world-{jid}").start()
    return {"job": jid, "run": run_id, "command": " ".join(cmd), "cancel_key": job.key}


def _argv(job: Job) -> list[str]:
    if COMMAND_PREFIX is not None:
        return [*COMMAND_PREFIX, *job.cmd[1:]]
    exe = shutil.which("repoforge") or str(Path(sys.executable).with_name("repoforge" + (".exe" if os.name == "nt"
                                                                                        else "")))
    return [exe, *job.cmd[1:]]


def _drive_safe(job: Job) -> None:
    try:
        _drive(job)
    except Exception as exc:  # noqa: BLE001
        if job.proc is not None and job.proc.poll() is None:
            cancel_job(job, "internal error")
        if job.status in ("starting", "running"):
            _finish(job, "error", f"{type(exc).__name__}")


_REFUSED = re.compile(r"([a-z0-9][a-z0-9.-]*\.[a-z]+) (?:answered (?:403|429)|asked us to stop \(rate limit\))")


def rate_limited(d: Any) -> list[str]:
    """Hosts that refused this step's requests (HTTP 403/429), read from the step's own record (net.Refused
    messages kept in its query and fetch logs). The step's results from those hosts are missing."""
    hosts: set[str] = set()

    def walk(x: Any) -> None:
        if isinstance(x, str):
            hosts.update(_REFUSED.findall(x))
        elif isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    walk(d)
    return sorted(hosts)


def _watch_steps(job: Job) -> None:
    seen: set[str] = set()
    while job.status in ("starting", "running"):
        sd = job.run_dir / "steps"
        if sd.is_dir():
            for f in sorted(sd.glob("*.json")):
                if f.name not in seen:
                    seen.add(f.name)
                    d = _json(f) or {}
                    job.emit("step", step=f.stem, counts=d.get("counts") if isinstance(d, dict) else None,
                             rate_limited=rate_limited(d))
        time.sleep(1.0)


def _drive(job: Job) -> None:
    env = {k: v for k, v in os.environ.items() if k != "REPOFORGE_VISITOR_KEY"}
    env.update({"PYTHONIOENCODING": "utf-8", "NO_COLOR": "1"}, **job._env_extra)  # noqa: SLF001
    job._env_extra = {}  # noqa: SLF001 - the key leaves this object as soon as the child has it
    flags = subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0
    job.emit("start", command=" ".join(job.cmd), kind=job.kind)
    try:
        job.proc = subprocess.Popen(_argv(job), cwd=REPO, env=env, stdout=subprocess.PIPE,  # noqa: S603
                                    stderr=subprocess.STDOUT, creationflags=flags)
    except OSError as exc:
        _finish(job, "error", type(exc).__name__)
        return
    finally:
        env.clear()
    job.status = "running"
    threading.Thread(target=_watch_steps, args=(job,), daemon=True).start()
    watchdog = threading.Timer(MAX_JOB_SECONDS, lambda: job.status == "running" and cancel_job(job, "time limit"))
    watchdog.daemon = True
    watchdog.start()
    assert job.proc.stdout is not None
    for raw in iter(job.proc.stdout.readline, b""):
        line = runner.scrub(raw.decode("utf-8", errors="replace")).rstrip()
        if not line or line.lstrip().startswith(('"', "{", "}", "]")) or "://" in line:
            continue  # JSON result lines are read from files; a line with a URL is never streamed
        job.emit("log", line=line[:300])
    job.exit = job.proc.wait()
    watchdog.cancel()
    time.sleep(1.2)  # let the step watcher see the last step
    if job.cancelled:
        _finish(job, "cancelled", "cancelled")
    elif job.exit == EXIT_ENDPOINT:
        _finish(job, "endpoint-unavailable", "The local model endpoint did not answer. Recorded answers are kept; "
                                             "resume the run later or run without the model.")
    elif job.exit:
        _finish(job, "error", f"the run ended with exit code {job.exit}")
    else:
        _finish(job, "done")


def _finish(job: Job, status: str, message: str | None = None) -> None:
    try:
        if status == "done":
            res = _json(job.run_dir / "result.json") or _json(job.run_dir / "PROVENANCE.json") or {}
            job.view = {"run": job.run_id, "result": res, "summary": _run_summary(job.run_dir)}
            job.emit("result", view=job.view)
        (JOBS / f"{job.id}.json").write_text(json.dumps({
            "job": job.id, "kind": job.kind, "run": job.run_id, "status": status, "exit": job.exit,
            "command": " ".join(job.cmd), "message": message, "session": anon(job.session)}, indent=1),
            encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        message = f"{message or ''} (result view failed: {type(exc).__name__})".strip()
    finally:
        LOCK.unlink(missing_ok=True)
        job.status = status
        job.emit("end", status=status, exit=job.exit, message=message)


def cancel_job(job: Job, why: str) -> dict[str, Any]:
    job.cancelled = True
    proc = job.proc
    if proc is not None and proc.poll() is None:
        if sys.platform == "win32":
            runner._run(["taskkill", "/PID", str(proc.pid), "/T", "/F"])  # noqa: SLF001
        else:
            proc.kill()
    job.emit("log", line=f"cancel: {why}")
    return {"cancelled": True}


def stream(jid: str, start_n: int = 0):  # noqa: ANN201
    job = Jobs._jobs.get(jid)
    if job is None:
        raise FileNotFoundError("no such job")
    n = start_n
    while True:
        with job.cond:
            while n >= len(job.events) and job.status in ("starting", "running"):
                job.cond.wait(timeout=15)
                if n >= len(job.events):
                    yield b": keep-alive\n\n"
            batch = job.events[n:]
        for e in batch:
            n = e["n"] + 1
            yield f"id: {e['n']}\nevent: {e['type']}\ndata: {json.dumps(e, default=str)}\n\n".encode()
            if e["type"] == "end":
                return
        if not batch and job.status not in ("starting", "running"):
            return


def state(q: dict[str, str]) -> dict[str, Any]:  # noqa: ARG001
    a = Jobs.active()
    return {"busy": busy(), "active": a.info() if a else None, "quota": quota(), "house": house_frontier() is not None}


# ------------------------------------------------------------------------------------------------ job starts

def _domain(v: Any) -> str:
    v = str(v or "").strip()
    if _RE_NEWDOM.fullmatch(v):
        return v
    if v in {d.id for d in _graph().domains}:
        return v
    raise ValueError("pick a domain, or name a new one as new:<name> (3-60 letters)")


def _peers(v: Any) -> list[str]:
    items = v if isinstance(v, list) else [x for x in str(v or "").replace("\n", ",").split(",")]
    out = []
    for x in items:
        x = str(x).strip().removeprefix("https://github.com/").strip("/")
        if not x:
            continue
        if not _RE_REPO.fullmatch(x):
            raise ValueError(f"a peer is owner/repo or a GitHub URL: {x[:60]!r}")
        out.append(x)
    if len(out) > 5:
        raise ValueError("at most 5 manual peers")
    return out


def _source(body: dict[str, Any], sid: str) -> tuple[list[str], dict[str, str], bool, str | None]:
    """The model source: (extra CLI args, child env, uses the house quota, provider)."""
    src = str(body.get("model_source", "local"))
    if src in ("code", "local"):
        return [], {}, False, None
    if src == "vertex":
        if house_frontier() is None:
            raise ValueError("Gemini via Vertex (house credits) is not available on this server")
        return ["--provider", house_frontier() or "vertex", "--credential", "house"], {}, True, "vertex"
    if src in ("anthropic-key", "gemini-key"):
        pv = src.removesuffix("-key")
        key = keystore.STORE.use(sid, pv)
        if not key:
            raise ValueError(f"no {pv} key in this session: add it on the Settings page")
        return ["--provider", pv, "--credential", "visitor"], {"REPOFORGE_VISITOR_KEY": key}, False, pv
    raise ValueError("unknown model source")


def _new_run_id(prefix: str) -> str:
    return f"{prefix}-{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}"


def update_start(body: dict[str, Any]) -> dict[str, Any]:
    sid = _session(body)
    rate_check(sid, "world/update/start")
    allowed = {"domain", "peers", "discovery", "model_source", "review"}
    if set(body) - allowed:
        raise ValueError(f"only {sorted(allowed)} are accepted")
    dom, peers = _domain(body.get("domain")), _peers(body.get("peers"))
    review = str(body.get("review", "auto"))
    if review not in ("auto", "queue"):
        raise ValueError("review is auto or queue")
    extra, env, house, pv = _source(body, sid)
    srcs = (["auto"] if body.get("discovery", True) else []) + \
           (["local"] if body.get("model_source", "local") == "local" else []) + (["frontier"] if pv else [])
    if not srcs and not peers:
        raise ValueError("pick at least one input: discovery, a model, or manual peers")
    rid = _new_run_id("ui-u")
    cmd = ["repoforge", "world", "update", "--run-id", rid, "--domain", dom, "--sources", ",".join(srcs) or "none",
           "--review", review, *(["--peers", ",".join(peers)] if peers else []), "--entered-by", "person", *extra]
    if not srcs:
        cmd[cmd.index("--sources") + 1] = ""
    return _start("update", cmd, rid, WRUNS / rid, sid, frontier_house=house, env_extra=env)


def _human_file(body: dict[str, Any], d: Path) -> Path | None:
    caps = body.get("human_capabilities") or []
    hp = _peers(body.get("human_peers"))
    if not caps and not hp:
        return None
    if not isinstance(caps, list) or len(caps) > 5:
        raise ValueError("at most 5 human capabilities")
    out = []
    for c in caps:
        if not isinstance(c, dict):
            raise ValueError("a capability is an object")
        url = str(c.get("source_url", ""))
        if not url.startswith("https://") or len(url) > 300:
            raise ValueError("a capability's source URL must be https (at most 300 characters)")
        lib = str(c.get("library", "")).strip().removeprefix("https://github.com/").strip("/")
        if not _RE_REPO.fullmatch(lib):
            raise ValueError("a capability's library is owner/repo")
        ex = c.get("examples") or []
        out.append({"library": lib, "name": str(c.get("name", ""))[:100], "description": str(c.get("description",
                                                                                                   ""))[:500],
                    "given": str(c.get("given", ""))[:300], "when": str(c.get("when", ""))[:300],
                    "then": str(c.get("then", ""))[:300], "source_url": url, "quote": str(c.get("quote", ""))[:500],
                    "examples": [{"input": str(e.get("input", ""))[:200], "outcome": str(e.get("outcome", ""))[:200]}
                                 for e in ex[:4] if isinstance(e, dict)]})
    d.mkdir(parents=True, exist_ok=True)
    f = d / "human-input.json"
    f.write_text(json.dumps({"peers": hp, "capabilities": out}, indent=1), encoding="utf-8")
    return f


def experiment_start(body: dict[str, Any]) -> dict[str, Any]:
    sid = _session(body)
    rate_check(sid, "world/experiment/start")
    allowed = {"domain", "base", "inputs", "peers", "model_source", "human_peers", "human_capabilities"}
    if set(body) - allowed:
        raise ValueError(f"only {sorted(allowed)} are accepted")
    dom = _domain(body.get("domain"))
    st = _store()
    base = body.get("base")
    if base is not None and int(base) not in st.numbers():
        raise ValueError("no such base version")
    tog = [t for t in (body.get("inputs") or []) if t in ("peers", "discovery", "local", "frontier", "human")]
    if not tog:
        raise ValueError("pick at least one input")
    peers = _peers(body.get("peers")) if "peers" in tog else []
    if "peers" in tog and not peers:
        raise ValueError("the peers input needs at least one owner/repo")
    extra, env, house, pv = ([], {}, False, None)
    if "frontier" in tog:
        extra, env, house, pv = _source(body, sid)
        if pv is None:
            raise ValueError("the frontier input needs Gemini via Vertex or your own key as the model source")
    rid = _new_run_id("ui-x")
    hfile = _human_file(body, JOBS / "inputs" / rid) if "human" in tog else None
    if "human" in tog and hfile is None:
        raise ValueError("the human input needs a peer or a capability")
    cmd = ["repoforge", "world", "experiment", "--run-id", rid, "--domain", dom, "--inputs", ",".join(tog),
           *(["--base", str(int(base))] if base is not None else []), *(["--peers", ",".join(peers)] if peers else []),
           *(["--human", str(hfile)] if hfile else []), "--entered-by", "person", *extra]
    return _start("experiment", cmd, rid, WRUNS / rid, sid, frontier_house=house, env_extra=env)


def review_post(body: dict[str, Any]) -> dict[str, Any]:
    sid = _session(body)
    rate_check(sid, "world/review")
    rid = _run_id(body.get("run"))
    ap = [str(x) for x in body.get("approve") or []]
    rj = [str(x) for x in body.get("reject") or []]
    if not ap and not rj or any(not _RE_Q.fullmatch(x) for x in ap + rj):
        raise ValueError("approve or reject queue ids (q:...)")
    k = 1
    while (WRUNS / f"{rid}-r{k}").exists():
        k += 1
    new = f"{rid}-r{k}"
    cmd = ["repoforge", "world", "review", "--run", rid, *(["--approve", ",".join(ap)] if ap else []),
           *(["--reject", ",".join(rj)] if rj else []), "--by", "person", "--session", anon(sid)]
    return _start("review", cmd, new, WRUNS / new, sid)


def draft_start(body: dict[str, Any]) -> dict[str, Any]:
    sid = _session(body)
    rate_check(sid, "ops/draft/start")
    rid = _run_id(body.get("from_run"))
    group = str(body.get("group", ""))
    if not re.fullmatch(r"[A-Za-z0-9:._-]{3,120}", group):
        raise ValueError("pick a gap group")
    src = str(body.get("model_source", "local"))
    if src != "local":
        raise ValueError("drafting an operation runs on the local model here; frontier drafting needs the owner (B3)")
    did = _new_run_id("ui-op")
    cmd = ["repoforge", "ops", "draft", "--group", group, "--from-run", rid, "--run-id", did, "--source", "local"]
    return _start("draft", cmd, did, ORUNS / did, sid)


def cancel(body: dict[str, Any]) -> dict[str, Any]:
    sid = _session(body)
    job = Jobs._jobs.get(str(body.get("job", "")))
    if job is None or job.status not in ("starting", "running"):
        raise ValueError("no such running job")
    if not secrets.compare_digest(str(body.get("cancel_key", "")), job.key):
        raise ValueError("only the page that started a job can cancel it")
    _store().audit("ui-cancel", job.run_id, "cancelled from the page", session=anon(sid))
    return cancel_job(job, "cancelled from the page")


# ------------------------------------------------------------------------------------------------ global actions

def _global(route: str, body: dict[str, Any]) -> str:
    sid = _session(body)
    rate_check(sid, route)
    why = busy()
    if why:
        raise ValueError(f"refused while a world job runs: {why}")
    return sid


def revert(body: dict[str, Any]) -> dict[str, Any]:
    sid = _global("world/revert", body)
    st = _store()
    to = int(body.get("to", 0))
    if to not in st.numbers():
        raise ValueError("no such version")
    reason = str(body.get("reason") or "from the page")[:200]
    before = st.active()
    st.revert(to, reason=reason, session=anon(sid))
    return {"active": st.active(), "before": before, "undo": {"to": before}}


def adopt(body: dict[str, Any]) -> dict[str, Any]:
    sid = _global("world/adopt", body)
    from repoforge.world.update import stage1b as B

    rid = _run_id(body.get("run"))
    before = _store().active()
    out = B.adopt(rid, reason=str(body.get("reason") or "adopted from the page")[:200], session=anon(sid),
                  store=_store(), runs=WRUNS)
    return {**out, "before": before, "undo": {"to": before}}


def reset(body: dict[str, Any]) -> dict[str, Any]:
    sid = _global("world/reset", body)
    from repoforge.world.update import stage1b as B

    if body.get("confirm") is not True:
        raise ValueError("confirm the reset")
    dom = _domain(body.get("domain"))
    before = _store().active()
    out = B.reset_demo(dom, st=_store(), runs=WRUNS, reason="reset from the page", session=anon(sid))
    return {**out, "before": before, "undo": {"to": before}}


def _lift(fn: Any) -> Any:
    return lambda q, ctx: fn(q)


GET_ROUTES = {"world/overview": _lift(overview), "world/browse": _lift(browse), "world/versions": _lift(versions),
              "world/runs": _lift(runs), "world/queue": _lift(review_queue), "world/compare": _lift(compare),
              "world/gaps": _lift(gaps), "world/catalogue": _lift(catalogue), "world/state": _lift(state),
              "world/groups": _lift(groups)}

POST_ROUTES = {"world/update/start": lambda b, ctx: update_start(b),
               "world/experiment/start": lambda b, ctx: experiment_start(b),
               "world/review": lambda b, ctx: review_post(b), "ops/draft/start": lambda b, ctx: draft_start(b),
               "world/job/cancel": lambda b, ctx: cancel(b), "ops/draft/cancel": lambda b, ctx: cancel(b),
               "world/revert": lambda b, ctx: revert(b), "world/adopt": lambda b, ctx: adopt(b),
               "world/reset": lambda b, ctx: reset(b)}

#: POST routes that receive the anonymous session id (injected by the server from the session cookie)
SESSION_PREFIXES = ("world/", "ops/", "settings/", "made/")  # made/: the Lean re-check's rate limit
