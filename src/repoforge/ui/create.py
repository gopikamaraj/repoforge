"""v1.9 Stage 8, block 1: "Create a task" live, one job at a time, separate from build and validate.

A job runs ``repoforge factory run --repo <repo> (--no-model | --chooser model) --ideas 1 --run-id ui-<stamp>
--through portfolio``: the chooser picks a gap, an attach point and rules, code assembles the spec, and each gate gives
its verdict. It ends at a spec (never a package). For the repository that builds (``page_repos.BUILD_REPO``) the spec
can then be built and validated from block 2 (``runner/start`` with a ``made:`` id); the others end at the spec.

Guards (DESIGN of Stage 8): one creation job at a time on the whole server (a lock file, like the runner's); ``--ideas
1``; a time limit per job; the only inputs are the repo and the chooser, both picked from fixed lists, so no free text
reaches the generator; a job is cancelled only with the key its own start returned. Nothing here reads ``.env``: the
factory's settings loader does, in the child process, and a missing endpoint is reported (exit 6), never faked.
"""

from __future__ import annotations

from repoforge.adapters.page_repos import BUILD_REPO

import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from repoforge.ui import runner, sources

REPO = sources.REPO
JOBS = REPO / "runs" / "ui-create"
LOCK = JOBS / ".lock"
RUNS = REPO / "docs" / "research" / "factory-set" / "runs"
PREFIX = "ui-"
MAX_JOB_SECONDS = 15 * 60
CHOOSERS = {"code": ["--no-model"], "model": ["--chooser", "model"]}
CHOOSER_LABEL = {"code": "code (no model)", "model": "local model (gemma4:31b through the settings file's endpoint)"}
COMMAND_PREFIX: list[str] | None = None  # tests only: run this instead of the repoforge command
EXIT_ENDPOINT = 6
#: the five verdicts the page shows, each from the factory's own gate records
GATES = (("grounded", "the gap fits the rules and has peer evidence"),
         ("novel", "not an existing task, and not a repeat of an earlier choice"),
         ("valid", "the spec assembles, and its instruction, tests, reference code and wrong solutions pass"),
         ("distinct", "far enough from every counted task, in the spec and in the code it changes"),
         ("certified", "every expected answer is checked by Lean"))
GATE_OF = {"choice": "grounded", "duplicate": "novel", "valid": "valid", "guardrail": "valid", "instruction": "valid",
           "code": "valid", "strength": "valid", "distinct": "distinct", "distinct_code": "distinct", "lean": "certified"}


def repos() -> list[dict[str, Any]]:
    """The repo selector: each repo's pin and whether this page can create a spec for it."""
    from repoforge.adapters import page_repos as R  # noqa: PLC0415

    return R.registry()


def _repo(name: str) -> dict[str, Any]:
    for r in repos():
        if r["name"] == name:
            return r
    raise ValueError("unknown repo")


def command(repo: str, chooser: str, run_id: str, gap: str | None = None) -> list[str]:
    if chooser not in CHOOSERS:
        raise ValueError("unknown chooser")
    if not re.fullmatch(r"ui-[0-9TZ]{16}", run_id):
        raise ValueError("bad run id")
    if gap is not None and not re.fullmatch(r"cap:[a-z0-9-]{2,60}:[a-z0-9-]{2,120}", gap):
        raise ValueError("bad gap id")
    return ["repoforge", "factory", "run", "--repo", repo, *CHOOSERS[chooser], "--ideas", "1", "--run-id", run_id,
            "--through", "portfolio", *(["--gap", gap] if gap else [])]


# ------------------------------------------------------------------------------------------------ the lock and jobs

def lock_state() -> dict[str, Any] | None:
    try:
        d = json.loads(LOCK.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if d.get("pid") == os.getpid() and Jobs.active() is not None:
        return d
    if d.get("pid") != os.getpid() and runner.pid_alive(int(d.get("pid") or 0)):
        return d
    LOCK.unlink(missing_ok=True)  # left by a process that is gone, or by this one after its job ended
    return None


class Job:
    def __init__(self, jid: str, repo: str, chooser: str, gap: str | None = None) -> None:
        self.id, self.repo, self.chooser = jid, repo, chooser
        self.run_id = f"{PREFIX}{jid}"
        self.key = secrets.token_urlsafe(16)
        self.cmd = command(repo, chooser, self.run_id, gap)
        self.events: list[dict[str, Any]] = []
        self.cond = threading.Condition()
        self.status = "starting"
        self.proc: subprocess.Popen[bytes] | None = None
        self.exit: int | None = None
        self.view: dict[str, Any] | None = None
        self.t0 = time.monotonic()
        self.cancelled = False

    def emit(self, typ: str, **kw: Any) -> None:
        with self.cond:
            self.events.append({"n": len(self.events), "type": typ, "t": round(time.monotonic() - self.t0, 1), **kw})
            self.cond.notify_all()

    def info(self) -> dict[str, Any]:
        return {"job": self.id, "repo": self.repo, "chooser": self.chooser, "status": self.status,
                "command": " ".join(self.cmd), "events": len(self.events)}


class Jobs:
    _jobs: dict[str, Job] = {}
    _lock = threading.Lock()

    @classmethod
    def get(cls, jid: str) -> Job | None:
        return cls._jobs.get(jid)

    @classmethod
    def active(cls) -> Job | None:
        return next((j for j in cls._jobs.values() if j.status in ("starting", "running")), None)


def busy_reason() -> str | None:
    lk = lock_state()
    if lk:
        return f"a task is being created ({lk.get('job')}, started {lk.get('started')})"
    from repoforge.ui import runner  # noqa: PLC0415

    rk = runner.lock_state()  # a Lean re-check (V20-D38) uses the same lean/ build folder as the create gates
    if rk and str(rk.get("run", "")).startswith("lean-recheck"):
        return f"a Lean re-check is running (started {rk.get('started')})"
    return None


def start(body: dict[str, Any]) -> dict[str, Any]:
    repo, chooser = str(body.get("repo", "")), str(body.get("chooser", ""))
    gap = str(body["gap"]) if body.get("gap") else None
    if set(body) - {"repo", "chooser", "gap"}:
        raise ValueError("only repo, chooser and gap are accepted")
    if gap is not None:
        command(repo, "code", "ui-00000000T000000Z", gap)  # validates the gap id
    r = _repo(repo)
    if not r["create"]:
        raise ValueError(f"{repo}: {r['status']}")
    if chooser not in CHOOSERS:
        raise ValueError("unknown chooser")
    JOBS.mkdir(parents=True, exist_ok=True)
    jid = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    with Jobs._lock:
        why = busy_reason()
        if why:
            a = Jobs.active()
            return {"busy": True, "why": why, "active": a.info() if a else None}
        try:
            fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            return {"busy": True, "why": "another job holds the lock"}
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"job": jid, "pid": os.getpid(), "started": jid}, f)
        if (RUNS / f"{PREFIX}{jid}").exists():  # two starts in one second: the second waits for the next
            LOCK.unlink(missing_ok=True)
            return {"busy": True, "why": "try again in a second"}
        job = Job(jid, repo, chooser, gap)
        Jobs._jobs[jid] = job
    threading.Thread(target=_drive_safe, args=(job,), daemon=True, name=f"create-{jid}").start()
    return {"job": jid, "run_id": job.run_id, "command": " ".join(job.cmd), "cancel_key": job.key}


def _argv(job: Job) -> list[str]:
    if COMMAND_PREFIX is not None:
        return [*COMMAND_PREFIX, *job.cmd[1:]]
    exe = shutil.which("repoforge") or str(Path(sys.executable).with_name("repoforge" + (".exe" if os.name == "nt" else "")))
    return [exe, *job.cmd[1:]]


# the stop reason of a failed run: its last error line (a Python exception or an ``error:`` line), paths cut to names
_ERRLINE = re.compile(r"^(?:[A-Za-z_][\w.]*(?:Error|Exception|Exit|Interrupt)|error|Error|fatal)\b\s*:")
_PATH = re.compile(r"(?:[A-Za-z]:|<HOME>|[\w.~-]+)?(?:[\\/][^\s\\/:'\"()<>]+)+[\\/]([^\s\\/:'\"()<>]+)")
_FRAME = " \t│┃|╭╮╰╯─━"


def stop_reason(lines: list[str]) -> str | None:
    for line in reversed(lines):
        s = line.strip(_FRAME)
        if _ERRLINE.match(s):
            return _PATH.sub(r"\1", s)[:300]
    return None


_TRIAL = re.compile(r"^\s*(?P<pid>ui-\S+) (?P<who>heuristic|model|cloud)(?: trial)? (?P<n>\d+): (?P<status>\w+)\s*(?P<rules>.*)$")


def _drive_safe(job: Job) -> None:
    """Any failure ends the job and releases the lock (a stuck job would block every visitor)."""
    try:
        _drive(job)
    except Exception as exc:  # noqa: BLE001
        if job.proc is not None and job.proc.poll() is None:
            cancel_job(job, "internal error")
        if job.status in ("starting", "running"):
            _finish(job, "error", f"{type(exc).__name__}: {exc}")


def _drive(job: Job) -> None:
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "NO_COLOR": "1"}
    flags = subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0
    job.emit("start", command=" ".join(job.cmd), chooser=CHOOSER_LABEL[job.chooser])
    job.emit("step", step="repo model", detail=_repo_model_line(job.repo))
    try:
        job.proc = subprocess.Popen(_argv(job), cwd=REPO, env=env, stdout=subprocess.PIPE,  # noqa: S603
                                    stderr=subprocess.STDOUT, creationflags=flags)
    except OSError as exc:
        _finish(job, "error", str(exc))
        return
    job.status = "running"
    watchdog = threading.Timer(MAX_JOB_SECONDS, lambda: job.status == "running" and cancel_job(job, "time limit"))
    watchdog.daemon = True
    watchdog.start()  # the limit holds even when the job prints nothing
    assert job.proc.stdout is not None
    for raw in iter(job.proc.stdout.readline, b""):
        line = runner.scrub(raw.decode("utf-8", errors="replace")).rstrip()
        if not line or line.lstrip().startswith(('"', "{", "}", "]")):
            continue
        m = _TRIAL.match(line)
        if m:
            job.emit("trial", n=int(m["n"]), who=m["who"], status=m["status"], rules=m["rules"].strip())
        job.emit("log", line=line[:500])
        if time.monotonic() - job.t0 > MAX_JOB_SECONDS:
            cancel_job(job, "time limit")
    job.exit = job.proc.wait()
    watchdog.cancel()
    if job.cancelled:
        _finish(job, "cancelled", "cancelled")
    elif job.exit == EXIT_ENDPOINT:
        _finish(job, "endpoint-unavailable", "The model endpoint is not available. Nothing was asked of a model; "
                                             "use the code chooser instead.")
    elif job.exit:
        why = stop_reason([e["line"] for e in job.events if e["type"] == "log"])
        _finish(job, "error", (f"stopped: {why} (exit code {job.exit})" if why
                               else f"the factory run ended with exit code {job.exit}"))
    else:
        _finish(job, "done")


def _finish(job: Job, status: str, message: str | None = None) -> None:
    """The view first, then the status: a reader that sees the job ended also sees its result."""
    try:
        if status == "done":
            job.view = result_view(job.run_id)
            job.emit("result", view=job.view)
        (JOBS / f"{job.id}.json").write_text(json.dumps({"job": job.id, "repo": job.repo, "chooser": job.chooser,
                                                         "run_id": job.run_id, "status": status, "exit": job.exit,
                                                         "command": " ".join(job.cmd), "message": message,
                                                         "view": job.view}, indent=1), encoding="utf-8")
    except Exception as exc:  # noqa: BLE001 - the job still ends and releases the lock
        message = f"{message or ''} (result view failed: {type(exc).__name__}: {exc})".strip()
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


def cancel(body: dict[str, Any]) -> dict[str, Any]:
    job = Jobs.get(str(body.get("job", "")))
    if job is None or job.status not in ("starting", "running"):
        raise ValueError("no such running job")
    if not secrets.compare_digest(str(body.get("cancel_key", "")), job.key):
        raise ValueError("only the page that started a job can cancel it")
    return cancel_job(job, "cancelled from the page")


def stream(jid: str, start_n: int = 0):  # noqa: ANN201
    job = Jobs.get(jid)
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


# ------------------------------------------------------------------------------------------------ result views

def _repo_model_line(repo: str) -> str:
    from repoforge.intent import gates as G  # noqa: PLC0415

    p = REPO / "docs" / "research" / "intent" / "model" / repo / "repo-model.json"
    try:
        m = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return f"{repo}: repo model not found"
    tag = next((r["tag"] for r in repos() if r["name"] == repo), "") or "its pin"
    return (f"{repo} at {tag}: {len(m.get('surfaces') or [])} surfaces, "
            f"{len(m.get('gaps') or [])} gaps, {len(G.open_gaps(m))} with peer evidence that a rule answers")


def gate_rows(rec: dict[str, Any]) -> list[dict[str, Any]]:
    """The five verdicts, in order: passed up to the stopping gate, that gate stopped, the rest not reached."""
    stopped = GATE_OF.get(rec.get("status") or "", None) if rec.get("status") != "ready" else None
    if rec.get("status") == "choice" and any("already" in str(f) or "duplicate" in str(f) for f in rec.get("findings") or []):
        stopped = "novel"
    rows, after = [], False
    for name, meaning in GATES:
        if after:
            rows.append({"gate": name, "verdict": "not reached", "meaning": meaning})
            continue
        if name == stopped:
            rows.append({"gate": name, "verdict": "stopped", "meaning": meaning,
                         "reason": "; ".join(str(x) for x in rec.get("findings") or [])[:600] or rec.get("stop_reason")})
            after = True
        else:
            rows.append({"gate": name, "verdict": "passed", "meaning": meaning})
    if stopped is None and rec.get("status") not in ("ready", None):
        rows = [{"gate": n, "verdict": "not reached", "meaning": m} for n, m in GATES]
    return rows


def result_view(run_id: str) -> dict[str, Any]:
    """What one created idea came to: the gap (with peers and evidence ids), who chose what, the spec, each gate's
    verdict, and for a ready spec its instruction preview and expected answers."""
    if not run_id.startswith(PREFIX) or not re.fullmatch(r"ui-[0-9TZ]{16}", run_id):
        raise ValueError("bad run id")
    base = RUNS / run_id
    recs = sorted((base / "candidates").glob("*.json"))
    if not recs:
        return {"status": "none", "headline": "stopped: the chooser had nothing left to offer", "run_id": run_id}
    rec = json.loads(recs[-1].read_text(encoding="utf-8"))
    repo = json.loads((base / "run.json").read_text(encoding="utf-8")).get("repo", BUILD_REPO)
    gap = rec.get("gap") or {}
    out: dict[str, Any] = {
        "run_id": run_id, "pid": rec["pid"], "repo": repo, "status": rec["status"], "chooser": rec.get("chooser"),
        "gap": {k: gap.get(k) for k in ("gap_id", "name", "family", "peers", "evidence")},
        "attach_point": rec.get("target"), "rules": rec.get("rules"), "decisions": rec.get("decisions") or {},
        "trail": [{"trial": t.get("trial"), "chooser": t.get("chooser"), "status": t.get("status"),
                   "rules": [r["rule"] for r in (t.get("choice") or {}).get("rules") or []]} for t in rec.get("trail") or []],
        "gates": gate_rows(rec), "lean": rec.get("lean"), "build_here": repo == BUILD_REPO,
    }
    if rec["status"] == "ready":
        spec = base / "specs" / f"{rec['pid']}.ir.yaml"
        out["headline"] = f"new spec ready: {rec.get('task')}"
        out["task"] = rec.get("task")
        out["spec_text"] = spec.read_text(encoding="utf-8") if spec.is_file() else None
        out["instruction"], out["answers"] = _preview(spec)
        if repo != BUILD_REPO:
            out["note"] = f"Spec ready, certified by Lean. Build and validation run on {BUILD_REPO} only."
    else:
        stop = next((g for g in out["gates"] if g["verdict"] == "stopped"), None)
        out["headline"] = f"stopped at {stop['gate']}: {stop.get('reason') or ''}".strip() if stop else \
            f"stopped: {rec['status']}"
    return out


def _preview(spec: Path) -> tuple[str | None, list[dict[str, Any]]]:
    if not spec.is_file():
        return None, []
    from repoforge.ir.validation import load_feature  # noqa: PLC0415
    from repoforge.synth.cases import derive_cases  # noqa: PLC0415
    from repoforge.synth.instruction import render_instruction  # noqa: PLC0415

    f = load_feature(spec)
    try:
        text = render_instruction(f)
    except Exception as exc:  # noqa: BLE001
        text = f"(instruction preview failed: {type(exc).__name__})"
    answers = []
    for c in derive_cases(f)[:12]:
        o = c.outcome
        answers.append({"case": c.label, "argv": list(c.inv.argv), "env": dict(c.inv.env), "config": c.inv.config,
                        "expect": ({"error": o.message, "exit": o.exit_code} if getattr(o, "message", None) is not None
                                   else {"values": {k: v for k, v in (getattr(o, "values", {}) or {}).items()}})})
    return text, answers


def made_runs() -> list[dict[str, Any]]:
    """Block 2's group "Made live on this page" (not counted): ui- runs of the building repository with a ready spec."""
    out = []
    for base in sorted(RUNS.glob(f"{PREFIX}*"), reverse=True):
        try:
            run = json.loads((base / "run.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if run.get("repo") != BUILD_REPO:
            continue
        for p in sorted((base / "candidates").glob("*.json")):
            rec = json.loads(p.read_text(encoding="utf-8"))
            if rec.get("status") == "ready":
                built = base / "code" / rec["pid"] / "build.json"
                b = json.loads(built.read_text(encoding="utf-8")) if built.is_file() else None
                out.append({"id": f"made:{base.name}", "run_id": base.name, "repo": run["repo"], "task": rec.get("task"),
                            "chooser": rec.get("chooser"), "counted": False, "rules": rec.get("rules"),
                            "built": None if b is None else ("QUICK_OK" if b.get("accepted") and b.get("validation") == "quick"
                                                             else "ACCEPTED" if b.get("accepted") else b.get("stop"))})
    return out


def state(q: dict[str, str]) -> dict[str, Any]:  # noqa: ARG001
    a = Jobs.active()
    return {"busy": busy_reason(), "active": a.info() if a else None, "repos": repos(),
            "choosers": [{"id": k, "label": v} for k, v in CHOOSER_LABEL.items()], "gates": [g for g, _ in GATES],
            "made": made_runs(), "plan": {r["name"]: {c: " ".join(command(r["name"], c, "ui-YYYYMMDDTHHMMSSZ".replace(
                "YYYYMMDDTHHMMSSZ", "00000000T000000Z"))) for c in CHOOSERS} for r in repos() if r["create"]}}


def result(q: dict[str, str]) -> dict[str, Any]:
    job = Jobs.get(q.get("job", ""))
    if job is not None:
        return {"status": job.status, "view": job.view, **job.info()}
    p = JOBS / f"{re.sub(r'[^0-9TZ]', '', q.get('job', ''))}.json"
    if p.is_file():
        return json.loads(p.read_text(encoding="utf-8"))
    raise FileNotFoundError("no such job")


GET_ROUTES = {"create/state": lambda q, ctx: state(q), "create/result": lambda q, ctx: result(q)}
#: Stage 8: the one new POST route for creation, and its cancel route (next to runner/start and runner/cancel)
POST_ROUTES = {"create/start": lambda body, ctx: start(body), "create/cancel": lambda body, ctx: cancel(body)}
