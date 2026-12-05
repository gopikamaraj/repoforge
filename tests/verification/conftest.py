"""Fixtures for tests that run real containers. Skipped when Docker or the test image is unavailable."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from repoforge.repository.service import SnapshotService
from repoforge.verification.engine import VerificationEngine
from repoforge.verification.models import VerificationProfile, VerificationRequest

IMAGE = os.environ.get("REPOFORGE_TEST_IMAGE", "repoforge-local/py:host")

REFERENCE = """diff --git a/calculator.py b/calculator.py
--- a/calculator.py
+++ b/calculator.py
@@ -1,2 +1,6 @@
 def add(a, b):
     return a + b
+
+
+def multiply(a, b):
+    return a * b
"""
INCORRECT = REFERENCE.replace("return a * b", "return a + b")
FEATURE_TESTS = """from calculator import multiply


def test_multiply():
    assert multiply(3, 4) == 12


def test_multiply_by_zero():
    assert multiply(3, 0) == 0


def test_negative_values():
    assert multiply(-3, 4) == -12
"""


def unified(path: str, old: str, new: str) -> str:
    """A valid git-style unified diff, generated rather than hand-written."""
    import difflib
    body = "".join(difflib.unified_diff(old.splitlines(True), new.splitlines(True), f"a/{path}", f"b/{path}"))
    return f"diff --git a/{path} b/{path}\n{body}"


CALC = "def add(a, b):\n    return a + b\n"


def calc_with(multiply_body: str, header: str = "") -> str:
    return f"{header}{CALC}\n\ndef multiply(a, b):\n{multiply_body}"


def calc_patch(multiply_body: str, header: str = "", add_body: str = "    return a + b\n") -> str:
    new = calc_with(multiply_body, header).replace("def add(a, b):\n    return a + b\n", f"def add(a, b):\n{add_body}", 1)
    return unified("calculator.py", CALC, new)


def docker_ready() -> bool:
    try:
        return subprocess.run(["docker", "image", "inspect", IMAGE], capture_output=True, timeout=20).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def pytest_collection_modifyitems(config, items):
    if docker_ready():
        return
    skip = pytest.mark.skip(reason=f"Docker daemon or image {IMAGE!r} unavailable (see scripts/build_test_image.sh)")
    for item in items:
        if "docker" in item.keywords:
            item.add_marker(skip)


class Lab:
    """A real Git repository, a snapshot of it, a feature-test bundle and an engine, in a temp directory."""

    def __init__(self, tmp: Path, make_repo) -> None:
        self.tmp = tmp
        self.repo = make_repo("calc")
        self.repo.write("calculator.py", "def add(a, b):\n    return a + b\n")
        self.repo.write("tests/test_calculator.py", "from calculator import add\n\n\ndef test_add():\n    assert add(2, 3) == 5\n\n\ndef test_add_negative():\n    assert add(-2, 3) == 1\n")
        self.repo.commit("initial")
        self.data = tmp / "data"
        self.bundle = tmp / "bundle"
        self.bundle.mkdir()
        (self.bundle / "test_multiply.py").write_text(FEATURE_TESTS)
        self.engine = VerificationEngine(self.data)
        self.snapshot_id = SnapshotService(self.data).create(self.repo.root, image=IMAGE).snapshot.snapshot_id

    def patch(self, name: str, text: str) -> Path:
        path = self.tmp / f"{name}.diff"
        path.write_text(text)
        return path

    def request(self, patch: str | None = None, bundle: bool = True, **profile) -> VerificationRequest:
        defaults = {"image": IMAGE, "timeout_seconds": 60, "repeats": 2}
        return VerificationRequest(
            snapshot_id=self.snapshot_id, repo_path=str(self.repo.root),
            bundle_path=str(self.bundle) if bundle else None, patch_path=patch,
            profile=VerificationProfile(**{**defaults, **profile}),
        )


@pytest.fixture
def lab(tmp_path, make_repo) -> Lab:
    return Lab(tmp_path, make_repo)
