"""Phase 5 Stage 3: a stricter oracle inside the advisor's loop.

Phase 4's oracle was the spec's interpreter-derived tests only. Twice it accepted a patch that the replay then rejected
(3d029e03: the commit's fail-to-pass test failed; bb7be1f6: the parent suite regressed). The gate runs, for a candidate
the spec's tests already pass, the repository's own tests that acceptance runs:

* **guard modules**: the existing test modules of the files the candidate changes (the adapter maps a source file to
  its test modules). A test that passes on the unchanged code must still pass;
* **fail-to-pass** (replay items): the commit's own tests that fail at the parent and pass at the commit, run from the
  commit's version of its changed test files. Each must pass.

It runs locally with the advisor's interpreter (pytest on a copy of the checkout's package and tests, with the
candidate's files overlaid), so it is a filter, not acceptance: the replay (Docker, the era's interpreter) and Harbor
still decide. The pristine baseline is run once per module set and cached.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Callable


class StrictGate:
    def __init__(self, checkout: Path, guard_modules: Callable[[list[str]], list[str]], *, f2p: list[str] | None = None,
                 overlay: dict[str, bytes] | None = None, timeout: int = 600) -> None:
        self.checkout = Path(checkout)
        self.guard_modules = guard_modules
        self.f2p = list(f2p or [])
        self.timeout = timeout
        self.root = Path(tempfile.mkdtemp(prefix="advisor-gate-"))
        src = self.checkout / "src" if (self.checkout / "src").is_dir() else self.checkout
        self.layout_src = (self.checkout / "src").is_dir()
        shutil.copytree(src, self.root / "src", ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".git", "tests",
                                                                             "docs"))
        if (self.checkout / "tests").is_dir():
            shutil.copytree(self.checkout / "tests", self.root / "tests",
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        for name in ("pyproject.toml", "setup.cfg", "tox.ini", "pytest.ini"):
            if (self.checkout / name).is_file():
                shutil.copyfile(self.checkout / name, self.root / name)
        for rel, data in (overlay or {}).items():  # the commit's changed test files (fail-to-pass)
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.root / rel).write_bytes(data)
        self._base: dict[tuple[str, ...], dict[str, bool]] = {}
        self.runs = 0
        self.log: list[dict[str, Any]] = []

    def _rel(self, path: str) -> Path:
        return self.root / "src" / (path[4:] if path.startswith("src/") else path)

    def _modules(self, paths: list[str]) -> tuple[str, ...]:
        mods = list(self.guard_modules(paths))
        mods += [t.split("::", 1)[0].replace(".", "/") + ".py" for t in self.f2p]
        return tuple(sorted(m for m in dict.fromkeys(mods) if (self.root / m).is_file()))

    def _run(self, mods: tuple[str, ...]) -> dict[str, bool]:
        self.runs += 1
        junit = self.root / f"gate-{self.runs}.xml"
        env = {**os.environ, "PYTHONPATH": str(self.root / "src"), "PYTHONDONTWRITEBYTECODE": "1"}
        try:
            # An older checkout's config turns warnings into errors; the advisor's newer pytest warns about the old
            # tests themselves while collecting (PytestRemovedIn10Warning), which would abort the whole run. That one
            # warning class is ignored, and a module that still fails to collect does not stop the others.
            proc = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--no-header",
                                   "-W", "ignore::pytest.PytestRemovedIn10Warning", "--continue-on-collection-errors",
                                   f"--junitxml={junit}", *mods], cwd=self.root, env=env, capture_output=True,
                                  timeout=self.timeout)
            self.last_tail = (proc.stdout + proc.stderr).decode("utf-8", "replace")[-1500:]
            out: dict[str, bool] = {}
            for tc in ET.parse(junit).getroot().iter("testcase"):
                key = f"{tc.get('classname', '')}::{tc.get('name', '')}"
                out[key] = not any(ch.tag in ("failure", "error") for ch in tc)
            return out
        except (subprocess.TimeoutExpired, FileNotFoundError, ET.ParseError):
            return {}
        finally:
            junit.unlink(missing_ok=True)

    def baseline(self, mods: tuple[str, ...]) -> dict[str, bool]:
        if mods not in self._base:
            self._base[mods] = self._run(mods)
        return self._base[mods]

    def __call__(self, files: dict[str, str]) -> tuple[bool, str]:
        mods = self._modules(sorted(files))
        if not mods:
            return True, "no guard modules for these files"
        base = self.baseline(mods)
        saved: dict[Path, bytes | None] = {}
        try:
            for path, text in files.items():
                t = self._rel(path)
                saved[t] = t.read_bytes() if t.is_file() else None
                t.write_text(text, encoding="utf-8", newline="\n")
            now = self._run(mods)
        finally:
            for t, data in saved.items():
                if data is None:
                    t.unlink(missing_ok=True)
                else:
                    t.write_bytes(data)
        if not now:
            why = "the guard run did not complete (timeout or no report)"
            self.log.append({"modules": list(mods), "ok": False, "why": why})
            return False, why
        broken = sorted(k for k, ok in base.items() if ok and not now.get(k, False))
        f2p_fail = [k for k in self.f2p if not now.get(_junit_key(k), False)]
        ok = not broken and not f2p_fail
        why = ("" if ok else (f"fail-to-pass still fails: {f2p_fail[:3]}" if f2p_fail else "") +
               (f"{'; ' if f2p_fail else ''}guard tests broken: {broken[:3]}" if broken else ""))
        self.log.append({"modules": list(mods), "baseline_passed": sum(base.values()), "passed": sum(now.values()),
                         "broken": broken[:20], "f2p_failing": f2p_fail, "ok": ok})
        return ok, why

    def close(self) -> None:
        shutil.rmtree(self.root, ignore_errors=True)


def _junit_key(node: str) -> str:
    """A replay node id (``tests.test_options::test_x``) as the junit key (``tests.test_options::test_x``); a pytest
    node id (``tests/test_options.py::test_x``) is converted."""
    mod, _, name = node.partition("::")
    if mod.endswith(".py"):
        mod = mod[:-3].replace("/", ".")
    return f"{mod}::{name}"
