"""Language adapters: a minimal study of a repository at a pin (public symbols with their parameters and first doc
line) and the documentation files it ships. One adapter per language; none knows any particular repository."""

from __future__ import annotations

import os
import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class Symbol:
    id: str  # file::qualname
    file: str
    qualname: str
    kind: str  # function, class, method, field, constant
    params: list[str] = field(default_factory=list)
    doc: str = ""


@dataclass
class Study:
    repo: str
    pin: str
    language: str
    symbols: list[Symbol]
    source_files: list[str]
    doc_files: list[str]

    def to_json(self) -> dict[str, Any]:
        return {"repo": self.repo, "pin": self.pin, "language": self.language,
                "symbols": [asdict(s) for s in sorted(self.symbols, key=lambda s: s.id)],
                "source_files": sorted(self.source_files), "doc_files": sorted(self.doc_files)}


# a partial clone would fetch a missing blob from its remote on demand: never (the study runs offline)
OFFLINE_ENV = {**os.environ, "GIT_NO_LAZY_FETCH": "1"}


def git_files(repo: Path, pin: str) -> list[str]:
    p = subprocess.run(["git", "-C", str(repo), "ls-tree", "-r", "--name-only", pin], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=OFFLINE_ENV)
    if p.returncode != 0:
        raise RuntimeError(p.stderr[-500:])
    return p.stdout.splitlines()


def git_show(repo: Path, pin: str, path: str) -> str | None:
    p = subprocess.run(["git", "-C", str(repo), "show", f"{pin}:{path}"], capture_output=True, env=OFFLINE_ENV)
    if p.returncode != 0:
        return None
    return p.stdout.decode("utf-8", "replace")


TEST_PARTS = ("test", "tests", "__tests__", "testing", "spec", "specs", "bench", "benches", "benchmark", "benchmarks",
              "examples", "example", "docs", "doc", "fuzz", "vendor", "third_party", "node_modules", "scripts", "tools")


def is_source(path: str, exts: tuple[str, ...]) -> bool:
    parts = path.lower().split("/")
    if any(p in TEST_PARTS for p in parts[:-1]):
        return False
    name = parts[-1]
    if any(name.endswith(x) for x in (".test.ts", ".spec.ts", ".test.js", ".spec.js", "_test.go", "_test.py",
                                       ".d.ts")) or name.startswith("test_"):
        return False
    return name.endswith(exts)


def is_doc(path: str) -> bool:
    low = path.lower()
    return low.endswith((".md", ".rst", ".mdx", ".txt", ".adoc")) and "node_modules" not in low


def study(repo: Path, pin: str, language: str, name: str, limit_paths: list[str] | None = None) -> Study:
    from repoforge.world.adapters import generic, python

    files = git_files(repo, pin)
    if limit_paths:
        files = [f for f in files if any(f == p.strip("/") or f.startswith(p.strip("/") + "/") for p in limit_paths)
                 or "/" not in f]
    mod = python if language == "python" else generic
    return mod.study(repo, pin, language, name, files)
