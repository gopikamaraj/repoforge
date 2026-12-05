"""RQ6 feature inventory (Phase 0 Stage 8): for each public symbol cluster of a Python package at a pin, collect
evidence and apply explicit status rules.

A *cluster* is one public export of the package (``pkg.Name``) together with its public methods when it is a
class. Evidence per cluster (all offline):
  * exists       - the name is defined in the package source at the pin (AST);
  * reachable    - it is re-exported from the package's ``__init__``;
  * documented   - it has a docstring, and its name appears in the repository's docs/ tree;
  * covered      - branch-level coverage from running the repository's own test suite (coverage.py JSON):
                   executed lines / statements of the cluster's line spans;
  * stubs        - ``raise NotImplementedError`` / ``...``-only or ``pass``-only bodies / TODO|FIXME|XXX markers;
  * mentions     - occurrences of the name in the changelog and in remote branch names.

Status rules (explicit, in order):
  1. absent       - not exists;
  2. partial      - exists but stub markers are present, or 0 < coverage < 0.5;
  3. untested     - exists and coverage == 0;
  4. implemented  - exists, reachable, coverage >= 0.5, no stubs.
"""

from __future__ import annotations

import ast
import json
import re
import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

STUB = re.compile(r"\b(TODO|FIXME|XXX)\b")


@dataclass
class Cluster:
    name: str
    module: str
    kind: str
    spans: list[tuple[int, int]] = field(default_factory=list)
    exists: bool = True
    reachable: bool = True
    docstring: bool = False
    in_docs: bool = False
    statements: int = 0
    executed: int = 0
    branches: int = 0
    branches_hit: int = 0
    stubs: list[str] = field(default_factory=list)
    changelog_mentions: int = 0
    branch_mentions: list[str] = field(default_factory=list)
    status: str = ""

    @property
    def coverage(self) -> float:
        return self.executed / self.statements if self.statements else 0.0


def _exports(init: Path) -> dict[str, str]:
    """name -> submodule for ``from .sub import Name as Name`` lines."""
    out: dict[str, str] = {}
    for node in ast.parse(init.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.ImportFrom) and node.level == 1 and node.module:
            for a in node.names:
                out[a.asname or a.name] = node.module
    return out


def _stubs(fn: ast.AST, lines: list[str]) -> list[str]:
    found = []
    for node in ast.walk(fn):
        if isinstance(node, ast.Raise) and isinstance(node.exc, (ast.Name, ast.Call)):
            target = node.exc.func if isinstance(node.exc, ast.Call) else node.exc
            if isinstance(target, ast.Name) and target.id == "NotImplementedError":
                found.append(f"raise NotImplementedError at line {node.lineno}")
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            body = [b for b in node.body if not (isinstance(b, ast.Expr) and isinstance(b.value, ast.Constant)
                                                 and isinstance(b.value.value, str))]
            if len(body) == 1 and (isinstance(body[0], ast.Pass) or (isinstance(body[0], ast.Expr) and isinstance(
                    body[0].value, ast.Constant) and body[0].value.value is Ellipsis)):
                if not any(isinstance(d, ast.Name) and d.id in ("overload", "abstractmethod") or
                           isinstance(d, ast.Attribute) and d.attr in ("overload", "abstractmethod")
                           for d in node.decorator_list):
                    found.append(f"empty body {node.name} at line {node.lineno}")
    start, end = getattr(fn, "lineno", 1), getattr(fn, "end_lineno", 1)
    for i in range(start - 1, end):
        if STUB.search(lines[i]):
            found.append(f"marker at line {i + 1}")
    return found


def collect(repo: Path, package: str, coverage_json: Path | None, source_root: str = "src") -> list[Cluster]:
    pkg = repo / source_root / package
    exports = _exports(pkg / "__init__.py")
    docs = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in (repo / "docs").rglob("*")
                     if p.is_file() and p.suffix in (".md", ".rst"))
    changelog = next((p.read_text(encoding="utf-8", errors="replace") for p in (repo / "CHANGES.md", repo / "CHANGES.rst")
                      if p.is_file()), "")
    branches = subprocess.run(["git", "-C", str(repo), "branch", "-r", "--format=%(refname:short)"],
                              capture_output=True, text=True).stdout.split()
    cov: dict[str, Any] = json.loads(coverage_json.read_text(encoding="utf-8"))["files"] if coverage_json else {}
    out: list[Cluster] = []
    for name, sub in sorted(exports.items()):
        path = pkg / f"{sub}.py"
        if not path.is_file():
            out.append(Cluster(name=name, module=sub, kind="?", exists=False))
            continue
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        # the last definition wins: earlier ones are @t.overload stubs
        node = next((n for n in reversed(ast.parse(text).body) if isinstance(n, (ast.ClassDef, ast.FunctionDef))
                     and n.name == name), None)
        if node is None:  # constants and aliases (e.g. STRING = StringParamType())
            assign = next((n for n in ast.parse(text).body if (isinstance(n, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == name for t in n.targets)) or (isinstance(n, ast.AnnAssign)
                and isinstance(n.target, ast.Name) and n.target.id == name)), None)
            c = Cluster(name=name, module=sub, kind="constant", exists=assign is not None)
            if assign is not None:
                c.spans = [(assign.lineno, assign.end_lineno or assign.lineno)]
        else:
            c = Cluster(name=name, module=sub, kind="class" if isinstance(node, ast.ClassDef) else "function",
                        spans=[(node.lineno, node.end_lineno or node.lineno)], docstring=ast.get_docstring(node) is not None)
            c.stubs = _stubs(node, lines)
        c.in_docs = re.search(rf"\b{re.escape(name)}\b", docs) is not None
        c.changelog_mentions = len(re.findall(rf"\b{re.escape(name)}\b", changelog))
        c.branch_mentions = [b for b in branches if name.lower() in b.lower()]
        key = next((k for k in cov if k.replace("\\", "/").endswith(f"{package}/{sub}.py")), None)
        if key is not None and c.spans:
            f = cov[key]
            executed = set(f["executed_lines"])
            missing = set(f["missing_lines"])
            for a, b in c.spans:
                stmts = [ln for ln in range(a, b + 1) if ln in executed or ln in missing]
                c.statements += len(stmts)
                c.executed += sum(1 for ln in stmts if ln in executed)
            for src, _dst in f.get("executed_branches", []):
                if any(a <= src <= b for a, b in c.spans):
                    c.branches += 1
                    c.branches_hit += 1
            for src, _dst in f.get("missing_branches", []):
                if any(a <= src <= b for a, b in c.spans):
                    c.branches += 1
        c.status = status(c)
        out.append(c)
    return out


def status(c: Cluster) -> str:
    if not c.exists:
        return "absent"
    if c.stubs or 0 < c.coverage < 0.5:
        return "partial"
    if c.coverage == 0:
        return "untested"
    if c.reachable and c.coverage >= 0.5:
        return "implemented"
    return "partial"


def to_json(clusters: list[Cluster]) -> list[dict[str, Any]]:
    return [{**asdict(c), "coverage": round(c.coverage, 3)} for c in clusters]
