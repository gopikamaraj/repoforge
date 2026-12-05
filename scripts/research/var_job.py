"""One Docker job at a time: calibrate (``task build``) and validate (the Harbor matrix) each queued contract.

    python scripts/research/var_job.py <queue file> [--until HH:MM]

The queue file holds one contract folder per line; lines may be appended while the runner works. It ends when every
line is done and the queue holds the line ``end``, or at ``--until``. Before each job:

* containers this run did not start (names without ``research-var-``) that are running: wait up to 60 minutes;
* under 6 GB of free memory: remove this run's stopped containers and dangling images, then wait 5 minutes;
* under 20 GB of free disk: stop starting builds and record a blocker.

Every job and wait is a line of ``docs/research/variety/evidence/jobs.jsonl``. Harbor names its own containers after
the trial, so only RepoForge's containers, images and volumes carry the prefix (``REPOFORGE_DOCKER_PREFIX``).
"""

from __future__ import annotations

import ctypes
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PREFIX = "research-var-"
RF = ROOT / ".venv" / "Scripts" / "repoforge.exe"
LOG = ROOT / "docs" / "research" / "variety" / "evidence" / "jobs.jsonl"
BLOCKERS = ROOT / "docs" / "research" / "variety" / "BLOCKERS.md"
OUT = ROOT / "tasks" / "variety"
EVIDENCE = ROOT / "evidence" / "var"
DATA = ROOT / "repoforge-data"  # git-ignored and inside the checkout, so records hold relative paths


class _Memory(ctypes.Structure):
    _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong),
                ("available", ctypes.c_ulonglong), ("page_total", ctypes.c_ulonglong),
                ("page_available", ctypes.c_ulonglong), ("virtual_total", ctypes.c_ulonglong),
                ("virtual_available", ctypes.c_ulonglong), ("extended", ctypes.c_ulonglong)]


def free_memory_gb() -> float:
    m = _Memory()
    m.length = ctypes.sizeof(m)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return round(m.available / 2**30, 2)


def free_disk_gb() -> float:
    return round(shutil.disk_usage(ROOT).free / 2**30, 1)


def record(**row) -> None:  # noqa: ANN003
    row = {"time": datetime.now().astimezone().isoformat(timespec="seconds"), **row}
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(row) + "\n")
    print(json.dumps(row), flush=True)


def docker(*args: str) -> str:
    return subprocess.run(["docker", *args], capture_output=True, text=True, encoding="utf-8",
                          errors="replace").stdout


def foreign_containers() -> list[str]:
    """Running containers that are neither this run's (prefix) nor a Harbor trial of this runner (none is running
    between jobs)."""
    return [n for n in docker("ps", "--format", "{{.Names}}").split() if not n.startswith(PREFIX)]


def gate() -> bool:
    started = time.monotonic()
    while (others := foreign_containers()) and time.monotonic() - started < 3600:
        record(event="waiting for containers this run did not start", containers=others)
        time.sleep(300)
    if time.monotonic() - started > 1:
        record(event="waited for containers", seconds=round(time.monotonic() - started), still=foreign_containers())
    memory = free_memory_gb()
    if memory < 6:
        stopped = [n for n in docker("ps", "-a", "--filter", "status=exited", "--format", "{{.Names}}").split()
                   if n.startswith(PREFIX)]
        for name in stopped:
            docker("rm", name)
        record(event="under 6 GB free: removed own stopped containers, waiting 5 minutes", free_gb=memory,
               removed=stopped)
        time.sleep(300)
        record(event="memory after the wait", free_gb=free_memory_gb())
    disk = free_disk_gb()
    if disk < 20:
        record(event="blocked: under 20 GB of disk free", free_gb=disk)
        with BLOCKERS.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(f"- Disk: {disk} GB free at {datetime.now():%H:%M}; no further builds were started.\n")
        return False
    return True


def run(args: list[str], log: Path, timeout: float) -> int:
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "REPOFORGE_DOCKER_PREFIX": PREFIX,
           "REPOFORGE_DATA_DIR": str(DATA)}
    with log.open("wb") as fh:
        try:
            return subprocess.run(args, stdout=fh, stderr=subprocess.STDOUT, env=env, cwd=ROOT,
                                  timeout=timeout).returncode
        except subprocess.TimeoutExpired:
            return -1


def job(contract: str) -> None:
    logs = ROOT / "workspace" / "variety" / "logs" / "jobs"
    logs.mkdir(parents=True, exist_ok=True)
    key = Path(contract).name
    memory = free_memory_gb()
    started = time.monotonic()
    code = run([str(RF), "task", "build", contract, "--out", str(OUT)], logs / f"{key}-build.log", 3600)
    record(event="build", contract=contract, exit=code, seconds=round(time.monotonic() - started),
           free_gb_at_start=memory)
    if code != 0:
        return
    adapter = Path(contract).parts[1]
    package = OUT / f"{adapter}-{key}"
    started = time.monotonic()
    code = run([str(RF), "task", "validate", str(package), "--evidence-dir", str(EVIDENCE), "--json"],
               logs / f"{key}-validate.log", 7200)
    found = sorted((EVIDENCE / package.name).glob("*/validation.json"))
    report = json.loads(found[-1].read_text(encoding="utf-8")) if found else {}
    record(event="validate", contract=contract, package=package.relative_to(ROOT).as_posix(), exit=code,
           verdict=report.get("verdict"), reasons=(report.get("reasons") or [])[:8],
           validation=found[-1].relative_to(ROOT).as_posix() if found else None,
           seconds=round(time.monotonic() - started))


def main(argv: list[str]) -> int:
    queue = Path(argv[0])
    until = None
    if "--until" in argv:
        h, m = map(int, argv[argv.index("--until") + 1].split(":"))
        until = datetime.now().replace(hour=h, minute=m, second=0, microsecond=0)
        if until < datetime.now():
            until += timedelta(days=1)
    done: list[str] = []
    record(event="runner started", queue=queue.name, until=str(until))
    while until is None or datetime.now() < until:
        lines = [x.strip() for x in queue.read_text(encoding="utf-8-sig").splitlines() if x.strip()]
        todo = [x for x in lines if x != "end" and x not in done]
        if not todo:
            if "end" in lines:
                break
            time.sleep(30)
            continue
        if not gate():
            break
        job(todo[0])
        done.append(todo[0])
    record(event="runner finished", jobs=len(done))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
