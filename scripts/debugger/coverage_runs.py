"""Run one minimal input per pipeline through its real entry point (capture on), verify each session, tag it
``capture-evidence``, and print ``label=<sessions dir>:<sid>`` lines for ``coverage.py``.

Usage: python scripts/debugger/coverage_runs.py <work dir> [--docker] [label ...]

Sessions go to the repository's session store (``.repoforge/sessions``, git-ignored). Model calls are answered from
recorded runs through the gate in test mode; ``--docker`` adds the Docker pipelines (run them only when Docker is
free). The same inputs as tests/research/test_capture_pipelines.py.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from repoforge.stepper import maint, verify as V  # noqa: E402
from repoforge.stepper.entry import sessions_dir  # noqa: E402
from repoforge.stepper.store import list_sessions  # noqa: E402

PY = sys.executable
SESS = sessions_dir()
LF = ROOT.parent / "repoforge-localflow"
LF_RUN = LF / "drafts" / "20261126T132954Z-generate-079ead"


def run(args: list[str], env: dict[str, str] | None = None, timeout: int = 7200) -> str:
    before = {m["sid"] for m in list_sessions(SESS)}
    e = {**os.environ, "PYTHONIOENCODING": "utf-8", **(env or {})}
    e.pop("REPOFORGE_CAPTURE", None)
    e.pop("REPOFORGE_SESSIONS_DIR", None)
    p = subprocess.run([PY, *args], cwd=ROOT, env=e, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout)
    new = [m["sid"] for m in list_sessions(SESS) if m["sid"] not in before and m.get("kind") == "run"]
    if p.returncode != 0 or not new:
        raise RuntimeError(f"{args[:3]} exit {p.returncode}: {p.stdout[-800:]} {p.stderr[-1500:]}")
    return sorted(new)[-1]


def local_flow(work: Path) -> str:
    from repoforge.stepper.session import Session

    roots = work / "lf-contracts"
    if not roots.exists():
        shutil.copytree(LF / "workspace" / "measure-contracts", roots)
    earlier = []
    for a in sorted(LF_RUN.glob("a[0-9]*")):
        if a.name >= "a11":
            break
        tid = json.loads((a / "attempt.json").read_text(encoding="utf-8")).get("task_id")
        if tid:
            earlier.append(tid)
    app = {"root": SESS, "data_dir": ROOT / "repoforge-data", "trace_dir": None, "env_file": None}
    opts = {"gate_mode": "recorded", "recorded_attempt": {"run_dir": LF_RUN.as_posix(), "attempt": "a11"}, "seed": 5,
            "tuning": "all", "idea_candidates": 8, "extra_existing_ids": earlier,
            "clone": (LF / "workspace" / "click").as_posix(), "contract_roots": [roots.as_posix()],
            "examples_root": (LF / "drafts").as_posix()}
    brief = json.loads((LF_RUN / "a11" / "brief.json").read_text(encoding="utf-8"))
    s = Session.create(app, "localflow", {"kind": "trace", "brief": brief, "attempt_id": "a11"}, options=opts)
    s.start("breakpoint")
    s.wait(3600)
    return s.sid


def main(argv: list[str]) -> int:
    work = Path(argv[0]).resolve()
    work.mkdir(parents=True, exist_ok=True)
    docker = "--docker" in argv
    only = [a for a in argv[1:] if not a.startswith("--")]
    repo = work / "sample-repo"
    if not repo.exists():
        repo.mkdir()
        env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com", "GIT_COMMITTER_NAME": "t",
               "GIT_COMMITTER_EMAIL": "t@example.com", "GIT_AUTHOR_DATE": "2026-01-01T00:00:00+00:00",
               "GIT_COMMITTER_DATE": "2026-01-01T00:00:00+00:00"}
        (repo / "calc.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8", newline="\n")
        for c in (["init", "-q", "-b", "main"], ["add", "calc.py"], ["commit", "-qm", "one"]):
            subprocess.run(["git", *c], cwd=repo, env=env, check=True)
    jobs = {
        "phase0-report": lambda: run(["scripts/research/stage3_table.py"]),
        "step1-snapshot": lambda: run(["-m", "repoforge.cli", "--data-dir", str(work / "data"), "repo", "snapshot",
                                       "--path", str(repo)]),
        "planner": lambda: run(["-m", "repoforge.cli", "factory", "plan", "--adapter", "click", "--count", "3",
                                "--seed", "7", "--out", str(work / "plan.json")]),
        "study": lambda: run(["-m", "repoforge.cli", "repo", "study", "--clone", "workspace/click-full", "--adapter",
                              "click", "--out", str(work / "study.json")]),
        "variety": lambda: run(["-m", "repoforge.cli", "variation", "report", "--contracts", "contracts/click",
                                "--clone", "workspace/click-full", "--out", str(work / "variation.md")]),
        "phase0-synthesis": lambda: run(["scripts/research/synth_one.py", "specs/click/new-p1/env-presence.ir.yaml",
                                         str(work / "synth")]),
        "localflow-a11": lambda: local_flow(work),
    }
    if docker:
        jobs.update({
            "spec-compiled": lambda: run(["scripts/research/pipeline.py", "specs/click/new-p1/env-presence.ir.yaml",
                                          "--no-contract"], env={"RESEARCH_EVIDENCE_ROOT": str(work / "ev")}),
        })
    out = []
    for label, job in jobs.items():
        if only and label not in only:
            continue
        t0 = time.time()
        sid = job()
        maint.tag(sid, ["capture-evidence"], [], SESS)
        rep = V.verify({"root": SESS, "data_dir": ROOT / "repoforge-data", "trace_dir": None, "env_file": None}, sid,
                       docker="yes" if docker else "no")
        print(f"{label}={SESS.as_posix()}:{sid}  {rep['summary']}  {time.time() - t0:.0f}s", flush=True)
        out.append(f"{label}={SESS.as_posix()}:{sid}")
    (work / "coverage-args.txt").write_text("\n".join(out) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":  # a tool: it starts and verifies other sessions, so it is not one itself
    raise SystemExit(main(sys.argv[1:]))
