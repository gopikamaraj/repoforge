"""Gate A calibration: the interpreter must reproduce every case of an item's case table.

A case is ``{"id", "setup", "expr", "expect": {"value": <Python literal text>}}``: ``setup`` may only bind names to
literals (``x = [...]; y = 3``); ``expr`` must be one call of the spec's function whose arguments are literals or
those names. Anything else is outside calibration and counted as a disagreement of class ``unparsed``.

Repo-agnostic: the function is matched by its name, not by a module path or library.
"""

from __future__ import annotations

import ast
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from repoforge.ir.function import BindError, FunctionSpec, Unsupported, call


class Unparsed(Exception):
    pass


@dataclass
class CaseResult:
    id: str
    ok: bool
    expected: Any
    got: Any
    error: str | None = None


def _literal(node: ast.AST, env: dict[str, Any]) -> Any:
    if isinstance(node, ast.Name):
        if node.id not in env:
            raise Unparsed(f"name {node.id!r} is not bound by the setup")
        return env[node.id]
    try:
        return ast.literal_eval(node)
    except ValueError as e:
        raise Unparsed(f"not a literal: {ast.unparse(node)}") from e


def parse_case(case: dict[str, Any], fn_name: str) -> tuple[tuple[Any, ...], dict[str, Any], Any]:
    env: dict[str, Any] = {}
    if case.get("setup", "").strip():
        for st in ast.parse(case["setup"]).body:
            if not (isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Name)):
                raise Unparsed(f"setup statement is not `name = literal`: {ast.unparse(st)}")
            env[st.targets[0].id] = _literal(st.value, env)
    tree = ast.parse(case["expr"].strip(), mode="eval").body
    if not isinstance(tree, ast.Call):
        raise Unparsed("expr is not a call")
    callee = tree.func.attr if isinstance(tree.func, ast.Attribute) else getattr(tree.func, "id", None)
    if callee != fn_name:
        raise Unparsed(f"expr calls {callee!r}, not {fn_name!r}")
    if any(isinstance(a, ast.Starred) for a in tree.args) or any(k.arg is None for k in tree.keywords):
        raise Unparsed("star arguments")
    args = tuple(_literal(a, env) for a in tree.args)
    kwargs = {k.arg: _literal(k.value, env) for k in tree.keywords}
    exp = case["expect"]
    if set(exp) != {"value"}:
        raise Unparsed(f"expectation kind {sorted(exp)} (only returned values are calibrated)")
    return args, kwargs, ast.literal_eval(exp["value"])


def run_case(spec: FunctionSpec, case: dict[str, Any]) -> CaseResult:
    try:
        args, kwargs, expected = parse_case(case, spec.name)
    except (Unparsed, SyntaxError, ValueError) as e:
        return CaseResult(case["id"], False, None, None, f"unparsed: {e}")
    try:
        got = call(spec, args, kwargs)
    except (BindError, Unsupported) as e:
        return CaseResult(case["id"], False, expected, None, f"{type(e).__name__}: {e}")
    return CaseResult(case["id"], got == expected, expected, got)


def calibrate(spec: FunctionSpec, cases: list[dict[str, Any]]) -> dict[str, Any]:
    rs = [run_case(spec, c) for c in cases]
    n_ok = sum(r.ok for r in rs)
    return {"spec": spec.id, "cases": len(rs), "agree": n_ok, "agreement": (n_ok / len(rs)) if rs else 0.0,
            "results": [asdict(r) for r in rs]}


def load_spec(p: Path) -> FunctionSpec:
    return FunctionSpec.model_validate(json.loads(p.read_text(encoding="utf-8")))


def load_cases(p: Path) -> list[dict[str, Any]]:
    d = json.loads(p.read_text(encoding="utf-8"))
    return d["cases"] if isinstance(d, dict) else d
