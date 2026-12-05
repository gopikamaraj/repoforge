"""Stage 8: run click's own test suite at the pin under coverage (branch) and write a JSON report.

Runs locally (Windows, this venv's pytest) against workspace/click-pin/src via PYTHONPATH.
Writes docs/research/phase0/evidence/08/{coverage.json, pytest-coverage.txt}.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PIN = ROOT / "workspace" / "click-pin"
OUT = ROOT / "docs" / "research" / "phase0" / "evidence" / "08"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "PYTHONPATH": str(PIN / "src"), "COVERAGE_FILE": str(OUT / ".coverage")}
    run = subprocess.run([sys.executable, "-m", "coverage", "run", "--branch", f"--source={PIN / 'src' / 'click'}",
                          "-m", "pytest", "-c", str(PIN / "pyproject.toml"), "--rootdir", str(PIN), "-q",
                          "-p", "no:cacheprovider", "-o", "addopts=", "-m", "not stress",
                          # needs click's installed metadata (importlib.metadata), absent in a PYTHONPATH run
                          "--ignore", str(PIN / "tests" / "test_deprecations.py"), str(PIN / "tests")], capture_output=True, env=env, cwd=PIN)
    text = (run.stdout + run.stderr).decode("utf-8", "replace")
    (OUT / "pytest-coverage.txt").write_text(f"exit {run.returncode}\n" + text[-6000:], encoding="utf-8", newline="\n")
    rep = subprocess.run([sys.executable, "-m", "coverage", "json", "-o", str(OUT / "coverage.json")],
                         capture_output=True, env=env, cwd=PIN)
    print("pytest exit", run.returncode, text.strip().splitlines()[-1] if text.strip() else "")
    print("json", rep.returncode, (rep.stdout + rep.stderr).decode()[-300:])
    (OUT / ".coverage").unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
