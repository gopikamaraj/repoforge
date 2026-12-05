"""Candidate sites, positions, edit templates and fills, listed by code (no model), each with a stable id.

Repo-agnostic: the repository adapter (``adapters/<repo>_bindings/advisor.py``) supplies the package files, the entry symbols a
spec reaches (by IR op family and API item) and the spec's terms. From those this module builds:

* **an index** of the package at the target SHA: every function and method (qualname, file, lines, source), class
  bases, and a call graph from the AST (``self.m()`` through the class hierarchy and ``super()``, ``f()`` to module
  functions, ``x.m()`` by method name when few classes define ``m``);
* **sites**: functions reachable from the entry symbols (breadth-first over calls and overrides, bounded depth), ranked
  by call-graph distance, then by overlap with the spec's terms. A site is ``(path, qualname)``; class bodies are sites
  too (attributes, new methods);
* **positions** inside a site: the statement positions an edit can go to (start or end of body, before each return,
  before and after loops, after ``super().__init__``, an ``if``'s condition, a statement with a literal);
* stable ids: ``s-`` + 8 hex of sha1(path::qualname), ``p-`` + 8 hex of sha1(path::qualname::kind::line).

Templates and fills (what to write at a position) are in ``templates.py``.
"""

from __future__ import annotations

import ast
import hashlib
import re
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path


def sid(path: str, qualname: str) -> str:
    return "s-" + hashlib.sha1(f"{path}::{qualname}".encode()).hexdigest()[:8]


def pid(path: str, qualname: str, kind: str, line: int) -> str:
    return "p-" + hashlib.sha1(f"{path}::{qualname}::{kind}::{line}".encode()).hexdigest()[:8]


@dataclass
class Func:
    path: str
    qualname: str
    cls: str | None
    name: str
    node: ast.AST
    start: int
    end: int
    source: str
    calls: set[str] = field(default_factory=set)  # resolved callee qualnames (path::qualname)
    kind: str = "def"  # def | class

    @property
    def key(self) -> str:
        return f"{self.path}::{self.qualname}"


@dataclass
class Site:
    id: str
    path: str
    qualname: str
    kind: str  # def | class
    line: int
    distance: int
    score: float
    snippet: str
    why: str

    @property
    def key(self) -> str:
        return f"{self.path}::{self.qualname}"


@dataclass
class Position:
    id: str
    site: str
    kind: str
    line: int
    snippet: str
    indent: int
    detail: dict = field(default_factory=dict)


class Index:
    """Functions, classes and the call graph of a package. Classes are keyed ``path::Name`` (two modules may define
    classes with the same name, such as a core class and a parser class)."""

    def __init__(self, files: dict[str, str]) -> None:
        self.files = files
        self.funcs: dict[str, Func] = {}
        self.classes: dict[str, list[str]] = {}  # class key (path::Name) -> base class keys
        self.class_names: dict[str, list[str]] = {}  # Name -> class keys
        self.by_name: dict[str, list[str]] = {}  # method/function name -> keys
        self.module_funcs: dict[str, dict[str, str]] = {}  # path -> name -> key
        self.lines: dict[str, list[str]] = {p: s.splitlines() for p, s in files.items()}
        raw_bases: dict[str, list[str]] = {}
        for path, src in files.items():
            try:
                tree = ast.parse(src)
            except SyntaxError:
                continue
            self._collect(path, tree, src, raw_bases)
        for ck, names in raw_bases.items():
            path = ck.split("::", 1)[0]
            out = []
            for n in names:
                same = f"{path}::{n}"
                out += [same] if same in raw_bases else self.class_names.get(n, [])[:1]
            self.classes[ck] = out
        for f in self.funcs.values():
            f.calls = self._calls(f)

    def _collect(self, path: str, tree: ast.Module, src: str, raw_bases: dict[str, list[str]]) -> None:
        lines = src.splitlines()

        def add(node: ast.AST, qual: str, cls: str | None, kind: str) -> None:
            start = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])
            end = node.end_lineno or node.lineno
            f = Func(path, qual, cls, getattr(node, "name", qual), node, start, end,
                     "\n".join(lines[start - 1:end]), kind=kind)
            self.funcs[f.key] = f
            self.by_name.setdefault(f.name, []).append(f.key)

        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                add(node, node.name, None, "def")
                self.module_funcs.setdefault(path, {})[node.name] = f"{path}::{node.name}"
            elif isinstance(node, ast.ClassDef):
                bases = [b.id if isinstance(b, ast.Name) else b.attr if isinstance(b, ast.Attribute) else ""
                         for b in node.bases]
                ck = f"{path}::{node.name}"
                raw_bases[ck] = [b for b in bases if b]
                self.class_names.setdefault(node.name, []).append(ck)
                add(node, node.name, ck, "class")
                for ch in node.body:
                    if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        add(ch, f"{node.name}.{ch.name}", ck, "def")

    # class hierarchy (class keys)
    def mro(self, ck: str) -> list[str]:
        out, todo = [], [ck]
        while todo:
            c = todo.pop(0)
            if c in out or c not in self.classes:
                continue
            out.append(c)
            todo += self.classes[c]
        return out

    def subclasses(self, ck: str) -> list[str]:
        return [c for c in self.classes if c != ck and ck in self.mro(c)]

    @staticmethod
    def member(ck: str, name: str) -> str:
        path, cname = ck.split("::", 1)
        return f"{path}::{cname}.{name}"

    def method(self, ck: str, name: str) -> str | None:
        """The key of ``ck.name`` as resolved through the MRO (the defining class)."""
        for c in self.mro(ck):
            k = self.member(c, name)
            if k in self.funcs:
                return k
        return None

    def overrides(self, key: str) -> list[str]:
        """The same method in base classes and subclasses (a change may belong to either)."""
        f = self.funcs.get(key)
        if f is None or f.cls is None or f.kind != "def":
            return []
        out = []
        for c in self.mro(f.cls)[1:] + self.subclasses(f.cls):
            k = self.member(c, f.name)
            if k in self.funcs:
                out.append(k)
        return out

    def _calls(self, f: Func) -> set[str]:
        out: set[str] = set()
        if f.kind != "def":
            return out
        for n in ast.walk(f.node):
            if not isinstance(n, ast.Call):
                continue
            fn = n.func
            if isinstance(fn, ast.Attribute):
                recv = fn.value
                if isinstance(recv, ast.Name) and recv.id in ("self", "cls") and f.cls:
                    k = self.method(f.cls, fn.attr)
                    if k:
                        out.add(k)
                    for sc in self.subclasses(f.cls):  # dynamic dispatch: an override may run instead
                        k2 = self.member(sc, fn.attr)
                        if k2 in self.funcs:
                            out.add(k2)
                elif isinstance(recv, ast.Call) and isinstance(recv.func, ast.Name) and recv.func.id == "super" \
                        and f.cls:
                    for c in self.mro(f.cls)[1:]:
                        k = self.member(c, fn.attr)
                        if k in self.funcs:
                            out.add(k)
                            break
                else:
                    keys = [k for k in self.by_name.get(fn.attr, []) if self.funcs[k].kind == "def"]
                    if 0 < len(keys) <= 4:  # an unknown receiver: every method of that name, when few define it
                        out.update(keys)
            elif isinstance(fn, ast.Name):
                k = self.module_funcs.get(f.path, {}).get(fn.id)
                if k:
                    out.add(k)
                elif fn.id in self.class_names:  # constructing a class runs its __init__
                    for ck in self.class_names[fn.id][:2]:
                        k = self.method(ck, "__init__")
                        if k:
                            out.add(k)
                else:
                    keys = [k for k in self.by_name.get(fn.id, []) if self.funcs[k].cls is None]
                    if len(keys) == 1:  # an imported module-level function
                        out.update(keys)
        out.discard(f.key)
        return out

    def resolve(self, symbol: str) -> list[str]:
        """Keys for an entry symbol, in every module that defines it: ``Class.method`` (through the MRO, plus its
        overrides in subclasses), ``Class`` (its class body and ``__init__``), or a module-level function name."""
        out: list[str] = []
        if "." in symbol:
            cname, name = symbol.split(".", 1)
            for ck in self.class_names.get(cname, []):
                k = self.method(ck, name)
                if k:
                    out += [k] + [o for o in self.overrides(k) if self.funcs[o].cls in [ck] + self.subclasses(ck)]
            return list(dict.fromkeys(out))
        if symbol in self.class_names:
            for ck in self.class_names[symbol]:
                out.append(ck)
                k = self.method(ck, "__init__")
                if k:
                    out.append(k)
            return list(dict.fromkeys(out))
        return [k for k in self.by_name.get(symbol, []) if self.funcs[k].cls is None]


WORD = re.compile(r"[A-Za-z][a-z]+|[A-Z]+(?![a-z])")


def words(text: str) -> set[str]:
    return {w.lower() for w in WORD.findall(text) if len(w) > 2}


def list_sites(index: Index, entries: list[str], terms: set[str], *, depth: int = 3, limit: int = 50,
               always: list[str] | None = None) -> list[Site]:
    """Sites reachable from the entry symbols, ranked (distance, then term overlap), at most ``limit``.

    ``always``: symbols kept regardless of rank (the adapter's direct anchors for the op family)."""
    dist: dict[str, int] = {}
    why: dict[str, str] = {}
    q: deque[str] = deque()
    for e in entries:
        for k in index.resolve(e):
            if k not in dist:
                dist[k], why[k] = 0, f"entry {e}"
                q.append(k)
    while q:
        k = q.popleft()
        d = dist[k]
        if d >= depth:
            continue
        f = index.funcs[k]
        nxt = list(f.calls) + index.overrides(k)
        if f.kind == "def" and f.cls and f.cls in index.funcs:  # the class body holds the attributes a method reads
            nxt.append(f.cls)
        for n in nxt:
            if n not in dist:
                dist[n], why[n] = d + 1, f"{'calls' if n in f.calls else 'related to'} from {f.qualname}"
                q.append(n)
    keep = set()
    for e in always or []:
        keep.update(index.resolve(e))
    scored = []
    for k, d in dist.items():
        f = index.funcs[k]
        overlap = len(terms & words(f.source)) / (1 + len(terms)) if terms else 0.0
        name_hit = len(terms & words(f.qualname))
        score = d - 1.5 * overlap - 0.5 * name_hit
        scored.append((k in keep, score, f.qualname, k))
    scored.sort(key=lambda t: (not t[0], t[1], t[2]))
    out = []
    for _, score, _, k in scored[:max(limit, len(keep))]:
        f = index.funcs[k]
        first = next((ln.strip() for ln in f.source.splitlines() if ln.strip()
                      and not ln.strip().startswith("@")), "")
        out.append(Site(sid(f.path, f.qualname), f.path, f.qualname, f.kind, f.start, dist[k], round(score, 3),
                        first[:120], why[k]))
    return out


def positions(index: Index, site: Site) -> list[Position]:
    """Statement positions inside a site where an edit can go (insertions) or apply (conditions, literals)."""
    f = index.funcs[site.key]
    lines = index.lines[f.path]
    out: list[Position] = []

    def add(kind: str, line: int, indent: int, **detail) -> None:
        text = lines[line - 1].strip() if 0 < line <= len(lines) else ""
        out.append(Position(pid(f.path, f.qualname, kind, line), site.id, kind, line, text[:120], indent, detail))

    if f.kind == "class":
        body = [n for n in f.node.body]
        last = body[-1]
        add("class-end", (last.end_lineno or last.lineno) + 1, body[0].col_offset)
        for n in body:
            if isinstance(n, (ast.Assign, ast.AnnAssign)):
                add("class-attr", n.lineno, n.col_offset)
        return out
    body = list(f.node.body)
    doc = None  # the docstring is documentation, never a position: code inserted "before" it would sit above it
    if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant):
        doc = body[0] if isinstance(body[0].value.value, str) else None
        body = body[1:] or body
    ind = body[0].col_offset if body else 8
    add("body-start", body[0].lineno if body[0] is not doc else (doc.end_lineno or doc.lineno) + 1, ind)
    last = f.node.body[-1]
    if not isinstance(last, ast.Return):
        add("body-end", (last.end_lineno or last.lineno) + 1, ind)
    for n in ast.walk(f.node):
        if n is f.node or n is doc:
            continue
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            continue
        if isinstance(n, ast.Return):
            add("before-return", n.lineno, n.col_offset, value=ast.unparse(n.value) if n.value else None)
        elif isinstance(n, (ast.For, ast.While)):
            add("before-loop", n.lineno, n.col_offset)
            add("after-loop", (n.end_lineno or n.lineno) + 1, n.col_offset)
        elif isinstance(n, ast.If):
            add("if-condition", n.lineno, n.col_offset, test=ast.unparse(n.test))
        elif isinstance(n, ast.Expr) and isinstance(n.value, ast.Call):
            fn = n.value.func
            if isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Call) and \
                    isinstance(fn.value.func, ast.Name) and fn.value.func.id == "super" and fn.attr == "__init__":
                add("after-super-init", (n.end_lineno or n.lineno) + 1, n.col_offset)
        if isinstance(n, (ast.Assign, ast.AugAssign, ast.Expr, ast.Return, ast.If)) and any(
                isinstance(c, ast.Constant) and isinstance(c.value, str) and c.value.strip() != c.value or (
                    isinstance(c, ast.Constant) and isinstance(c.value, str) and len(c.value) < 60)
                for c in ast.walk(n)):
            if isinstance(n, ast.If):
                continue
            add("literal-stmt", n.lineno, n.col_offset)
        elif isinstance(n, (ast.Assign, ast.AugAssign, ast.AnnAssign, ast.Expr, ast.Return)):
            add("stmt", n.lineno, n.col_offset)  # any other simple statement (a name or call to change)
    seen, uniq = set(), []
    for p in sorted(out, key=lambda p: (p.line, p.kind)):
        if (p.kind, p.line) not in seen:
            seen.add((p.kind, p.line))
            uniq.append(p)
    return uniq


def read_package(src_dir: Path, package: str) -> dict[str, str]:
    """Every module of the package, keyed by its repository path (``src/<package>/x.py``)."""
    out = {}
    pkg = src_dir / package
    prefix = "src/" if src_dir.name == "src" else ""
    for f in sorted(pkg.rglob("*.py")):
        out[prefix + f.relative_to(src_dir).as_posix()] = f.read_text(encoding="utf-8")
    return out
