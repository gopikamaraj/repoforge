"""Capture Stage 5: one real run of each, capture on, then ``sessions verify`` (Docker steps re-run too).

Usage: python scripts/debugger/live_check.py <work dir> <env file> [spec|local|replay|phase3 ...]

1. spec:   spec-compiled max-uses: pipeline.py -> task build -> task validate (Harbor).
2. local:  factory generate --flow local, one attempt on a fresh grid cell (seed 23), model calls sent live.
3. replay: one commit replay (4271fe28, encodable in Phases 1-2).
4. phase3: one Phase 3 model-written reference (p3_repro: the model rung alone, twice) on a dev spec.

Everything a run writes goes to <work dir> (evidence, drafts, packages; the Phase 3 call log and records via
RESEARCH_P3_EVIDENCE / RESEARCH_P3_DRAFTS), except the spec-compiled contract, which pipeline.py writes to
contracts/research-ir/max-uses. That is not the committed copy's bytes: the committed contract predates later
pipeline changes (on 2026-11-27 the run's output equalled the pre-capture code's output byte for byte), so
check ``git status contracts`` afterwards and restore it with ``git checkout -- contracts/research-ir/max-uses``.
The env file is read only by the drafting settings loader. Sessions go to the repository's session store, tagged
``live-check``.
"""

from __future__ import annotations

import json
import os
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
APP = {"root": SESS, "data_dir": ROOT / "repoforge-data", "trace_dir": None, "env_file": None}


def say(log: Path, *a: object) -> None:
    m = time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a)
    print(m, flush=True)
    with log.open("a", encoding="utf-8") as fh:
        fh.write(m + "\n")


def run(log: Path, args: list[str], env: dict[str, str] | None = None) -> str:
    before = {m["sid"] for m in list_sessions(SESS)}
    e = {**os.environ, "PYTHONIOENCODING": "utf-8", **(env or {})}
    for k in ("REPOFORGE_CAPTURE", "REPOFORGE_SESSIONS_DIR", "REPOFORGE_GATE"):
        e.pop(k, None)
    t0 = time.time()
    p = subprocess.run([PY, *args], cwd=ROOT, env=e, capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    # only this command's own session: other tools may create sessions at the same time
    hint = "-script-" + Path(args[0]).stem + "-" if args[0].endswith(".py") else "-cli-" + "-".join(args[2:4]) + "-"
    new = sorted(m["sid"] for m in list_sessions(SESS) if m["sid"] not in before and m.get("kind") == "run"
                 and (hint in m["sid"] or "-localflow-" in m["sid"]))
    say(log, "  ran", " ".join(args[:4]), "exit", p.returncode, f"{time.time() - t0:.0f}s", "sessions", new)
    (log.parent / f"{new[-1] if new else 'none'}.console").write_text(p.stdout + "\n--- stderr\n" + p.stderr,
                                                                       encoding="utf-8")
    if not new:
        raise RuntimeError(p.stderr[-2000:])
    return new[-1]


def check(log: Path, label: str, sid: str) -> dict:
    maint.tag(sid, ["live-check"], [], SESS)
    t0 = time.time()
    rep = V.verify(APP, sid, docker="yes",
                   log=lambda r: say(log, f"    {r['checkpoint']} {r['kind']} captured={r['captured']} "
                                          f"rerun={r.get('rerunnable')} reproducible={r.get('reproducible')}"
                                          + (f" why={str(r.get('why'))[:200]}" if r.get("why") else "")))
    say(log, f"  verify {label} {sid}: {rep['summary']} ({time.time() - t0:.0f}s)")
    return rep


def main(argv: list[str]) -> int:
    work, env_file = Path(argv[0]).resolve(), Path(argv[1]).resolve()
    which = argv[2:] or ["spec", "local", "replay", "phase3"]
    work.mkdir(parents=True, exist_ok=True)
    log = work / "live-check.log"
    out: dict[str, list[str]] = {}
    if "spec" in which:
        say(log, "== 1. spec-compiled max-uses: pipeline -> task build -> task validate")
        s1 = run(log, ["scripts/research/pipeline.py", "specs/click/new/max-uses.ir.yaml"],
                 env={"RESEARCH_EVIDENCE_ROOT": str(work / "spec-ev")})
        s2 = run(log, ["-m", "repoforge.cli", "task", "build", "contracts/research-ir/max-uses", "--out",
                       str(work / "spec-pkg"), "--clone", "workspace/click-full"])
        s3 = run(log, ["-m", "repoforge.cli", "task", "validate", str(work / "spec-pkg" / "click-max-uses"),
                       "--evidence-dir", str(work / "spec-validation")])
        out["spec"] = [s1, s2, s3]
        for s in out["spec"]:
            check(log, "spec", s)
    if "local" in which:
        say(log, "== 2. local flow: one attempt on a fresh grid cell, live")
        s = run(log, ["-m", "repoforge.cli", "factory", "generate", "--flow", "local", "--clone", "workspace/click-full",
                      "--adapter", "click", "--count", "1", "--max-attempts", "1", "--seed", "23", "--tuning", "all",
                      "--out", str(work / "lf-tasks"), "--evidence-dir", str(work / "lf-validations"),
                      "--drafts", str(work / "lf-drafts"), "--report", str(work / "lf-report.md"),
                      "--progress", str(work / "lf-progress.md"), "--env-file", str(env_file)])
        out["local"] = [s]
        check(log, "local", s)
    if "replay" in which:
        say(log, "== 3. commit replay 4271fe28")
        s = run(log, ["scripts/research/replay.py", "specs/click/replay/4271fe28.ir.yaml", "--out",
                      str(work / "replay")])
        out["replay"] = [s]
        check(log, "replay", s)
    if "phase3" in which:
        say(log, "== 4. Phase 3 model-written reference (p3_repro, model rung alone, twice)")
        s = run(log, ["scripts/research/p3_repro.py", str(work / "p3-repro.json"),
                      "specs/click/replay/00393594.ir.yaml"],
                env={"RESEARCH_P3_EVIDENCE": str(work / "p3-ev"), "RESEARCH_P3_DRAFTS": str(work / "p3-drafts")})
        out["phase3"] = [s]
        check(log, "phase3", s)
    (work / "live-sessions.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":  # a tool: it starts and verifies other sessions
    raise SystemExit(main(sys.argv[1:]))
