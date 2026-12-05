"""Python adapter: public modules, classes, functions and methods from the AST at the pin (``git show``)."""

from __future__ import annotations

import ast
from pathlib import Path

from repoforge.world.adapters import Study, Symbol, git_show, is_doc, is_source


def _first(doc: str | None) -> str:
    if not doc:
        return ""
    return " ".join(doc.strip().split("\n\n", 1)[0].split())[:200]


def _params(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> list[str]:
    a = fn.args
    names = [x.arg for x in a.posonlyargs + a.args + a.kwonlyargs]
    if a.vararg:
        names.append("*" + a.vararg.arg)
    if a.kwarg:
        names.append("**" + a.kwarg.arg)
    return [n for n in names if n not in ("self", "cls")]


def study(repo: Path, pin: str, language: str, name: str, files: list[str]) -> Study:
    src = [f for f in files if is_source(f, (".py",))]
    syms: list[Symbol] = []
    for f in src:
        text = git_show(repo, pin, f)
        if text is None:
            continue
        try:
            tree = ast.parse(text)
        except SyntaxError:
            continue
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith("_"):
                syms.append(Symbol(f"{f}::{node.name}", f, node.name, "function", _params(node),
                                   _first(ast.get_docstring(node))))
            elif isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
                init = next((b for b in node.body if isinstance(b, ast.FunctionDef) and b.name == "__init__"), None)
                syms.append(Symbol(f"{f}::{node.name}", f, node.name, "class", _params(init) if init else [],
                                   _first(ast.get_docstring(node))))
                for b in node.body:
                    if isinstance(b, (ast.FunctionDef, ast.AsyncFunctionDef)) and (not b.name.startswith("_")
                                                                                   or b.name == "__init__"):
                        syms.append(Symbol(f"{f}::{node.name}.{b.name}", f, f"{node.name}.{b.name}", "method",
                                           _params(b), _first(ast.get_docstring(b))))
                    elif isinstance(b, (ast.Assign, ast.AnnAssign)):
                        tgt = b.targets[0] if isinstance(b, ast.Assign) else b.target
                        if isinstance(tgt, ast.Name) and not tgt.id.startswith("_"):
                            syms.append(Symbol(f"{f}::{node.name}.{tgt.id}", f, f"{node.name}.{tgt.id}", "field"))
            elif isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
                n = node.targets[0].id
                if not n.startswith("_"):
                    syms.append(Symbol(f"{f}::{n}", f, n, "constant"))
    docs = [f for f in files if is_doc(f)]
    return Study(name, pin, language, syms, src, docs)
