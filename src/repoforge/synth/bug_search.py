"""Code search for a bug: find a small edit of **existing** Python code that implements a mutated spec.

A bugfix task is a spec mutant applied to behaviour the repository already has. Where bindings (which add new API)
cannot express that, this search can: it enumerates single edits of the code the distinguishing tests execute, in a
fixed order, and keeps an edit only if every test generated from the **mutated** spec passes on the edited tree (the
caller then requires a test of the original spec to fail). No model is involved.

Order: lines are ranked by how specific they are to the tests that must change (Ochiai score: executed by tests that
the mutant disagrees with at the pin, against tests it agrees with); on each line the operators below are tried in
their listed order. Everything is deterministic.

Operators (each one edit, spliced by AST positions so the rest of the file is byte-identical):
force-true / force-false (an ``if`` condition), drop-operand, swap-bool, swap-compare, drop-not, negate,
swap-branches (adjacent ``if`` statements, or an ``if``/``elif`` pair), delete-statement, swap-ternary,
swap-keywords, template (string constants, rewritten as the mutated spec's message or help template changes),
conversion (drop or add ``!r``), off-by-one (integer constants), reverse (a literal tuple or list),
guard-return (a function returns early).
"""

from __future__ import annotations

import ast
import math
from dataclasses import dataclass
from typing import Iterator, Sequence


@dataclass(frozen=True)
class Edit:
    operator: str
    path: str
    line: int
    detail: str
    source: str  # the whole edited file


class _Text:
    """Splicing by AST positions (``col_offset`` counts UTF-8 bytes)."""

    def __init__(self, source: str) -> None:
        self.data = source.encode("utf-8")
        self.starts = [0]
        for line in self.data.splitlines(keepends=True):
            self.starts.append(self.starts[-1] + len(line))

    def span(self, node: ast.AST) -> tuple[int, int]:
        return (self.starts[node.lineno - 1] + node.col_offset,  # type: ignore[attr-defined]
                self.starts[node.end_lineno - 1] + node.end_col_offset)  # type: ignore[attr-defined,operator]

    def get(self, node: ast.AST) -> str:
        a, b = self.span(node)
        return self.data[a:b].decode("utf-8")

    def replace(self, node: ast.AST, text: str) -> str:
        a, b = self.span(node)
        return (self.data[:a] + text.encode("utf-8") + self.data[b:]).decode("utf-8")

    def replace_many(self, parts: Sequence[tuple[ast.AST, str]]) -> str:
        data = self.data
        for node, text in sorted(parts, key=lambda p: self.span(p[0])[0], reverse=True):
            a, b = self.span(node)
            data = data[:a] + text.encode("utf-8") + data[b:]
        return data.decode("utf-8")

    def stmt_block(self, node: ast.stmt) -> tuple[int, int]:
        """The whole lines of a statement, its decorators included."""
        first = min([node.lineno, *(d.lineno for d in getattr(node, "decorator_list", []))])
        return self.starts[first - 1], self.starts[node.end_lineno]  # type: ignore[index]


_COMPARE = {ast.Lt: ("<", "<="), ast.LtE: ("<=", "<"), ast.Gt: (">", ">="), ast.GtE: (">=", ">"),
            ast.Eq: ("==", "!="), ast.NotEq: ("!=", "=="), ast.Is: ("is", "is not"), ast.IsNot: ("is not", "is"),
            ast.In: ("in", "not in"), ast.NotIn: ("not in", "in")}


def _line_nodes(tree: ast.AST) -> dict[int, list[ast.AST]]:
    out: dict[int, list[ast.AST]] = {}
    for node in ast.walk(tree):
        if hasattr(node, "lineno"):
            out.setdefault(node.lineno, []).append(node)  # type: ignore[attr-defined]
    return out


def _bodies(tree: ast.AST) -> Iterator[list[ast.stmt]]:
    for node in ast.walk(tree):
        for name in ("body", "orelse", "finalbody"):
            body = getattr(node, name, None)
            if isinstance(body, list) and body and isinstance(body[0], ast.stmt):
                yield body


def _docstrings(tree: ast.AST) -> set[int]:
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                out.add(id(first.value))
                out.add(id(first))
    return out


def edits_on_line(path: str, source: str, tree: ast.AST, nodes: list[ast.AST], line: int,
                  rewrites: Sequence[tuple[str, str]]) -> Iterator[Edit]:
    t = _Text(source)
    docs = _docstrings(tree)
    ordered = sorted(nodes, key=lambda n: (n.col_offset, type(n).__name__))  # type: ignore[attr-defined]

    def make(op: str, new: str, detail: str) -> Edit:
        return Edit(op, path, line, detail, new)

    ifs = [n for n in ordered if isinstance(n, (ast.If, ast.IfExp, ast.While))]
    # 1. template rewrites on string constants (most targeted)
    for n in ordered:
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs:
            segment = t.get(n)
            for old, new in rewrites:
                if old and old in segment:
                    yield make("template", t.replace(n, segment.replace(old, new, 1)), f"{old!r} -> {new!r}")
    # 2. conditions
    for n in ifs:
        if isinstance(n, ast.If):
            for forced in ("True", "False"):
                yield make(f"force-{forced.lower()}", t.replace(n.test, forced), t.get(n.test))
        tests = [n.test]
        for test in tests:
            if isinstance(test, ast.BoolOp):
                for i in range(len(test.values)):
                    rest = [t.get(v) for j, v in enumerate(test.values) if j != i]
                    joiner = " and " if isinstance(test.op, ast.And) else " or "
                    text = joiner.join(f"({r})" for r in rest) if len(rest) > 1 else f"({rest[0]})"
                    yield make("drop-operand", t.replace(test, text), t.get(test.values[i]))
            yield make("negate", t.replace(test, f"(not ({t.get(test)}))"), t.get(test))
    for n in ordered:
        if isinstance(n, ast.BoolOp):
            word = " or " if isinstance(n.op, ast.And) else " and "
            yield make("swap-bool", t.replace(n, word.join(f"({t.get(v)})" for v in n.values)), t.get(n))
            for i in range(len(n.values)):
                rest = [f"({t.get(v)})" for j, v in enumerate(n.values) if j != i]
                joiner = " and " if isinstance(n.op, ast.And) else " or "
                yield make("drop-operand", t.replace(n, "(" + joiner.join(rest) + ")"), t.get(n.values[i]))
        elif isinstance(n, ast.Compare) and len(n.ops) == 1:
            op = type(n.ops[0])
            if op in _COMPARE:
                text = f"{t.get(n.left)} {_COMPARE[op][1]} {t.get(n.comparators[0])}"
                yield make("swap-compare", t.replace(n, text), t.get(n))
        elif isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
            yield make("drop-not", t.replace(n, f"({t.get(n.operand)})"), t.get(n))
        elif isinstance(n, ast.IfExp):
            text = f"({t.get(n.orelse)}) if ({t.get(n.test)}) else ({t.get(n.body)})"
            yield make("swap-ternary", t.replace(n, f"({text})"), t.get(n))
    # 3. adjacent if statements / if-elif pairs
    for body in _bodies(tree):
        for a, b in zip(body, body[1:]):
            if isinstance(a, ast.If) and isinstance(b, ast.If) and line in (a.lineno, b.lineno) \
                    and a.col_offset == b.col_offset:
                (a0, a1), (b0, b1) = t.stmt_block(a), t.stmt_block(b)
                data = t.data[:a0] + t.data[b0:b1] + t.data[a1:b0] + t.data[a0:a1] + t.data[b1:]
                yield make("swap-branches", data.decode("utf-8"), f"if at {a.lineno} <-> if at {b.lineno}")
    for n in ordered:
        if isinstance(n, ast.If) and len(n.orelse) == 1 and isinstance(n.orelse[0], ast.If):
            other = n.orelse[0]
            if len(n.body) and len(other.body):
                yield make("swap-branches", t.replace_many([(n.test, t.get(other.test)), (other.test, t.get(n.test))]),
                           "swap if/elif conditions")
    # 4. statements
    for n in ordered:
        if isinstance(n, (ast.Assign, ast.AugAssign, ast.AnnAssign, ast.Expr, ast.Raise, ast.Return, ast.Break,
                          ast.Continue)) and id(n) not in docs:
            yield make("delete-statement", t.replace(n, "pass"), t.get(n)[:80])
        if isinstance(n, (ast.FunctionDef,)):
            continue
    # 5. calls and constants
    for n in ordered:
        if isinstance(n, ast.Call):
            kws = [k for k in n.keywords if k.arg]
            for i in range(len(kws)):
                for j in range(i + 1, len(kws)):
                    parts = [(kws[i].value, t.get(kws[j].value)), (kws[j].value, t.get(kws[i].value))]
                    yield make("swap-keywords", t.replace_many(parts), f"{kws[i].arg} <-> {kws[j].arg}")
            for k in kws:
                v = t.get(k.value)
                if v.startswith("repr(") and v.endswith(")"):
                    yield make("conversion", t.replace(k.value, v[5:-1]), v)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs:
            segment = t.get(n)
            if "!r}" in segment:
                yield make("conversion", t.replace(n, segment.replace("!r}", "}")), segment[:60])
        elif isinstance(n, ast.Constant) and type(n.value) is int:
            for delta in (1, -1):
                yield make("off-by-one", t.replace(n, str(n.value + delta)), str(n.value))
        elif isinstance(n, (ast.Tuple, ast.List)) and len(n.elts) > 1 and isinstance(getattr(n, "ctx", None), ast.Load):
            text = ", ".join(t.get(e) for e in reversed(n.elts))
            yield make("reverse", t.replace(n, f"({text})" if isinstance(n, ast.Tuple) else f"[{text}]"), t.get(n)[:60])


def suspiciousness(per_test: dict[str, set[tuple[str, int]]], failing: set[str]) -> list[tuple[str, int]]:
    """Lines ranked by Ochiai score over the tests that must change (``failing``) against the rest."""
    hit_f: dict[tuple[str, int], int] = {}
    hit_p: dict[tuple[str, int], int] = {}
    for test, lines in per_test.items():
        bucket = hit_f if test in failing else hit_p
        for key in lines:
            bucket[key] = bucket.get(key, 0) + 1
    total = max(len(failing), 1)
    scored = [(-(f / math.sqrt(total * (f + hit_p.get(key, 0)))), key) for key, f in hit_f.items()]
    return [key for _, key in sorted(scored)]


def candidates(sources: dict[str, str], ranked: Sequence[tuple[str, int]],
               rewrites: Sequence[tuple[str, str]] = ()) -> Iterator[Edit]:
    """Every distinct compiling edit, most suspicious line first."""
    trees = {p: ast.parse(s) for p, s in sources.items()}
    lines = {p: _line_nodes(tree) for p, tree in trees.items()}
    seen: set[tuple[str, str]] = set()
    for path, line in ranked:
        if path not in sources or line not in lines[path]:
            continue
        for e in edits_on_line(path, sources[path], trees[path], lines[path][line], line, rewrites):
            key = (path, e.source)
            if key in seen or e.source == sources[path]:
                continue
            seen.add(key)
            try:
                compile(e.source, path, "exec")
            except (SyntaxError, ValueError):
                continue
            yield e
