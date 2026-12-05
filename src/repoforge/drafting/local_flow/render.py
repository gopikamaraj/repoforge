"""E1 (and the D harness): code renders typed cases into pytest tests. No model writes test code.

* ``call`` case: optional setup statements, one expression, then either an expected Python literal
  (``assert actual == expected``) or an exception type plus a message fragment (``pytest.raises``).
* ``cli`` case: optional setup, a command definition that binds ``cli``, the adapter's invoke template
  with the case's args/input, then exit code and output fragments.

Assertion messages carry the actual value, so a failing case can be fed back as input / expected /
actual without showing any test code. Each test is tagged ``@rule(rule_id, kind, case_id)``: a plain
function, because the repository's pytest config turns unregistered marks into errors (ADR-028).
"""

from __future__ import annotations

import ast
import builtins
import re
import textwrap
import warnings
from dataclasses import dataclass
from typing import Any

from repoforge.drafting.local_flow.models import CaseItem
from repoforge.generation import checks

LOCAL_HARNESS = '''\
def rule(rule_id, kind, case_id=None):
    """RepoForge coverage tag: the rule, case kind and case id this test pins (checked statically)."""

    def tag(fn):
        fn.repoforge_rules = getattr(fn, "repoforge_rules", ()) + ((rule_id, kind, case_id),)
        return fn

    return tag


def own_streams(fn):
    """Run the case with its own stdin/stdout/stderr, so a case that closes a standard stream cannot
    close pytest's capture (seen: open_file('-') closing sys.stdout failed every later test). A decorator,
    not a fixture: pytest's capture resets sys.stdout at the start of each test call."""
    import functools
    import io
    import sys

    @functools.wraps(fn)
    def run(*args, **kwargs):
        saved = sys.stdin, sys.stdout, sys.stderr
        sys.stdin, sys.stdout, sys.stderr = (io.TextIOWrapper(io.BytesIO(), encoding="utf-8") for _ in range(3))
        try:
            return fn(*args, **kwargs)
        finally:
            sys.stdin, sys.stdout, sys.stderr = saved

    return run


def json_like(value):
    """For cases whose expected value was written as JSON: JSON has lists but no tuples, so a returned
    tuple is compared as a list (recursively)."""
    if isinstance(value, (list, tuple)):
        return [json_like(v) for v in value]
    if isinstance(value, dict):
        return {k: json_like(v) for k, v in value.items()}
    return value
'''
BUILTIN_NAMES = set(dir(builtins))


@dataclass
class Case:
    id: str
    rule: str  # 'R1'..'R4', or '*' for guards
    kind: str
    visibility: str  # 'public' | 'hidden'
    item: CaseItem
    origin: str = "C3"  # C3 | C3-guards | gap-fill | arbitration-fixed | C3b | pin-repair | replaced
    slots: dict[str, Any] | None = None  # Step 3c structured cases: the JSON slot values code rendered

    @property
    def test_name(self) -> str:
        return "test_" + self.id.lower().replace("-", "_").replace("*", "guard")

    def as_dict(self) -> dict[str, Any]:
        return {"id": self.id, "rule": self.rule, "kind": self.kind, "visibility": self.visibility,
                "origin": self.origin, **self.item.model_dump(exclude_none=True),
                **({"slots": self.slots} if self.slots is not None else {})}

    def brief(self) -> dict[str, Any]:
        """The case's input (no expected value) — what hidden feedback may show an implementer."""
        d = self.item.model_dump(exclude_none=True)
        return {k: d[k] for k in ("type", "setup", "expr", "command", "args", "input") if d.get(k) not in (None, "")}


def _block(code: str | None, indent: str = "    ") -> list[str]:
    if not code or not code.strip():
        return []
    return [indent + ln if ln.strip() else "" for ln in textwrap.dedent(code.replace("\r\n", "\n")).strip("\n").split("\n")]


AMBIGUOUS_AT_PIN = {"TypeError", "AttributeError", "NameError", "ImportError"}
PIN_MESSAGES = re.compile(r"unexpected keyword|has no attribute|got an unexpected|not defined|cannot import",
                          re.IGNORECASE)


def exception_expr(name: str, pkg: str, importable: dict[str, list[str]], new_names: set[str]) -> str | None:
    """A resolvable expression for an exception type, or None."""
    n = name.strip()
    if n in BUILTIN_NAMES and isinstance(getattr(builtins, n, None), type) and issubclass(getattr(builtins, n), BaseException):
        return n
    if n.startswith(pkg + "."):
        tail = n.split(".")[-1]
        mod = n.rsplit(".", 1)[0]
        if tail in importable.get(mod, []) or tail in new_names:
            return n
        return None
    if n in importable.get(pkg, []) or n in new_names:
        return f"{pkg}.{n}"
    for mod, names in importable.items():
        if n in names:
            return f"{mod}.{n}"
    return None


def render_case(case: Case, adapter: Any, pkg: str, importable: dict[str, list[str]], new_names: set[str]) -> str:
    it = case.item
    out = [f'@rule("{case.rule}", "{case.kind}", "{case.id}")', "@own_streams", f"def {case.test_name}():"]
    if it.why:
        out.append(f"    # {it.why.strip().splitlines()[0][:120]}")
    out += _block(it.setup)
    e = it.expect
    if it.type == "call":
        if e.raises:
            exc = exception_expr(e.raises, pkg, importable, new_names) or e.raises
            out += [f"    with pytest.raises({exc}) as excinfo:", f"        {(it.expr or '').strip()}"]
            if e.match:
                out.append(f"    assert {e.match!r} in str(excinfo.value), "
                           f"f\"message {{str(excinfo.value)!r}} does not contain {{{e.match!r}!r}}\"")
        else:
            # structured cases (Step 3c) wrote the expected value as JSON: compare tuples as lists
            actual = f"json_like({(it.expr or '').strip()})" if case.slots is not None else f"({(it.expr or '').strip()})"
            out += [f"    actual = {actual}", f"    expected = {(e.value or 'None').strip()}",
                    "    assert actual == expected, f\"expected {expected!r}, got {actual!r}\""]
    else:
        out += _block(it.command)
        invoke = (adapter.local_cli_invoke or "").format(args=repr(list(it.args or [])), input=repr(it.input))
        out.append(f"    result = {invoke}")
        if e.exit_code is not None:
            out.append(f"    assert result.exit_code == {e.exit_code}, f\"exit code {{result.exit_code}}, output "
                       f"{{result.output!r}}, exception {{result.exception!r}}\"")
        for frag in e.output_contains or []:
            out.append(f"    assert {frag!r} in result.output, f\"output {{result.output!r}} does not contain {{{frag!r}!r}}\"")
        for frag in e.output_not_contains or []:
            out.append(f"    assert {frag!r} not in result.output, f\"output {{result.output!r}} contains {{{frag!r}!r}}\"")
    return "\n".join(out) + "\n"


def render_module(cases: list[Case], adapter: Any, pkg: str, importable: dict[str, list[str]],
                  new_names: set[str], title: str = "") -> str:
    head = adapter.local_test_header.format(module=pkg)
    doc = f'"""Feature tests rendered by RepoForge from the contract\'s cases{": " + title if title else ""}."""\n\n'
    body = "\n\n".join(render_case(c, adapter, pkg, importable, new_names) for c in cases)
    # `pkg.sub.name` needs `import pkg.sub` when the package does not import that submodule itself
    # (seen: a shell-completion submodule raised AttributeError when only the package was imported)
    subs = sorted(m for m in importable if m.startswith(pkg + ".") and re.search(rf"\b{re.escape(m)}\.", body))
    if subs:
        head = head.rstrip("\n") + "\n" + "".join(f"import {m}\n" for m in subs)
    return doc + head + "\n\n" + LOCAL_HARNESS + "\n\n" + body


def _bound_names(fn: ast.AST) -> set[str]:
    bound: set[str] = set()
    for node in ast.walk(fn):
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            bound.add(node.id)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bound.add(node.name)
        elif isinstance(node, ast.arg):
            bound.add(node.arg)
        elif isinstance(node, ast.alias):
            bound.add((node.asname or node.name).split(".")[0])
        elif isinstance(node, ast.ExceptHandler) and node.name:
            bound.add(node.name)
    return bound


def _strict_compile(src: str, mode: str) -> None:
    """Compile with warnings as errors: the target's pytest config may turn a SyntaxWarning (seen:
    subscripting a lambda) into a collection error for the whole module."""
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        try:
            compile(src, "<case>", mode)
        except SyntaxWarning as exc:
            raise SyntaxError(f"{exc} (a warning the test run treats as an error)") from None


def case_problems(case: Case, adapter: Any, pkg: str, importable: dict[str, list[str]], new_names: list[str],
                  pin_names: dict[str, set[str]], import_roots: tuple[str, ...]) -> list[str]:
    """Static checks of one case: it parses, its expectation is well-formed, and the rendered test uses
    only names that exist at the pin or that the task adds, and is self-contained."""
    it, e, where = case.item, case.item.expect, f"case {case.id}"
    p: list[str] = []
    try:
        _strict_compile(textwrap.dedent(it.setup or ""), "exec")
    except SyntaxError as exc:
        p.append(f"{where}: setup is not valid Python: {exc.msg}")
    if it.type == "call":
        if not it.expr:
            p.append(f"{where}: a call case needs 'expr'")
        else:
            try:
                _strict_compile(it.expr.strip(), "eval")
            except SyntaxError as exc:
                p.append(f"{where}: expr must be ONE Python expression: {exc.msg}")
        if bool(e.value is not None) == bool(e.raises):
            p.append(f"{where}: a call case needs exactly one of expect.value or expect.raises")
        if e.value is not None:
            try:
                ast.literal_eval(e.value.strip())
            except (ValueError, SyntaxError):
                p.append(f"{where}: expect.value must be a Python literal (string, number, tuple, list, dict, "
                         f"True/False/None), got {e.value!r}; to check objects, make expr return plain data, "
                         f"e.g. `[x.value for x in ...]`, `obj.name` or `str(obj)`")
        if case.kind == "guard" and e.value is not None and e.value.strip() == "None":
            p.append(f"{where}: a guard expecting None pins nothing; make expr return what the code produces, "
                     f"e.g. `f(..., file=out) or out.getvalue()`")
        if (e.raises and e.raises.split(".")[-1] in AMBIGUOUS_AT_PIN and new_names
                and (not (e.match or "").strip() or PIN_MESSAGES.search(e.match or ""))):
            # the current code raises these for the unknown parameter/attribute itself, so without a
            # message of the new code the case would already pass at the pin
            p.append(f"{where}: {e.raises} is also what the current code raises for a name it does not know; "
                     f"give expect.match, a fragment of the message the NEW code raises (not 'unexpected keyword "
                     f"argument' or 'has no attribute')")
        if e.raises and not exception_expr(e.raises, pkg, importable, set(_idents(new_names))):
            p.append(f"{where}: exception type {e.raises!r} is neither a builtin nor importable at the pin")
        builtin = bool(e.raises) and exception_expr(e.raises, pkg, {}, set()) == e.raises.strip()
        if e.raises and not builtin and not (e.match or "").strip():
            # the package's own exceptions carry messages the task defines; a builtin raised by Python
            # itself (UnicodeDecodeError, TypeError) has a message no rule fixes, so match is optional there
            p.append(f"{where}: an exception case with {e.raises} needs expect.match, a fragment of the message")
    else:
        if adapter.local_cli_invoke is None:
            p.append(f"{where}: this repository has no CLI cases; use a call case")
        if not it.command:
            p.append(f"{where}: a cli case needs 'command' (code that defines a command named cli)")
        else:
            try:
                _strict_compile(textwrap.dedent(it.command), "exec")
                tree = ast.parse(textwrap.dedent(it.command))
                if not ({n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
                        | {t.id for n in tree.body if isinstance(n, ast.Assign) for t in n.targets
                           if isinstance(t, ast.Name)}) & {"cli"}:
                    p.append(f"{where}: command must define a top-level name `cli`")
            except SyntaxError as exc:
                p.append(f"{where}: command is not valid Python: {exc.msg}")
        if e.exit_code is None:
            p.append(f"{where}: a cli case needs expect.exit_code")
        if e.value is not None or e.raises:
            p.append(f"{where}: a cli case uses exit_code/output_contains, not value/raises")
    if p:
        return p
    src = render_module([case], adapter, pkg, importable, set(_idents(new_names)))
    try:
        tree = ast.parse(src)
    except SyntaxError as exc:
        return [f"{where}: the rendered test does not parse ({exc.msg} at line {exc.lineno}); check indentation of "
                "setup/command"]
    p += [f"{where}: {x}" for x in checks.unknown_names(tree, pkg, pin_names, new_names)]
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_"))
    module_names = _bound_names(ast.Module(body=[n for n in tree.body if not isinstance(n, ast.FunctionDef)
                                                 or n.name == "rule"], type_ignores=[]))
    module_names |= {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
    known = BUILTIN_NAMES | module_names | _bound_names(fn) | {"excinfo", "result", "actual", "expected"}
    used = {n.id for n in ast.walk(fn) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
    missing = sorted(used - known)
    if missing:
        p.append(f"{where}: uses undefined names {missing}; define them in setup or use {pkg}.<name>")
    for node in ast.walk(fn):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            root = (node.module if isinstance(node, ast.ImportFrom) else node.names[0].name) or ""
            if root.split(".")[0] not in set(import_roots) | set(__import__("sys").stdlib_module_names):
                p.append(f"{where}: import of {root!r} is not allowed")
        if isinstance(node, ast.Attribute) and node.attr.startswith("_") and not node.attr.startswith("__"):
            p.append(f"{where}: uses private attribute {node.attr!r}")
    return p


def _idents(new_names: list[str]) -> set[str]:
    return checks._new_idents(new_names)


def failure_facts(outcome_tests: dict[str, tuple[str, str | None, str]], cases: list[Case]) -> list[dict[str, Any]]:
    """For each failing case: its input, the expected value and the actual value (from the message)."""
    out = []
    by_name = {c.test_name: c for c in cases}
    for name, (status, cls, msg) in sorted(outcome_tests.items()):
        if status == "PASSED" or name not in by_name:
            continue
        c = by_name[name]
        e = c.item.expect
        expected = (e.value if e.value is not None else
                    (f"raises {e.raises}" + (f" with message containing {e.match!r}" if e.match else "")) if e.raises else
                    f"exit code {e.exit_code}, output contains {e.output_contains or []}")
        out.append({"case": c.id, "rule": c.rule, "input": c.brief(), "expected": expected,
                    "actual": (msg or cls or status)[:600]})
    return out
