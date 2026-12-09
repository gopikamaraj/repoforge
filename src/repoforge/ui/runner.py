"""Run a shipped package in Harbor from the UI, and show a run from saved evidence (replay).

Two sources feed one result view (``build_view``):

* **live**: ``harbor run`` started by this module (one at a time, behind a lock file), its output streamed to the page;
* **replay**: the committed Harbor output in ``evidence/validation/<task>/official/`` (nop, oracle) and
  ``evidence/validation/<task>/v16/`` (wrong solutions), read with no Docker.

Wording: "oracle" means only Harbor's ``-a oracle`` run (it applies ``solution/``). Nothing here calls a model, opens
``.env`` or touches ``tasks/``: a wrong solution runs from a temporary copy of the package under ``runs/ui/``.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import threading
import time
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from repoforge.ui import package_api, sources

REPO = sources.REPO
RUNS = REPO / "runs" / "ui"
LOCK = RUNS / ".lock"
MAX_FILE = 2 * 1024 * 1024
MAX_RUN_SECONDS = 3600
HARBOR_PREFIX: list[str] | None = None  # tests only: run this instead of the harbor command
FACTORY_PREFIX: list[str] | None = None  # tests only: run this instead of the repoforge command (v1.9 Stage 8)
MADE_RUNS = REPO / "docs" / "research" / "factory-set" / "runs"
_HOME = re.compile(r"(?i)(?:file:///)?[A-Z]:(?:\\\\|\\|/)+Users(?:\\\\|\\|/)+[^\\/\"'\s]+")
_FILES_OK = ("verifier/", "agent/", "result.json", "config.json", "trial.log", "job.log", "console.txt", "lock.json",
             "harbor-console.txt")


def scrub(text: str) -> str:
    """Replace the user's home folder with ``<HOME>`` in anything shown or served."""
    return _HOME.sub("<HOME>", text)


# --------------------------------------------------------------------------------------------- JUnit and the rule

def parse_junit(raw: bytes, key: str) -> dict[str, tuple[str, float]]:
    """test id -> (passed|failed|error|skipped, seconds). The id is ``name`` or ``classname::name`` (verifier.json)."""
    if b"<!DOCTYPE" in raw or b"<!ENTITY" in raw:
        raise ValueError("DOCTYPE/ENTITY in report")
    out: dict[str, tuple[str, float]] = {}
    for case in ET.fromstring(raw).iter("testcase"):
        name = case.get("name", "")
        tid = name if key == "name" else f"{case.get('classname', '')}::{name}"
        st = ("failed" if case.find("failure") is not None else "error" if case.find("error") is not None
              else "skipped" if case.find("skipped") is not None else "passed")
        try:
            secs = float(case.get("time") or 0)
        except ValueError:
            secs = 0.0
        out[tid] = (st, secs)
    return out


def reward_panel(lists: dict[str, Any], feat: dict[str, tuple[str, float]] | None,
                 reg: dict[str, tuple[str, float]] | None, summary: dict[str, Any], recorded: float | None) -> dict[str, Any]:
    """The Participant Guide's rule 6, step by step, from the counts (the same rule as ``tests/score.py``)."""
    f2p, guards, baseline = lists["feature"], lists["guards"], lists["regression"]
    feat, reg = feat or {}, reg or {}
    passed = lambda m, t: m.get(t, ("missing", 0))[0] == "passed"  # noqa: E731
    reg_failed = sum(1 for t in baseline if not passed(reg, t))
    guard_failed = sum(1 for t in guards if not passed(feat, t))
    feat_pass = sum(1 for t in f2p if passed(feat, t))
    problems = list(summary.get("problems") or [])
    expected = set(f2p) | set(guards)
    set_ok = set(feat) == expected
    p2p_fail = reg_failed + guard_failed
    steps = [{"label": "integrity", "ok": not problems and set_ok,
              "text": ("no problems recorded by the verifier; the feature report holds exactly the expected "
                       f"{len(expected)} tests") if not problems and set_ok else
              "problems: " + ("; ".join(problems) or f"the feature report differs from the expected {len(expected)} tests")}]
    steps.append({"label": "pass-to-pass (regression and guard tests)", "ok": p2p_fail == 0,
                  "text": f"regression failures: {reg_failed} of {len(baseline)}; guard failures: {guard_failed} of {len(guards)}"
                          f" → {'continue' if p2p_fail == 0 else 'reward 0.0'}"})
    if problems or not set_ok or p2p_fail or not f2p:
        reward = 0.0
        steps.append({"label": "result", "ok": False, "text": "a check above failed → reward 0.0"})
    else:
        reward = round(feat_pass / len(f2p), 6)
        steps.append({"label": "fail-to-pass (feature tests)", "ok": feat_pass == len(f2p),
                      "text": f"feature tests passing: {feat_pass} of {len(f2p)} → reward {reward}"})
    return {"reward": reward, "recorded": recorded, "equal": recorded is not None and abs(recorded - reward) < 1e-9,
            "steps": steps, "counts": {"feature_passed": feat_pass, "feature_total": len(f2p), "guard_failed": guard_failed,
                                       "guard_total": len(guards), "regression_failed": reg_failed,
                                       "regression_total": len(baseline)}}


# --------------------------------------------------------------------------------------------- run file sources

class Files:
    """The files of one Harbor trial (a folder, or a tar of a trial), by path relative to the trial folder."""

    def __init__(self, data: dict[str, bytes], label: str, extra: dict[str, bytes] | None = None) -> None:
        self.data = data
        self.label = label
        self.extra = extra or {}

    def read(self, rel: str) -> bytes | None:
        return self.data.get(rel) if rel in self.data else self.extra.get(rel)

    def names(self) -> list[str]:
        return sorted({*self.data, *self.extra})


def _wanted(rel: str) -> bool:
    return any(rel == p or rel.startswith(p) for p in _FILES_OK)


def files_from_dir(trial: Path, extra: dict[str, bytes] | None = None) -> Files:
    data: dict[str, bytes] = {}
    for f in trial.rglob("*"):
        if f.is_file():
            rel = f.relative_to(trial).as_posix()
            if _wanted(rel) and f.stat().st_size <= 50 * MAX_FILE:
                data[rel] = f.read_bytes()
    return Files(data, trial.name, extra)


def files_from_tar(path: Path) -> Files:
    data: dict[str, bytes] = {}
    extra: dict[str, bytes] = {}
    with tarfile.open(path, "r:gz") as tar:
        members = [m for m in tar.getmembers() if m.isfile() and "/artifacts/" not in m.name]
        trials = sorted({m.name.split("/")[1] for m in members if m.name.count("/") >= 2
                         and m.name.split("/")[2] in ("result.json", "verifier")})
        trial = trials[0] if trials else ""
        for m in members:
            parts = m.name.split("/")
            f = tar.extractfile(m)
            if f is None:
                continue
            if len(parts) >= 3 and parts[1] == trial:
                rel = "/".join(parts[2:])
                if _wanted(rel):
                    data[rel] = f.read()
            elif len(parts) == 2 and parts[1] in ("harbor-console.txt", "job.log", "result.json"):
                extra["console.txt" if parts[1] == "harbor-console.txt" else "job-" + parts[1]] = f.read()
    return Files(data, path.name, extra)


def _first(paths: list[Path]) -> Path | None:
    return sorted(paths)[0] if paths else None


def replay_files(mid: str, kind: str) -> tuple[Files, dict[str, Any]]:
    """The saved Harbor output of ``nop``, ``oracle`` or ``wrong:<id>`` for manifest id ``mid``."""
    ev = REPO / "evidence" / "validation" / mid
    redone = ev / "v181"  # a package rebuilt after v1.6 has its own evidence; the older runs are of the old package
    official, matrix = (redone / "official", "v181") if redone.is_dir() else (ev / "official", "v16")
    if kind in ("nop", "oracle"):
        for job in sorted((official / kind).glob("*")):
            trials = [t for t in job.iterdir() if t.is_dir() and (t / "result.json").is_file()] if job.is_dir() else []
            if trials:
                console = official / f"{kind}-console.txt"
                extra = {"console.txt": console.read_bytes()} if console.is_file() else {}
                return files_from_dir(trials[0], extra), {"source": f"{official.relative_to(REPO).as_posix()}/{kind}/{job.name}"}
        raise FileNotFoundError(f"no saved official {kind} run for {mid}")
    wid = kind.split(":", 1)[1] if kind.startswith("wrong:") else ""
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", wid):
        raise ValueError("bad wrong-solution id")
    plain = ev / matrix / "wrong" / wid  # the run's test results as plain files; the public copy has only these
    if (plain / "verifier").is_dir():
        console = plain / "console.txt"
        extra = {"console.txt": console.read_bytes()} if console.is_file() else {}
        return files_from_dir(plain, extra), {"source": plain.relative_to(REPO).as_posix()}
    tar = _first(list(ev.glob(f"{matrix}/build1/*/*/runs/wrong-{wid}-a1-*.tar.gz")))
    if tar is None:
        raise FileNotFoundError(f"no saved run of wrong solution {wid} for {mid}")
    return files_from_tar(tar), {"source": tar.relative_to(REPO).as_posix()}


# --------------------------------------------------------------------------------------------- the result view

def _iso(s: str | None) -> datetime | None:
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None
    except ValueError:
        return None


def phases_from_result(result: dict[str, Any]) -> list[dict[str, Any]]:
    """Harbor's own spans (result.json). Harbor reports the image build and container start as one span, and the test
    run and the reward as one."""
    def span(*keys: str) -> tuple[float | None, str | None, str | None]:
        starts = [(result.get(k) or {}).get("started_at") for k in keys]
        ends = [(result.get(k) or {}).get("finished_at") for k in keys]
        a, b = _iso(starts[0]), _iso(ends[-1])
        return (round((b - a).total_seconds(), 1) if a and b else None, starts[0], ends[-1])
    out = []
    for pid, label, keys in (("environment", "building image and starting container", ("environment_setup",)),
                             ("agent", "applying patch (nop: none)", ("agent_setup", "agent_execution")),
                             ("verifier", "running tests and writing reward", ("verifier",))):
        secs, a, b = span(*keys)
        out.append({"id": pid, "label": label, "seconds": secs, "start": a, "end": b, "source": "result.json"})
    return out


def build_view(row: dict[str, Any], kind: str, files: Files, meta: dict[str, Any]) -> dict[str, Any]:
    base = package_api.package_dir(row)
    tests = package_api.load_tests(base)
    lists = package_api.split_tests(tests)
    lists["regression"] = tests["regression_baseline"]
    verifier = sources.read_json(f"{base}/tests/verifier.json") or {"feature_id": "name", "regression_id": "classname"}
    fraw, rraw = files.read("verifier/feature-junit.xml"), files.read("verifier/regression-junit.xml")
    feat = parse_junit(fraw, verifier["feature_id"]) if fraw else None
    reg = parse_junit(rraw, verifier["regression_id"]) if rraw else None
    summary = json.loads(files.read("verifier/score-summary.json") or b"{}")
    rtxt = files.read("verifier/reward.txt")
    recorded = float(rtxt.decode().strip()) if rtxt and rtxt.strip() else None
    panel = reward_panel(lists, feat, reg, summary, recorded)
    rows: list[list[Any]] = []
    for lab, ids, m in (("feature", lists["feature"], feat), ("guard", lists["guards"], feat),
                        ("regression", lists["regression"], reg)):
        for t in ids:
            st, secs = (m or {}).get(t, ("missing", 0.0))
            rows.append([t, lab, st, round(secs, 3)])
    result = json.loads(files.read("result.json") or b"{}")
    wid = kind.split(":", 1)[1] if kind.startswith("wrong:") else None
    return {
        "task": package_api.package_dir(row).rsplit("/", 1)[-1], "manifest_id": row["id"], "kind": kind,
        "agent": "nop" if kind == "nop" else "oracle", "wrong_id": wid, **meta,
        "started_at": result.get("started_at"), "finished_at": result.get("finished_at"),
        "phases": phases_from_result(result), "reward_panel": panel,
        "tests": {"rows": rows, "counts": {k: sum(1 for r in rows if r[1] == k) for k in ("feature", "guard", "regression")},
                  "results": {k: sum(1 for r in rows if r[2] == k) for k in ("passed", "failed", "error", "skipped", "missing")}},
        "files": [n for n in files.names() if not n.startswith("agent/") or n.endswith(".txt")],
        "exception": (result.get("exception_info") or None),
    }


def replay(q: dict[str, str]) -> dict[str, Any]:
    row = package_api.resolve(q.get("id", ""))
    kind = q.get("kind", "oracle")
    files, meta = replay_files(row["id"], kind)
    v = build_view(row, kind, files, {"mode": "replay", **meta})
    d = _iso(v["started_at"])
    v["label"] = (f"replay of the run on {d.strftime('%d %b %Y, %H:%M UTC')}, real output" if d
                  else "replay of a saved run, real output")
    v["command"] = command_text(row, kind, "<out_dir>", relative=True, placeholder=True)
    return v


def read_file(q: dict[str, str]) -> tuple[str, bytes]:
    """A raw Harbor output file of a replay or of a finished live run, home path scrubbed."""
    rel = q.get("path", "")
    if not rel or ".." in rel.split("/") or rel.startswith("/") or not _wanted(rel):
        raise ValueError("that file is not served")
    if q.get("mode") == "live":
        run = RunStore.get(q.get("run", ""))
        files = run.files() if run else None
        if files is None:
            raise FileNotFoundError("no such run")
    else:
        row = package_api.resolve(q.get("id", ""))
        files, _ = replay_files(row["id"], q.get("kind", "oracle"))
    raw = files.read(rel)
    if raw is None:
        raise FileNotFoundError(rel)
    return rel, scrub(raw[:MAX_FILE].decode("utf-8", errors="replace")).encode("utf-8")


# --------------------------------------------------------------------------------------------- commands

def _pkg_arg(row: dict[str, Any]) -> str:
    return package_api.package_dir(row)


def command_args(row: dict[str, Any], kind: str, out_dir: str, *, task_dir: str | None = None) -> list[str]:
    """The exact ``harbor`` arguments. nop and oracle: rule 5 of the Participant Guide. A wrong solution runs as
    ``repoforge task validate`` runs it (packaging/validate.py): the oracle agent on a copy of the package whose
    ``solution/patch.diff`` is the wrong patch."""
    if kind in ("nop", "oracle"):
        return ["harbor", "run", "-p", _pkg_arg(row), "-a", kind, "-k", "1", "-o", out_dir, "--no-delete", "-y"]
    return ["harbor", "run", "-p", task_dir or "<copy of the package>", "-a", "oracle", "-o", out_dir,
            "--job-name", "wrong", "-y", "-q"]


def command_text(row: dict[str, Any], kind: str, out_dir: str, *, relative: bool = True, placeholder: bool = False) -> str:
    args = command_args(row, kind, out_dir, task_dir="<copy of the package with the wrong patch>")
    return " ".join(args)


# --------------------------------------------------------------------------------------------- docker and the lock

def _run(cmd: list[str], timeout: float = 15) -> subprocess.CompletedProcess[str] | None:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None


def docker_containers() -> list[dict[str, str]] | None:
    """Running containers (id, name, compose project), or None when Docker does not answer."""
    r = _run(["docker", "ps", "--format", '{{.ID}}\t{{.Names}}\t{{.Label "com.docker.compose.project"}}'])
    if r is None or r.returncode != 0:
        return None
    out = []
    for ln in r.stdout.splitlines():
        parts = ln.split("\t")
        if parts and parts[0]:
            out.append({"id": parts[0], "name": parts[1] if len(parts) > 1 else "", "project": parts[2] if len(parts) > 2 else ""})
    return out


def pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if sys.platform == "win32":  # os.kill(pid, 0) would terminate the process on Windows
        r = _run(["tasklist", "/FI", f"PID eq {pid}", "/NH"])
        return bool(r and str(pid) in r.stdout)
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def lock_state() -> dict[str, Any] | None:
    """The live lock, or None. A lock left by a process that no longer exists is removed."""
    try:
        d = json.loads(LOCK.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if d.get("pid") == os.getpid() and RunStore.active() is not None:
        return d
    if not pid_alive(int(d.get("pid") or 0)):
        LOCK.unlink(missing_ok=True)
        return None
    return d


def busy_reason() -> str | None:
    """Why a new job must not start now, or None."""
    lk = lock_state()
    if lk:
        return f"a run is already in progress ({lk.get('run')}, started {lk.get('started')})"
    cs = docker_containers()
    if cs is None:
        return "Docker is not answering"
    if cs:
        return f"Docker is busy: {len(cs)} container(s) running"
    return None


# --------------------------------------------------------------------------------------------- the live run

class Run:
    def __init__(self, rid: str, row: dict[str, Any], kind: str) -> None:
        self.id, self.row, self.kind = rid, row, kind
        self.dir = RUNS / rid
        self.out = self.dir / "out"
        self.events: list[dict[str, Any]] = []
        self.cond = threading.Condition()
        self.status = "starting"
        self.proc: subprocess.Popen[bytes] | None = None
        self.t0 = time.monotonic()
        self.containers: dict[str, dict[str, str]] = {}
        self.cancelled = False
        self.phase_marks: dict[str, float] = {}
        self.view: dict[str, Any] | None = None
        self.exit: int | None = None
        self.cmd: list[str] = []
        self.events_proc: subprocess.Popen[str] | None = None

    def emit(self, typ: str, **kw: Any) -> None:
        with self.cond:
            self.events.append({"n": len(self.events), "type": typ, "t": round(time.monotonic() - self.t0, 1), **kw})
            self.cond.notify_all()

    def mark(self, phase: str) -> None:
        if phase not in self.phase_marks:
            self.phase_marks[phase] = round(time.monotonic() - self.t0, 1)
            self.emit("phase", phase=phase)

    def trial_dir(self) -> Path | None:
        for p in self.out.glob("*/*"):
            if p.is_dir() and (p / "result.json").is_file():
                return p
        for p in self.out.glob("*/*"):
            if p.is_dir() and not p.name.startswith("."):
                return p
        return None

    def files(self) -> Files | None:
        t = self.trial_dir()
        if t is None:
            return None
        console = self.dir / "console.txt"
        return files_from_dir(t, {"console.txt": console.read_bytes()} if console.is_file() else {})

    def info(self) -> dict[str, Any]:
        return {"run": self.id, "task": package_api.package_dir(self.row).rsplit("/", 1)[-1], "kind": self.kind,
                "status": self.status, "command": " ".join(self.cmd), "events": len(self.events)}


class RunStore:
    _runs: dict[str, Run] = {}
    _lock = threading.Lock()

    @classmethod
    def get(cls, rid: str) -> Run | None:
        return cls._runs.get(rid)

    @classmethod
    def active(cls) -> Run | None:
        for r in cls._runs.values():
            if r.status in ("starting", "running"):
                return r
        return None


def plan(q: dict[str, str]) -> dict[str, Any]:
    """What a run would execute, and whether it may start now. Nothing starts here."""
    row = package_api.resolve(q.get("id", ""))
    kinds = ["nop", "oracle"] + [f"wrong:{w['id']}" for w in package_api.wrong_solutions(row)]
    kind = q.get("kind") or "oracle"
    if kind not in kinds:
        raise ValueError("unknown run kind")
    stamp = "<UTC timestamp>"
    out = f"runs/ui/{stamp}/out"
    return {"id": package_api.package_dir(row).rsplit("/", 1)[-1], "kinds": kinds, "kind": kind,
            "command": " ".join(command_args(row, kind, out, task_dir=f"runs/ui/{stamp}/task")),
            "note": ("the oracle agent applies solution/patch.diff" if kind == "oracle" else
                     "no patch: the agent does nothing" if kind == "nop" else
                     "a copy of the package whose solution/patch.diff is the wrong patch (not under tasks/)"),
            "busy": busy_reason()}


def _copy_with_patch(row: dict[str, Any], dest: Path, wrong_id: str) -> Path:
    """A temporary copy of the package for a wrong solution, built as ``packaging/validate._copy_with_patch`` does."""
    src = REPO / package_api.package_dir(row)
    w = next((x for x in package_api.wrong_solutions(row) if x["id"] == wrong_id), None)
    if w is None:
        raise ValueError("unknown wrong solution")
    shutil.copytree(src, dest, ignore=shutil.ignore_patterns("artifacts"))
    (dest / "solution" / "patch.diff").write_bytes((sources.read_text(w["path"]) or "").encode("utf-8"))
    toml = dest / "task.toml"
    text = toml.read_text(encoding="utf-8")
    name = src.name
    old = f'name = "repoforge/{name}"'
    if text.count(old) != 1:
        raise ValueError("cannot rename the temporary task copy")
    toml.write_text(text.replace(old, f'name = "repoforge/{name}-{wrong_id[:24]}"'), encoding="utf-8", newline="\n")
    return dest


def made_row(ident: str) -> dict[str, Any]:
    """v1.9 Stage 8: a spec made on the live page (``made:ui-<stamp>``), built and validated from block 2."""
    run_id = ident.removeprefix("made:")
    if not re.fullmatch(r"ui-[0-9TZ]{16}", run_id):
        raise ValueError("bad id")
    base = MADE_RUNS / run_id
    try:
        settings = json.loads((base / "run.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise KeyError("no such page-made run") from exc
    from repoforge.adapters.page_repos import BUILD_REPO  # noqa: PLC0415

    if settings.get("repo") != BUILD_REPO:
        raise ValueError(f"build and validation run on {BUILD_REPO} only")
    for path in sorted((base / "candidates").glob("*.json")):
        rec = json.loads(path.read_text(encoding="utf-8"))
        if rec.get("status") == "ready":
            return {"id": ident, "path": f"made/{rec['task']}", "made": run_id, "repo": settings["repo"], "pid": rec["pid"],
                    "task": rec["task"]}
    raise ValueError("this run has no ready spec")


def made_view(row: dict[str, Any]) -> dict[str, Any] | None:
    path = MADE_RUNS / row["made"] / "code" / row["pid"] / "build.json"
    if not path.is_file():
        return None
    b = json.loads(path.read_text(encoding="utf-8"))
    quick = b.get("validation") == "quick"
    verdict = ("QUICK_OK" if quick else "ACCEPTED") if b.get("accepted") else (b.get("stop") or "not accepted")
    return {"made": True, "task": row["task"], "run_id": row["made"], "verdict": verdict, "validation": b.get("validation"),
            "harbor": b.get("harbor"), "lean": b.get("lean"), "sanity": b.get("sanity"),
            "wrong_in_package": b.get("wrong_in_package"), "counted": False,
            "label": "made live on this page: not counted"}


def _start_made(body: dict[str, Any]) -> dict[str, Any]:
    row = made_row(str(body.get("id", "")))
    mode = str(body.get("kind", "quick"))
    if mode not in ("quick", "full"):
        raise ValueError("validation is quick or full")
    base = MADE_RUNS / row["made"]
    if (base / "code" / row["pid"] / "build.json").is_file():
        raise ValueError("this spec has already been built and validated")
    if FACTORY_PREFIX is None and shutil.which("harbor") is None:
        raise ValueError("the harbor command is not installed")
    RUNS.mkdir(parents=True, exist_ok=True)
    rid = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    with RunStore._lock:
        why = busy_reason()
        if why:
            return {"busy": True, "why": why}
        try:
            fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            return {"busy": True, "why": "another run holds the lock"}
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"run": rid, "pid": os.getpid(), "started": rid}, f)
        run = Run(rid, row, f"factory:{mode}")
        RunStore._runs[rid] = run
    run.dir.mkdir(parents=True, exist_ok=True)
    run.out.mkdir(parents=True, exist_ok=True)
    try:  # the page's choice of validation mode, recorded in the page-made run's own settings (never a counted run)
        settings = json.loads((base / "run.json").read_text(encoding="utf-8"))
        settings["validate"] = mode
        from repoforge.irloop import common as K  # noqa: PLC0415 - the factory's own record format

        K.write(base / "run.json", K.dumps(settings))
        run.cmd = ["repoforge", "factory", "run", "--repo", row["repo"], "--run-id", row["made"]]
    except Exception as exc:  # noqa: BLE001
        _finish(run, "error", message=str(exc))
        raise
    threading.Thread(target=_drive, args=(run,), daemon=True, name=f"run-{rid}").start()
    return {"run": rid, "command": " ".join(run.cmd)}


def start(body: dict[str, Any]) -> dict[str, Any]:
    if str(body.get("id", "")).startswith("made:"):  # v1.9 Stage 8: block 2 builds a spec made on the page
        return _start_made(body)
    row = package_api.resolve(str(body.get("id", "")))
    kind = str(body.get("kind", ""))
    if kind not in ("nop", "oracle") and not kind.startswith("wrong:"):
        raise ValueError("unknown run kind")
    if kind.startswith("wrong:") and kind.split(":", 1)[1] not in {w["id"] for w in package_api.wrong_solutions(row)}:
        raise ValueError("unknown wrong solution")
    if HARBOR_PREFIX is None and shutil.which("harbor") is None:
        raise ValueError("the harbor command is not installed")
    RUNS.mkdir(parents=True, exist_ok=True)
    rid = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    with RunStore._lock:
        why = busy_reason()
        if why:
            return {"busy": True, "why": why}
        try:  # the lock file: created exclusively, so a second start cannot pass
            fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            return {"busy": True, "why": "another run holds the lock"}
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"run": rid, "pid": os.getpid(), "started": rid}, f)
        run = Run(rid, row, kind)
        RunStore._runs[rid] = run
    run.dir.mkdir(parents=True, exist_ok=True)
    run.out.mkdir(parents=True, exist_ok=True)
    rel = f"{RUNS.relative_to(REPO).as_posix()}/{rid}"
    try:
        task_dir = None
        if kind.startswith("wrong:"):
            task_dir = _copy_with_patch(row, run.dir / "task", kind.split(":", 1)[1]).relative_to(REPO).as_posix()
        run.cmd = command_args(row, kind, f"{rel}/out", task_dir=task_dir)
    except Exception as exc:  # noqa: BLE001
        _finish(run, "error", message=str(exc))
        raise
    threading.Thread(target=_drive, args=(run,), daemon=True, name=f"run-{rid}").start()
    return {"run": rid, "command": " ".join(run.cmd)}


def resolve(name: str) -> str:
    """A command on PATH; for ``repoforge``, else the one installed beside this Python (a server started without its
    virtual environment on PATH), as ``ui.create`` does."""
    found = shutil.which(name)
    if found:
        return found
    if name == "repoforge":
        beside = Path(sys.executable).with_name("repoforge" + (".exe" if os.name == "nt" else ""))
        if beside.is_file():
            return str(beside)
    return name


def _drive(run: Run) -> None:
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "COLUMNS": "160", "NO_COLOR": "1"}
    flags = subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0
    run.emit("start", command=" ".join(run.cmd), kind=run.kind)
    try:
        prefix = FACTORY_PREFIX if run.kind.startswith("factory:") else HARBOR_PREFIX
        argv = [*prefix, *run.cmd[1:]] if prefix else [resolve(run.cmd[0]), *run.cmd[1:]]
        run.proc = subprocess.Popen(argv, cwd=REPO, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    creationflags=flags)  # noqa: S603
    except OSError as exc:
        _finish(run, "error", message=str(exc))
        return
    run.status = "running"
    run.emit("log", line=f"{'repoforge' if run.kind.startswith('factory:') else 'harbor'} started (pid {run.proc.pid})")
    run.mark("building")
    log = (run.dir / "console.txt").open("wb")
    threading.Thread(target=_watch, args=(run,), daemon=True).start()
    assert run.proc.stdout is not None
    buf = b""
    while True:
        chunk = run.proc.stdout.read1(4096) if hasattr(run.proc.stdout, "read1") else run.proc.stdout.read(4096)
        if not chunk:
            break
        log.write(scrub(chunk.decode("utf-8", errors="replace")).encode("utf-8"))
        log.flush()
        buf += chunk
        *lines, buf = re.split(rb"[\r\n]+", buf)
        for ln in lines:
            t = scrub(ln.decode("utf-8", errors="replace")).rstrip()
            if t:
                run.emit("log", line=t[:500])
        if time.monotonic() - run.t0 > MAX_RUN_SECONDS:
            cancel_run(run, "time limit")
    log.close()
    run.exit = run.proc.wait()
    if (not run.cancelled and run.kind.startswith("factory:") and run.exit != 0 and run.row
            and made_view(run.row) is None):  # v1.9: a factory build that crashed is an error, not "done"
        _finish(run, "error", message=f"repoforge exited with code {run.exit} before a build record; see the output")
        return
    _finish(run, "cancelled" if run.cancelled else "done")


def _token(run: Run) -> str:
    """Harbor names a trial's containers ``<task name, cut>__<id>__env-main-1`` and ``...__verifier__trial-main-1``."""
    if run.kind.startswith("wrong:"):  # a wrong solution runs from a copy named ``task`` (``runs/ui/<run>/task``)
        return "task__"
    return package_api.package_dir(run.row).rsplit("/", 1)[-1].lower()[:24]


def _watch(run: Run) -> None:
    """Mark the phases from ``docker events`` of this run's own containers (observed: the env container is created when
    the image is built, the solve or log-collection command marks the agent step, the verifier container's
    creation marks the tests (Harbor's own verifier span starts there), and the copy of the verifier's logs out of it marks the reward)."""
    token = _token(run)
    try:
        ev = subprocess.Popen(["docker", "events", "--filter", "type=container", "--format",
                               "{{.ID}}|{{.Action}}|{{.Actor.Attributes.name}}"],
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace")
    except OSError:
        return
    run.events_proc = ev
    assert ev.stdout is not None
    for line in ev.stdout:
        parts = line.rstrip("\r\n").split("|", 2)
        if len(parts) != 3:
            continue
        cid, act, name = parts
        name = name.lower()
        if "__" not in name or not (name.startswith(token) if run.kind.startswith("wrong:") else token in name):
            continue
        run.containers.setdefault(cid[:12], {"id": cid[:12], "name": name})
        env, ver = "__env" in name, "__verifier" in name
        if env and act == "create":
            run.mark("starting")
        elif env and act.startswith("exec_start") and ("solve.sh" in act or "/logs/agent -type" in act):
            run.mark("agent")
        elif ver and act == "create":
            run.mark("tests")  # Harbor's own "verifier" span starts here: the verifier container, then /tests/test.sh
        elif ver and act == "archive-path" and "tests" in run.phase_marks:
            run.mark("reward")


def _finish(run: Run, status: str, message: str | None = None) -> None:
    run.status = status
    try:
        if run.kind.startswith("factory:"):  # v1.9 Stage 8: the factory's own build record, not one Harbor trial
            run.view = made_view(run.row) if status == "done" else None
        trial = None if run.kind.startswith("factory:") else run.trial_dir()
        if trial is not None and (trial / "result.json").is_file() and status in ("done",):
            f = run.files()
            if f is not None:
                run.view = build_view(run.row, run.kind, f, {"mode": "live", "run": run.id})
                run.view["label"] = "live run (real output)"
                run.view["live_marks"] = run.phase_marks
                run.view["command"] = " ".join(run.cmd)
                run.view["exit"] = run.exit
        (run.dir / "run.json").write_text(json.dumps({"run": run.id, "task": run.row["id"], "kind": run.kind,
                                                      "status": status, "exit": run.exit, "command": " ".join(run.cmd),
                                                      "phase_marks": run.phase_marks, "message": message,
                                                      "view": run.view}, indent=1), encoding="utf-8")
    finally:
        if run.events_proc is not None and run.events_proc.poll() is None:
            run.events_proc.terminate()
        LOCK.unlink(missing_ok=True)  # release the lock before the end event, so a page that sees "end" can start again
        run.emit("end", status=status, exit=run.exit, message=message)


def cancel_run(run: Run, why: str = "cancelled from the page") -> dict[str, Any]:
    """Stop the process this run started (and its children) and the containers seen for it; nothing else."""
    run.cancelled = True
    stopped: list[str] = []
    proc = run.proc
    if proc is not None and proc.poll() is None:
        if sys.platform == "win32":
            _run(["taskkill", "/PID", str(proc.pid), "/T", "/F"])
        else:
            proc.kill()
    token = _token(run)
    for c in docker_containers() or []:
        by_name = not run.kind.startswith("wrong:") and token in c["name"].lower() and "__" in c["name"]
        mine = c["id"][:12] in run.containers or by_name  # ``task__`` is too general to stop anything by name alone
        if mine:
            _run(["docker", "rm", "-f", c["id"]], timeout=60)
            stopped.append(c["id"])
    run.emit("log", line=f"cancel: {why}; stopped containers {stopped or 'none'}")
    return {"cancelled": True, "containers": stopped}


def cancel(body: dict[str, Any]) -> dict[str, Any]:
    run = RunStore.get(str(body.get("run", "")))
    if run is None or run.status not in ("starting", "running"):
        raise ValueError("no such running run")
    return cancel_run(run)


def result(q: dict[str, str]) -> dict[str, Any]:
    run = RunStore.get(q.get("run", ""))
    if run is None:
        p = RUNS / re.sub(r"[^0-9TZ]", "", q.get("run", "")) / "run.json"
        if p.is_file():
            return json.loads(p.read_text(encoding="utf-8")).get("view") or {"status": "no view"}
        raise FileNotFoundError("no such run")
    return {"status": run.status, "view": run.view, **run.info()}


def stream(run_id: str, start_n: int = 0):  # noqa: ANN201
    """Yield server-sent-event frames for a run until it ends."""
    run = RunStore.get(run_id)
    if run is None:
        raise FileNotFoundError("no such run")
    n = start_n
    while True:
        with run.cond:
            while n >= len(run.events) and run.status in ("starting", "running"):
                run.cond.wait(timeout=15)
                if n >= len(run.events):
                    yield b": keep-alive\n\n"
            batch = run.events[n:]
        for e in batch:
            n = e["n"] + 1
            yield f"id: {e['n']}\nevent: {e['type']}\ndata: {json.dumps(e)}\n\n".encode()
            if e["type"] == "end":
                return
        if not batch and run.status not in ("starting", "running"):
            return


def state(q: dict[str, str]) -> dict[str, Any]:  # noqa: ARG001
    a = RunStore.active()
    return {"busy": busy_reason(), "active": a.info() if a else None}


GET_ROUTES = {"runner/plan": lambda q, ctx: plan(q), "runner/replay": lambda q, ctx: replay(q),
              "runner/result": lambda q, ctx: result(q), "runner/state": lambda q, ctx: state(q)}
POST_ROUTES = {"runner/start": lambda body, ctx: start(body), "runner/cancel": lambda body, ctx: cancel(body)}
