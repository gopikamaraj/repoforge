"""The cases of a committed, generated test module, read back with ``ast`` (no import, no execution).

The certificates must cover the tests a package actually ships. The deriver has changed since some packages were
built (its case numbering and choices moved on), so the cases are taken from the test module itself: each test's
invocation (argv, env, default map, defaults, plain fixture or not), the differential table, each help-record test
(parameter index, context settings, expected pair) and each declaration test (option strings, attributes, expected
error). Their expected *outcomes* are recomputed by the Python interpreter, and the generator checks that the
interpreter's outcome renders to exactly what the test asserts.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
from typing import Any


@dataclass
class InvCase:
    test: str
    case_id: str
    argv: list[str]
    env: dict[str, str]
    default_map: dict[str, Any]
    defaults: dict[str, Any]
    plain: bool
    expect: Any  # list of lines (ok) | str (error line) | ("exit", kind, text)


@dataclass
class HelpTest:
    test: str
    case_id: str
    param_index: int
    show_default: Any
    default_map: dict[str, Any]
    expected: Any
    direct: bool = False


@dataclass
class DeclTest:
    test: str
    case_id: str
    decls: list[str]
    attrs: dict[str, Any]
    error_class: str | None
    message: str | None


@dataclass
class TestModule:
    invocations: list[InvCase] = field(default_factory=list)
    rows: list[InvCase] = field(default_factory=list)
    help: list[HelpTest] = field(default_factory=list)
    decls: list[DeclTest] = field(default_factory=list)
    other: list[str] = field(default_factory=list)  # tests of a shape not read here


def _lit(node: ast.AST) -> Any:
    return ast.literal_eval(node)


def _case_id(fn: ast.FunctionDef) -> str:
    for d in fn.decorator_list:
        if isinstance(d, ast.Call) and getattr(d.func, "id", "") == "rule" and len(d.args) == 3:
            return _lit(d.args[2])
    return ""


def _calls(fn: ast.FunctionDef) -> list[ast.Call]:
    return [n for n in ast.walk(fn) if isinstance(n, ast.Call)]


def _name(call: ast.Call) -> str:
    f = call.func
    if isinstance(f, ast.Name):
        return f.id
    if isinstance(f, ast.Attribute):
        return f.attr
    return ""


def _kw(call: ast.Call, name: str, default: Any = None) -> Any:
    for k in call.keywords:
        if k.arg == name:
            v = _lit(k.value)
            return default if v is None else v
    return default


def parse(src: str) -> TestModule:
    tree = ast.parse(src)
    out = TestModule()
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "DIFFERENTIAL" for t in node.targets):
            for k, row in enumerate(_lit(node.value)):
                args, env, dmap, defaults, expected = row
                out.rows.append(InvCase(test=f"test_differential_against_interpreter[{k}]", case_id=f"row {k}",
                                        argv=list(args), env=dict(env), default_map=dict(dmap or {}),
                                        defaults=dict(defaults), plain=False, expect=expected))
    for fn in [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")]:
        if fn.name == "test_differential_against_interpreter":
            continue
        cid = _case_id(fn)
        calls = _calls(fn)
        names = [_name(c) for c in calls]
        if "invoke" in names:
            inv = calls[names.index("invoke")]
            expect: Any
            if "expect_ok" in names:
                expect = _lit(calls[names.index("expect_ok")].args[1])
            elif "expect_error" in names:
                expect = _lit(calls[names.index("expect_error")].args[1])
            elif "expect_exit" in names:
                c = calls[names.index("expect_exit")]
                expect = ("exit", _lit(c.args[1]), _lit(c.args[2]))
            else:
                out.other.append(fn.name)
                continue
            out.invocations.append(InvCase(
                test=fn.name, case_id=cid, argv=list(_lit(inv.args[0])), env=dict(_kw(inv, "env", {}) or {}),
                default_map=dict(_kw(inv, "default_map", {}) or {}), defaults=dict(_kw(inv, "defaults", {}) or {}),
                plain=bool(_kw(inv, "plain", False)), expect=expect))
            continue
        if "get_help_record" in names:
            asserts = [n for n in ast.walk(fn) if isinstance(n, ast.Assert)]
            cmp = asserts[-1].test if asserts else None
            if not isinstance(cmp, ast.Compare):
                out.other.append(fn.name)
                continue
            expected = _lit(cmp.comparators[0])
            ctx = next((c for c in calls if _name(c) == "Context"), None)
            direct = fn.name.endswith("_direct")
            idx = None
            for n in ast.walk(fn):
                if isinstance(n, ast.Subscript) and isinstance(n.value, ast.Attribute) and n.value.attr == "params":
                    idx = _lit(n.slice)
            if direct:
                out.help.append(HelpTest(test=fn.name, case_id=cid, param_index=-1, show_default=None,
                                         default_map={}, expected=expected, direct=True))
                continue
            if ctx is None or idx is None:
                out.other.append(fn.name)
                continue
            out.help.append(HelpTest(test=fn.name, case_id=cid, param_index=idx,
                                     show_default=_kw(ctx, "show_default", None),
                                     default_map=dict(_kw(ctx, "default_map", {}) or {}), expected=expected))
            continue
        opt = next((c for c in calls if _name(c) == "Option"), None)
        if opt is not None and fn.name.startswith("test_declaration_"):
            raises = next((c for c in calls if _name(c) == "raises"), None)
            msg = None
            for n in ast.walk(fn):
                if isinstance(n, ast.Compare) and isinstance(n.comparators[0], ast.Constant):
                    msg = n.comparators[0].value
            out.decls.append(DeclTest(test=fn.name, case_id=cid, decls=list(_lit(opt.args[0])),
                                      attrs={k.arg: _lit(k.value) for k in opt.keywords},
                                      error_class=raises.args[0].id if raises is not None else None, message=msg))
            continue
        out.other.append(fn.name)
    return out
