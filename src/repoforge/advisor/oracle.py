"""The oracle for the advisor: the spec's interpreter-derived tests (every derived case and the differential rows, the
same module the replay runs), run with pytest against the target package with a candidate's files overlaid.

Each worker has a slot: one copy of the package, made once. A check writes the candidate's files into a free slot,
compiles them, runs the tests (stop at the first failure) and puts the slot's original files back. Checks run in
parallel threads (each is a subprocess).
"""

from __future__ import annotations

import os
import queue
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

_seq = __import__("itertools").count(1)


@dataclass
class Verdict:
    ok: bool
    tail: str
    seconds: float
    first_failure: str | None = None


class Oracle:
    def __init__(self, checkout: Path, tests_src: str, *, timeout: int = 30, slots: int = 10) -> None:
        self.checkout = Path(checkout)
        self.tests = tests_src
        self.timeout = timeout
        self.layout_src = (self.checkout / "src").is_dir()
        self.root = Path(tempfile.mkdtemp(prefix="advisor-oracle-"))
        src = self.checkout / "src" if self.layout_src else self.checkout
        self.slots: queue.Queue[Path] = queue.Queue()
        for i in range(slots):
            d = self.root / f"slot{i}"
            shutil.copytree(src, d / "src", ignore=shutil.ignore_patterns(
                ".git", "tests", "docs", "examples", "artwork", "__pycache__", "*.pyc"))
            (d / "pyproject.toml").write_text("[tool.pytest.ini_options]\n", encoding="utf-8")
            (d / "test_spec.py").write_text(self.tests, encoding="utf-8", newline="\n")
            self.slots.put(d)
        self.calls = 0

    def _rel(self, path: str) -> str:
        return path[4:] if path.startswith("src/") else path

    def failing(self, files: dict[str, str] | None = None) -> list[str]:
        """Every failing test of the module (no stop at the first)."""
        d = self.slots.get()
        try:
            for path, text in (files or {}).items():
                (d / "src" / self._rel(path)).write_text(text, encoding="utf-8", newline="\n")
            env = {**os.environ, "PYTHONPATH": str(d / "src"), "PYTHONDONTWRITEBYTECODE": "1"}
            proc = subprocess.run([sys.executable, "-m", "pytest", "-c", str(d / "pyproject.toml"), "--rootdir",
                                   str(d), "-p", "no:cacheprovider", "-q", "--no-header", "-rf",
                                   str(d / "test_spec.py")], capture_output=True, timeout=self.timeout, env=env, cwd=d)
            out = (proc.stdout + proc.stderr).decode("utf-8", "replace")
            return [ln.split("::", 1)[-1].split(" ")[0] for ln in out.splitlines() if ln.startswith("FAILED ")]
        finally:
            if files:
                src = self.checkout / "src" if self.layout_src else self.checkout
                for path in files:
                    shutil.copyfile(src / self._rel(path), d / "src" / self._rel(path))
            self.slots.put(d)

    def vector(self, files: dict[str, str]) -> dict[str, bool]:
        """Phase 5: every test's pass/fail with the candidate's files overlaid (the whole module, no ``-x``); every
        test fails when a file does not compile or the run times out. Keys are the tests' node ids."""
        import xml.etree.ElementTree as ET

        d = self.slots.get()
        saved: dict[Path, bytes | None] = {}
        junit = d / f"junit-{next(_seq)}.xml"
        try:
            broken = False
            for path, text in files.items():
                target = d / "src" / self._rel(path)
                saved[target] = target.read_bytes() if target.is_file() else None
                target.write_text(text, encoding="utf-8", newline="\n")
                try:
                    compile(text, str(target), "exec")
                except (SyntaxError, ValueError):
                    broken = True
            env = {**os.environ, "PYTHONPATH": str(d / "src"), "PYTHONDONTWRITEBYTECODE": "1"}
            try:
                if broken:
                    raise subprocess.TimeoutExpired("compile", 0)
                subprocess.run([sys.executable, "-m", "pytest", "-c", str(d / "pyproject.toml"), "--rootdir", str(d),
                                "-p", "no:cacheprovider", "-q", "--no-header", f"--junitxml={junit}",
                                str(d / "test_spec.py")], capture_output=True, timeout=self.timeout * 2, env=env, cwd=d)
                out: dict[str, bool] = {}
                for tc in ET.parse(junit).getroot().iter("testcase"):
                    name = tc.get("name", "")
                    out[name] = not any(ch.tag in ("failure", "error") for ch in tc)
                if not out:
                    raise subprocess.TimeoutExpired("collect", 0)
                self._names = sorted(out)
                return out
            except (subprocess.TimeoutExpired, FileNotFoundError, ET.ParseError):
                return {n: False for n in (getattr(self, "_names", None) or self._collect(d, env))}
        finally:
            junit.unlink(missing_ok=True)
            for target, data in saved.items():
                if data is None:
                    target.unlink(missing_ok=True)
                else:
                    target.write_bytes(data)
            self.slots.put(d)

    def _collect(self, d: Path, env: dict[str, str]) -> list[str]:
        """The module's test names (collection only, on the slot's current files)."""
        proc = subprocess.run([sys.executable, "-m", "pytest", "-c", str(d / "pyproject.toml"), "--rootdir", str(d),
                               "-p", "no:cacheprovider", "-q", "--collect-only", str(d / "test_spec.py")],
                              capture_output=True, timeout=self.timeout * 2, env=env, cwd=d)
        names = [ln.split("::", 1)[1] for ln in proc.stdout.decode("utf-8", "replace").splitlines() if "::" in ln]
        self._names = sorted(names)
        return self._names

    def check(self, files: dict[str, str]) -> Verdict:
        t0 = time.monotonic()
        self.calls += 1
        d = self.slots.get()
        saved: dict[Path, bytes | None] = {}
        try:
            for path, text in files.items():
                target = d / "src" / self._rel(path)
                saved[target] = target.read_bytes() if target.is_file() else None
                target.write_text(text, encoding="utf-8", newline="\n")
                try:  # in memory: writing a .pyc can be refused on Windows while a scanner holds the file
                    compile(text, str(target), "exec")
                except (SyntaxError, ValueError) as exc:
                    return Verdict(False, f"compile error: {str(exc)[-400:]}", time.monotonic() - t0, "compile")
            env = {**os.environ, "PYTHONPATH": str(d / "src"), "PYTHONDONTWRITEBYTECODE": "1"}
            proc = subprocess.run([sys.executable, "-m", "pytest", "-c", str(d / "pyproject.toml"), "--rootdir",
                                   str(d), "-p", "no:cacheprovider", "-q", "-x", "--no-header", "-rf",
                                   str(d / "test_spec.py")], capture_output=True, timeout=self.timeout, env=env, cwd=d)
            out = (proc.stdout + proc.stderr).decode("utf-8", "replace")
            first = None
            for ln in out.splitlines():
                if ln.startswith("FAILED "):
                    first = ln.split("::", 1)[-1].split(" ")[0]
                    break
            return Verdict(proc.returncode == 0, out[-1500:], time.monotonic() - t0, first)
        except subprocess.TimeoutExpired:
            return Verdict(False, "timeout", time.monotonic() - t0, "timeout")
        finally:
            for target, data in saved.items():
                if data is None:
                    target.unlink(missing_ok=True)
                else:
                    target.write_bytes(data)
            self.slots.put(d)

    def first_pass(self, items: list[Any], files_of: Callable[[Any], dict[str, str]], *, workers: int = 8,
                   batch: int = 16, on_result: Callable[[Any, Verdict], None] | None = None) -> tuple[Any, int]:
        """Check ``items`` in order, ``batch`` at a time in parallel; return (the first passing item in order, how
        many were checked). Every item of a batch is checked (the batch is the unit of parallelism)."""
        checked = 0
        workers = min(workers, self.slots.qsize() or 1)
        with ThreadPoolExecutor(workers) as pool:
            for i in range(0, len(items), batch):
                chunk = items[i:i + batch]
                res = list(pool.map(lambda it: self.check(files_of(it)), chunk))
                checked += len(chunk)
                hit = None
                for it, v in zip(chunk, res):
                    if on_result:
                        on_result(it, v)
                    if v.ok and hit is None:
                        hit = it
                if hit is not None:
                    return hit, checked
        return None, checked

    def close(self) -> None:
        shutil.rmtree(self.root, ignore_errors=True)
