"""``factory run --validate quick``: the spec's own tests run with local pytest on the pinned checkout, not in Docker.

Used for the sanity run (pin fails, reference passes) and for each wrong solution. Only the answers are the same kind
as the Docker run's: per-test outcomes from a JUnit file. The package is still validated by Harbor (one nop and one
oracle run, official) before it is kept; the full matrix is ``--validate full`` (the default).
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from repoforge.adapters.click_bindings.dockerrun import RunResult, parse_junit


def run_tests(tests: dict[str, str], patch: str | None, *, checkout: Path, keep: Path | None = None,
              timeout: int = 600) -> RunResult:
    """Copy the pinned ``checkout``, apply ``patch`` (if any), run pytest on ``tests`` (name -> source) against it."""
    work = Path(tempfile.mkdtemp(prefix="quick-run-"))
    try:
        app = work / "app"
        shutil.copytree(checkout, app, ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc", ".pytest_cache"))
        (work / "tests").mkdir()
        for name, src in tests.items():
            (work / "tests" / name).write_text(src, encoding="utf-8", newline="\n")
        applied = True
        if patch is not None:
            (work / "patch.diff").write_text(patch, encoding="utf-8", newline="\n")
            done = subprocess.run(["git", "apply", "--whitespace=nowarn", str(work / "patch.diff")], cwd=app,
                                  capture_output=True, check=False)
            applied = done.returncode == 0
            if not applied:
                return RunResult(applied=False, outcomes={}, output=done.stderr.decode("utf-8", "replace"), returncode=90)
        env = {**os.environ, "PYTHONPATH": str(app / "src"), "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1",
               "PYTHONIOENCODING": "utf-8"}
        env.pop("REPOFORGE_CAPTURE", None)
        junit = work / "junit.xml"
        proc = subprocess.run([sys.executable, "-m", "pytest", "-c", str(app / "pyproject.toml"), "--rootdir", str(app),
                               "-p", "no:cacheprovider", "-q", "-rfE", f"--junitxml={junit}", str(work / "tests")],
                              cwd=app, env=env, capture_output=True, timeout=timeout, check=False)
        output = (proc.stdout + proc.stderr).decode("utf-8", "replace")
        if keep is not None:
            keep.mkdir(parents=True, exist_ok=True)
            if junit.is_file():
                shutil.copy(junit, keep / "junit.xml")
            (keep / "pytest-output.txt").write_text(output, encoding="utf-8", newline="\n")
        return RunResult(applied=applied, outcomes=parse_junit(junit), output=output, returncode=proc.returncode)
    finally:
        shutil.rmtree(work, ignore_errors=True)
