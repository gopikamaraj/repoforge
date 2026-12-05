"""Phase 2 blind measurement driver (Stages 3, 6, 8).

Usage:
  python scripts/research/p2_measure.py <evidence-dir> <round> <spec.ir.yaml> [...]
    <round>: first | repair1 | repair2
Refuses to run with uncommitted changes under src/ (the catalogue, interpreter and bindings must be frozen). On the
first round it writes <evidence-dir>/FROZEN (code commit, UTC time, foreign containers); later rounds check that
HEAD's src/ is identical to the frozen commit's src/ (``git diff --quiet <frozen> HEAD -- src``).
Replay records go to <evidence-dir>/<round>/<sha8>.json, the log to <evidence-dir>/<round>.log.
"""

from __future__ import annotations

import datetime as dt
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def sh(*a: str) -> subprocess.CompletedProcess:
    return subprocess.run(list(a), cwd=ROOT, capture_output=True, text=True)


def main(argv: list[str]) -> int:
    ev, rnd, specs = Path(argv[0]), argv[1], argv[2:]
    if sh("git", "status", "--porcelain", "src").stdout.strip():
        print("uncommitted changes under src/: commit (freeze) first", file=sys.stderr)
        return 2
    ev.mkdir(parents=True, exist_ok=True)
    head = sh("git", "rev-parse", "HEAD").stdout.strip()
    frozen = ev / "FROZEN"
    foreign = [n for n in sh("docker", "ps", "--format", "{{.Names}}").stdout.split() if not n.startswith("research-")]
    if rnd == "first":
        frozen.write_text(f"frozen commit {head}\n{dt.datetime.now(dt.UTC).isoformat(timespec='seconds')}\n"
                          f"foreign containers at start: {foreign or 'none'}\n", encoding="utf-8", newline="\n")
    else:
        fz = frozen.read_text(encoding="utf-8").split()[2]
        if sh("git", "diff", "--quiet", fz, head, "--", "src").returncode != 0:
            print(f"src/ differs from the frozen commit {fz}: the catalogue is not frozen", file=sys.stderr)
            return 3
    log = ev / f"{rnd}.log"
    with log.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(f"round {rnd}; code commit {head}; foreign containers at start: {foreign or 'none'}\n")
        fh.flush()
        proc = subprocess.run([sys.executable, "scripts/research/replay.py", *specs, "--out", str(ev / rnd)],
                              cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT)
    print(log.read_text(encoding="utf-8")[-2500:])
    return proc.returncode


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
