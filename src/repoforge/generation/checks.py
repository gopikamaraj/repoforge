"""Code checks on drafts (STEP3 §4): spec drafts, test modules, and the instruction text.

Each check returns a list of problems, written so they can be fed back verbatim in a repair round.
"""

from __future__ import annotations

import ast
import re
import sys
from typing import Any

from repoforge.generation.roles import HARNESS, CASE_KINDS, CaseSpec, SpecDraft

_LEAK = re.compile(r"\btest_\w+|\btests/|test_feature|\bpytest\b", re.IGNORECASE)


def check_spec(spec: SpecDraft, brief: dict[str, Any], existing_ids: set[str], study: dict[str, Any]) -> list[str]:
    cell = brief["cell"]
    problems: list[str] = []
    ids = [r.id for r in spec.rules]
    if ids != [f"R{i}" for i in range(1, len(ids) + 1)]:
        problems.append(f"rules must be numbered R1..R{len(ids)} in order, got {ids}")
    if len(spec.rules) != cell["rule_count"]:
        problems.append(f"the brief asks for exactly {cell['rule_count']} rule(s), the draft has {len(spec.rules)}")
    kinds = {r.kind for r in spec.rules}
    if cell["rule_kind"] not in kinds:
        problems.append(f"at least one rule must have kind {cell['rule_kind']!r}; the draft's kinds are {sorted(kinds)}")
    if spec.task_id in existing_ids:
        problems.append(f"task_id {spec.task_id!r} is already used by an existing task")
    if cell["api_surface"] != "changed-behaviour" and not spec.new_public_names:
        problems.append(f"api_surface {cell['api_surface']!r} adds public API, but new_public_names is empty")
    if cell["api_surface"] == "new-parameter" and not any(n.endswith("=)") for n in spec.new_public_names):
        problems.append("api_surface 'new-parameter' needs a name of the form 'pkg.Callable(param=)'")
    if cell["api_surface"] == "new-type" and not any(n.count(".") == 1 and "(" not in n for n in spec.new_public_names):
        problems.append("api_surface 'new-type' needs a new export of the form 'pkg.Name'")
    files = {info["path"] for info in study["api"].values()} | {f"{study['source_root']}/{study['module']}/__init__.py"}
    for tp in spec.touch_points:
        path = tp.split("::", 1)[0]
        if path not in files:
            problems.append(f"touch point {tp!r}: {path!r} is not a public source file at the pin "
                            f"(known: {sorted(files)})")
    for field in ("goal", "api_sketch"):
        if _LEAK.search(getattr(spec, field)):
            problems.append(f"{field} mentions tests or test files; the instruction must not")
    for r in spec.rules:
        if _LEAK.search(r.text):
            problems.append(f"{r.id} mentions tests or test files; the instruction must not")
    return problems


def instruction_leaks(text: str) -> list[str]:
    return [f"instruction leaks a test name or test path: {m.group(0)!r}" for m in _LEAK.finditer(text)]


# --- test modules ------------------------------------------------------------------------

def normalise_tests(source: str) -> str:
    """Make the harness canonical: drop any model-written ``rule`` helper and insert ours after the
    imports. Deterministic code, part of the generator (not a manual edit)."""
    tree = ast.parse(source)
    lines = source.replace("\r\n", "\n").split("\n")
    drop: list[tuple[int, int]] = []
    last_import = 0
    seen_def = False
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == "rule":
            drop.append((node.lineno - 1, node.end_lineno or node.lineno))
        elif isinstance(node, ast.ImportFrom) and (node.module in ("harness", "repoforge_harness")
                                                   or any(a.name == "rule" for a in node.names)):
            drop.append((node.lineno - 1, node.end_lineno or node.lineno))  # 'from harness import rule'
        elif isinstance(node, ast.Import) and any(a.name == "harness" for a in node.names):
            drop.append((node.lineno - 1, node.end_lineno or node.lineno))
        elif isinstance(node, (ast.Import, ast.ImportFrom)) and not seen_def:
            last_import = node.end_lineno or node.lineno  # imports after the first definition stay put
        elif isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            seen_def = True
    for start, end in sorted(drop, reverse=True):
        del lines[start:end]
        if start < last_import:
            last_import -= end - start
    body = lines[:last_import] + ["", "", *HARNESS.rstrip("\n").split("\n"), "", ""] + lines[last_import:]
    text = "\n".join(body)
    text = re.sub(r"\n{4,}", "\n\n\n", text).strip("\n") + "\n"
    return text


def _rule_tags(fn: ast.FunctionDef) -> list[tuple[str, str]]:
    tags = []
    for d in fn.decorator_list:
        if (isinstance(d, ast.Call) and isinstance(d.func, ast.Name) and d.func.id == "rule" and len(d.args) in (2, 3)
                and all(isinstance(a, ast.Constant) and isinstance(a.value, str) for a in d.args)):  # 3rd: case id
            tags.append((d.args[0].value, d.args[1].value))  # type: ignore[union-attr]
    return tags


def rule_tags_of(source: str) -> dict[str, list[tuple[str, str]]]:
    tree = ast.parse(source)
    return {n.name: _rule_tags(n) for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")}


def pin_import_names(study: dict[str, Any]) -> dict[str, set[str]]:
    """Module -> names importable from it at the pin (package exports, and each submodule's public names)."""
    out: dict[str, set[str]] = {study["module"]: set(study["exports"]) | {m.split(".", 1)[1] for m in study["api"]}}
    for mod, info in study["api"].items():
        out[mod] = set(info["classes"]) | set(info["functions"]) | set(info["attributes"])
    return out


def _split_new(name: str) -> tuple[list[str], str | None, list[str]]:
    """'pkg.a.B' -> (['pkg', 'a'], 'B', []); 'pkg.f(x=, y=)' -> (['pkg', 'f'], None, ['x', 'y'])."""
    head, _, params = name.strip().partition("(")
    parts = [p for p in head.split(".") if p]
    if params:
        return parts, None, [p.strip().rstrip("=") for p in params.rstrip(")").split(",") if p.strip()]
    return parts[:-1], (parts[-1] if parts else None), []


def _new_idents(new_names: list[str]) -> set[str]:
    """What a contract adds: the last part of 'pkg.Name' / 'pkg.mod.Name' / 'pkg.Class.member', and the
    parameters of 'pkg.f(param=)'. The owner ('pkg.f', 'pkg.Class') is NOT new: it must exist."""
    out: set[str] = set()
    for n in new_names:
        _, last, params = _split_new(n)
        out |= set(params) | ({last} if last else set())
    return out


def _where(pin_names: dict[str, set[str]]) -> dict[str, list[str]]:
    where: dict[str, list[str]] = {}
    for mod, names in pin_names.items():
        for n in names:
            where.setdefault(n, []).append(mod)
    return where


def _resolve(parts: list[str], module: str, pin_names: dict[str, set[str]], new: set[str],
             where: dict[str, list[str]]) -> str | None:
    """None if ``module.parts...`` names something at the pin (or new); else the problem text.
    Resolution stops at the first non-module name: members of a class or object are not checked."""
    mod = module
    for part in parts:
        if f"{mod}.{part}" in pin_names:
            mod = f"{mod}.{part}"
            continue
        if part in pin_names.get(mod, set()) or part in new or part.startswith("__"):
            return None
        mods = sorted(m for m in where.get(part, []) if m != mod)
        hint = f" (it exists as {', '.join(f'{m}.{part}' for m in mods[:3])})" if mods else ""
        return f"{mod}.{part} does not exist at the pin and is not a new name of the contract{hint}"
    return None


def owner_problems(new_names: list[str], module: str, pin_names: dict[str, set[str]]) -> list[str]:
    """Spec check: the existing owner of each new name ('pkg.f' in 'pkg.f(param=)', 'pkg.Class' in
    'pkg.Class.member', 'pkg.mod' in 'pkg.mod.Name') must exist at that path at the pin."""
    new, where, problems = _new_idents(new_names), _where(pin_names), []
    for n in new_names:
        owner, _, _ = _split_new(n)
        if not owner or owner[0] != module:
            continue
        problem = _resolve(owner[1:], module, pin_names, new - {owner[-1]} if len(owner) > 1 else new, where)
        if problem:
            problems.append(f"new_public_names entry {n!r}: {problem}; name the existing owner by its real path")
    return problems


def unknown_names(tree: ast.Module, module: str, pin_names: dict[str, set[str]], new_names: list[str]) -> list[str]:
    """References to the package (``pkg.a.b`` attribute chains, and ``from pkg.x import y`` anywhere)
    that name nothing at the pin and nothing the contract adds. Such a test can never pass: a guard
    test fails on the unchanged repository, and a feature test fails even against a correct reference."""
    new, where = _new_idents(new_names), _where(pin_names)
    problems: list[str] = []
    seen: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):  # ast.walk visits the outermost attribute of a chain first
            chain: list[str] = []
            cur: ast.AST = node
            while isinstance(cur, ast.Attribute):
                chain.append(cur.attr)
                cur = cur.value
            if isinstance(cur, ast.Name) and cur.id == module:
                dotted = ".".join([module, *reversed(chain)])
                if dotted not in seen and not any(s.startswith(dotted + ".") for s in seen):
                    seen.add(dotted)
                    problem = _resolve(list(reversed(chain)), module, pin_names, new, where)
                    if problem:
                        problems.append(f"'{dotted}': {problem}")
        elif isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] == module and not node.level:
            mod = node.module or module
            if mod != module and mod not in pin_names:
                problems.append(f"'from {mod} import ...': module {mod} does not exist at the pin")
                continue
            for a in node.names:
                if a.name != "*" and a.name not in pin_names.get(mod, set()) and a.name not in new \
                        and f"{mod}.{a.name}" not in pin_names:
                    mods = sorted(m for m in where.get(a.name, []) if m != mod)
                    hint = f" (it exists as {', '.join(f'{m}.{a.name}' for m in mods[:3])})" if mods else ""
                    problems.append(f"'from {mod} import {a.name}': {mod}.{a.name} does not exist at the pin and is "
                                    f"not a new name of the contract{hint}")
    return list(dict.fromkeys(problems))


def check_tests(source: str, cases: list[CaseSpec], rule_ids: list[str], module: str,
                import_roots: tuple[str, ...], pin_names: dict[str, set[str]] | None = None,
                new_names: list[str] | None = None) -> list[str]:
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return [f"the test module does not parse: {exc.msg} at line {exc.lineno}"]
    problems: list[str] = []
    allowed = set(import_roots) | set(sys.stdlib_module_names)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name.split(".")[0] not in allowed:
                    problems.append(f"import of {a.name!r} is not allowed (only {sorted(import_roots)} and the stdlib)")
                if any(p.startswith("_") for p in a.name.split(".")[1:]):
                    problems.append(f"import of private module {a.name!r}; use the public API")
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if node.level or mod.split(".")[0] not in allowed:
                problems.append(f"import from {mod!r} is not allowed")
            if mod.split(".")[0] == module and (any(p.startswith("_") for p in mod.split(".")[1:])
                                                or any(a.name.startswith("_") for a in node.names)):
                problems.append(f"import of a private name from {mod!r}; use the public API")
        elif isinstance(node, ast.Attribute) and node.attr.startswith("_") and not node.attr.startswith("__"):
            root = node.value
            while isinstance(root, ast.Attribute):
                root = root.value
            if isinstance(root, ast.Name) and root.id == module:
                problems.append(f"use of private attribute {node.attr!r} of {module}")
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            problems.append(f"test class {node.name}: use plain test functions only")
    if pin_names is not None:
        # A module-level import of a name that does not exist at the pin makes the whole module fail to
        # collect without the change, instead of each test failing on its own.
        for node in tree.body:
            if isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] == module:
                known = pin_names.get(node.module or "", set())
                new = [a.name for a in node.names if a.name not in known and a.name != "*"]
                if new:
                    problems.append(
                        f"module-level 'from {node.module} import {', '.join(new)}': {', '.join(new)} does not exist "
                        f"before the change, so the whole module would fail to import. Use "
                        f"'import {module}' and refer to new names as {module}.Name inside each test")
        if new_names is not None:
            problems += unknown_names(tree, module, pin_names, new_names)
    tags = rule_tags_of(source)
    if len(tags) < max(3, len(cases)):
        problems.append(f"only {len(tags)} test functions; write at least {max(3, len(cases))}")
    names = [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]
    dupes = sorted({n for n in names if names.count(n) > 1})
    if dupes:
        problems.append(f"duplicate function names: {dupes}")
    covered: set[tuple[str, str]] = set()
    for name, t in tags.items():
        if not t:
            problems.append(f"{name} has no @rule(...) tag")
        for rid, kind in t:
            if kind not in CASE_KINDS:
                problems.append(f"{name}: unknown case kind {kind!r} (use one of {list(CASE_KINDS)})")
            if rid != "*" and rid not in rule_ids:
                problems.append(f"{name}: unknown rule id {rid!r}")
            covered.add((rid, kind))
    missing = [f"({c.rule}, {c.kind})" for c in cases
               if (c.rule, c.kind) not in covered and not (c.rule == "*" and any(k == c.kind for _, k in covered))]
    if missing:
        problems.append(f"required (rule, kind) pairs not covered by any test: {', '.join(missing)}")
    return problems


def guard_tests(source: str) -> set[str]:
    return {n for n, t in rule_tags_of(source).items() if any(k == "guard" for _, k in t)}


def rule_tests(source: str, rule_id: str) -> set[str]:
    return {n for n, t in rule_tags_of(source).items() if any(r == rule_id for r, _ in t)}


def remove_tests(source: str, names: set[str]) -> str:
    """Remove top-level test functions (with their decorators) by name."""
    tree = ast.parse(source)
    lines = source.split("\n")
    spans = []
    for n in tree.body:
        if isinstance(n, ast.FunctionDef) and n.name in names:
            first = min([n.lineno, *(d.lineno for d in n.decorator_list)])
            spans.append((first - 1, n.end_lineno or n.lineno))
    for a, b in sorted(spans, reverse=True):
        del lines[a:b]
    return re.sub(r"\n{4,}", "\n\n\n", "\n".join(lines)).strip("\n") + "\n"
