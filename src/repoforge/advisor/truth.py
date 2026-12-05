"""Ground-truth sites of a patch: which functions (or class bodies, or module levels) a unified diff changes, located
in the *old* side's source (the tree the patch applies to).

A site is ``(path, qualname)``: ``qualname`` is the innermost enclosing ``def`` (``Class.method``, nested defs as
``outer.<locals>.inner``), a class body (``Class``) or ``<module>``. A hunk that adds a whole new method inside a class
maps to that class (``kind: "add-method"``); lines changed inside a function map to that function (``kind: "edit"``).
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Site:
    path: str
    qualname: str

    def key(self) -> str:
        return f"{self.path}::{self.qualname}"


@dataclass
class Span:
    qualname: str
    kind: str  # "def" | "class" | "module"
    start: int
    end: int
    children: list["Span"] = field(default_factory=list)


def spans(source: str) -> Span:
    """The tree of def/class spans of a module (1-based inclusive lines, decorators included)."""
    tree = ast.parse(source)
    root = Span("<module>", "module", 1, max(1, len(source.splitlines())))

    def visit(node: ast.AST, parent: Span, prefix: str, in_func: bool) -> None:
        for ch in ast.iter_child_nodes(node):
            if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                start = min([ch.lineno] + [d.lineno for d in getattr(ch, "decorator_list", [])])
                q = (prefix + ".<locals>." if in_func else (prefix + "." if prefix else "")) + ch.name
                sp = Span(q, "class" if isinstance(ch, ast.ClassDef) else "def", start, ch.end_lineno or start)
                parent.children.append(sp)
                visit(ch, sp, q, not isinstance(ch, ast.ClassDef))
            else:
                visit(ch, parent, prefix, in_func)

    visit(tree, root, "", False)
    return root


def enclosing(root: Span, line: int) -> Span:
    """The innermost span containing ``line``."""
    cur = root
    while True:
        nxt = next((c for c in cur.children if c.start <= line <= c.end), None)
        if nxt is None:
            return cur
        cur = nxt


HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def diff_files(diff: str) -> dict[str, list[tuple[int, list[str]]]]:
    """Per old-side path: its hunks as (old start line, hunk body lines)."""
    out: dict[str, list[tuple[int, list[str]]]] = {}
    path = None
    cur: list[str] | None = None
    for ln in diff.splitlines():
        if ln.startswith("--- "):
            path = None
            p = ln[4:].strip()
            if p != "/dev/null":
                path = p[2:] if p.startswith(("a/", "b/")) else p
            cur = None
        elif ln.startswith("+++ "):
            if path is None:  # a new file: no old-side site
                p = ln[4:].strip()
                path = "NEW:" + (p[2:] if p.startswith("b/") else p)
        elif ln.startswith("@@") and path is not None:
            m = HUNK.match(ln)
            cur = []
            out.setdefault(path, []).append((int(m.group(1)), cur))
        elif cur is not None and ln[:1] in (" ", "+", "-", "\\"):
            cur.append(ln)
    return out


def changed_old_lines(start: int, body: list[str]) -> tuple[set[int], set[int]]:
    """(old lines removed or replaced, old lines an insertion goes *before*) of one hunk."""
    removed, before = set(), set()
    old = start
    pending_add = False
    for ln in body:
        tag = ln[:1]
        if tag == " ":
            if pending_add:
                before.add(old)
                pending_add = False
            old += 1
        elif tag == "-":
            removed.add(old)
            old += 1
            pending_add = False
        elif tag == "+":
            pending_add = True
    if pending_add:
        before.add(old)
    return removed, before


def sites_of_diff(diff: str, old_source: callable, *, src_only: bool = True) -> list[dict]:
    """The sites a diff touches, located in the old sources. ``old_source(path)`` returns the old file's text (or
    None). With ``src_only``, test, doc and non-Python files are skipped."""
    out: dict[tuple[str, str], dict] = {}
    for path, hunks in diff_files(diff).items():
        if path.startswith("NEW:"):
            p = path[4:]
            if p.endswith(".py") and not (src_only and _skip(p)):
                out[(p, "<new file>")] = {"path": p, "qualname": "<new file>", "kind": "new-file", "lines": []}
            continue
        if not path.endswith(".py") or (src_only and _skip(path)):
            continue
        text = old_source(path)
        if text is None:
            continue
        root = spans(text)
        lines = text.splitlines()
        docs = docstring_lines(text)
        for start, body in hunks:
            removed, before = changed_old_lines(start, body)
            # documentation only (docstrings, comments, blank lines) is not a code site
            removed = {ln for ln in removed if ln not in docs and _code_line(lines[ln - 1] if ln <= len(lines) else "")}
            added_code = [ln[1:] for ln in body if ln.startswith("+") and _code_line(ln[1:])]
            before = {ln for ln in before if added_code and ln not in docs and (ln - 1) not in docs}
            added_text = "\n".join(ln[1:] for ln in body if ln.startswith("+"))
            for ln in sorted(removed):
                sp = enclosing(root, ln)
                _add(out, path, sp, "edit", ln, [lines[ln - 1].strip()])
            for ln in sorted(before):
                sp = enclosing(root, min(ln, len(lines)))
                # an insertion just before a def/class header belongs to the enclosing scope, not to that def
                if sp.kind in ("def", "class") and ln == sp.start and ln - 1 >= 1:
                    sp = enclosing(root, ln - 1) if not removed else sp
                kind = "add-method" if re.search(r"^\s*def \w+\(", added_text, re.M) and sp.kind == "class" else "edit"
                if sp.kind == "def" and ln == sp.start:  # inserted right before this def's own line: the parent
                    sp = _parent(root, sp)
                _add(out, path, sp, kind, ln, [a.strip() for a in added_code])
    for d in out.values():
        d["imports_only"] = d["qualname"] == "<module>" and bool(d["code"]) and all(
            c.startswith(("import ", "from ")) or c in (")", "(") or c.endswith(",") for c in d["code"])
    return sorted(out.values(), key=lambda d: (d["path"], d["qualname"]))


def docstring_lines(source: str) -> set[int]:
    """Lines inside module, class and function docstrings."""
    out: set[int] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(getattr(first, "value", None), ast.Constant) \
                    and isinstance(first.value.value, str):
                out.update(range(first.lineno, (first.end_lineno or first.lineno) + 1))
    return out


def _code_line(text: str) -> bool:
    s = text.strip()
    return bool(s) and not s.startswith("#")


def _parent(root: Span, target: Span) -> Span:
    def walk(s: Span) -> Span | None:
        for c in s.children:
            if c is target:
                return s
            r = walk(c)
            if r is not None:
                return r
        return None
    return walk(root) or root


def _add(out: dict, path: str, sp: Span, kind: str, line: int, code: list[str]) -> None:
    d = out.setdefault((path, sp.qualname), {"path": path, "qualname": sp.qualname, "kind": kind, "lines": [],
                                             "code": []})
    if kind == "add-method":
        d["kind"] = "add-method" if d["kind"] != "edit" else "edit"
    d["lines"].append(line)
    for c in code:
        if c and c not in d["code"] and len(d["code"]) < 40:
            d["code"].append(c)


def _skip(path: str) -> bool:
    p = path.replace("\\", "/")
    return p.startswith(("tests/", "docs/", "examples/")) or "/tests/" in p or p.endswith("conftest.py")


def old_reader(checkout: Path) -> callable:
    def read(path: str) -> str | None:
        f = checkout / path
        if not f.is_file() and path.startswith("src/"):
            f = checkout / path[4:]
        return f.read_text(encoding="utf-8") if f.is_file() else None
    return read
