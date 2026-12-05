"""Run a test module against click at the pin (optionally patched) in Docker, and read per-test outcomes.

Image: ``research-click-env:8.5.1``, built from the click adapter's agent Dockerfile
(``tasks/factory/click-conflicts-with/environment``): click at the pin in /app plus its locked test deps.
pytest runs with click's own config (``-c /app/pyproject.toml``), like the verifier, so
``filterwarnings = error`` applies. Containers are named ``research-<uuid>``; network is off.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import uuid
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

IMAGE = "research-click-env:8.5.1"


@dataclass
class RunResult:
    applied: bool
    outcomes: dict[str, str]  # junit test name -> passed | failed | error | skipped
    output: str
    returncode: int

    def counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for v in self.outcomes.values():
            out[v] = out.get(v, 0) + 1
        return out


def parse_junit(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not path.is_file():
        return out
    for tc in ET.parse(path).getroot().iter("testcase"):
        status = "passed"
        for child in tc:
            if child.tag in ("failure", "error", "skipped"):
                status = {"failure": "failed"}.get(child.tag, child.tag)
        out[tc.get("name", "")] = status
    return out


def run_tests(tests: dict[str, str], patch: str | None, *, image: str = IMAGE, timeout: int = 900,
              keep: Path | None = None) -> RunResult:
    """Apply ``patch`` (if any) to /app and run pytest on the given test modules (name -> source)."""
    work = Path(tempfile.mkdtemp(prefix="research-run-"))
    try:
        (work / "tests").mkdir()
        (work / "out").mkdir()
        for name, src in tests.items():
            (work / "tests" / name).write_text(src, encoding="utf-8", newline="\n")
        apply = "true"
        if patch is not None:
            (work / "patch.diff").write_text(patch, encoding="utf-8", newline="\n")
            apply = "git apply /work/patch.diff || { echo PATCH-DID-NOT-APPLY; exit 90; }"
        script = (f"cd /app && {apply} && cd /app && python -m pytest -c /app/pyproject.toml --rootdir /app "
                  "-p no:cacheprovider -q -rfE --junitxml=/work/out/junit.xml /work/tests/")
        name = f"{os.environ.get('REPOFORGE_DOCKER_PREFIX') or 'research-'}{uuid.uuid4().hex[:10]}"
        proc = subprocess.run(
            ["docker", "run", "--rm", "--name", name, "--network", "none", "-v", f"{work.resolve()}:/work",
             image, "sh", "-c", script],
            capture_output=True, timeout=timeout,
        )
        output = (proc.stdout + proc.stderr).decode("utf-8", "replace")
        outcomes = parse_junit(work / "out" / "junit.xml")
        from repoforge.stepper import capture  # per-test results and the JUnit file (no-op outside a capture)

        capture.file(work / "out" / "junit.xml", "junit")
        capture.tests(outcomes, source="junit", patch_applied=proc.returncode != 90, image=image)
        if keep is not None:
            keep.mkdir(parents=True, exist_ok=True)
            if (work / "out" / "junit.xml").is_file():
                shutil.copy(work / "out" / "junit.xml", keep / "junit.xml")
            (keep / "pytest-output.txt").write_text(output, encoding="utf-8", newline="\n")
        return RunResult(applied=proc.returncode != 90, outcomes=outcomes, output=output, returncode=proc.returncode)
    finally:
        shutil.rmtree(work, ignore_errors=True)
