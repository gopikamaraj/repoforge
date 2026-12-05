"""F. Wrong patches: targeted (model, one rule each) and mechanical (code: mutants of the reference).

F1: for each rule the model sees the reference's changed functions and that ONE rule (never the
tests) and writes a plausible implementation that breaks exactly that rule. Checks: applies,
compiles, differs from the reference, fails at least one feature test with an assertion. A targeted
patch that passes every test is a gap in the tests: its rule id (never its code) goes back to C3.

F2: mutants of the lines the reference adds, ported from the overnight mutation tool
(``scripts/overnight/mutate.py``: comparison swaps, +/-1 on integers, boolean swaps, negated
conditions, a statement replaced by ``pass``, ``return X`` -> ``return None``), deduplicated,
compiled, chosen round-robin across operator kinds; up to 3 that fail a feature test are kept.
"""

from __future__ import annotations

import ast
import copy
import difflib
from dataclasses import dataclass, field
from typing import Any

from repoforge.drafting.local_flow.models import WrongDraft
from repoforge.drafting.local_flow.step import StepRunner
from repoforge.generation import checks
from repoforge.generation.edits import EditError, Tree, apply_edits, unified_diff

CMP_SWAP = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq,
            ast.NotEq: ast.Eq, ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is}
CMP_SYM = {ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">=", ast.Eq: "==", ast.NotEq: "!=",
           ast.In: "in", ast.NotIn: "not in", ast.Is: "is", ast.IsNot: "is not"}
MAX_MUTANT_RUNS = 12


@dataclass
class WrongPatch:
    id: str
    kind: str  # targeted | mechanical
    rule: str
    breaks: str
    patch: bytes
    failing: list[str] = field(default_factory=list)  # assertion failures, from the actual run

    def contract_entry(self, tests: str) -> dict[str, Any]:
        on_rule = sorted(set(self.failing) & checks.rule_tests(tests, self.rule)) if self.rule != "*" else []
        return {"id": self.id, "path": f"wrong/{self.id}.diff", "breaks": self.breaks,
                "expect_failing": (on_rule or sorted(self.failing))[:6], "patch": self.patch}


def _assertion_failures(run: Any) -> list[str]:
    return sorted(n for n, t in run.failing().items() if t[1] == "ASSERTION")


# --- F1 targeted -----------------------------------------------------------------------------

def targeted(*, runner: StepRunner, rule: Any, other_rules: list[Any], ref_tree: Tree, ref_patch: bytes,
             ref_source: str, editable: tuple[str, ...], checker: Any, tests: str, label: str, candidate: int = 0
             ) -> tuple[WrongPatch | None, str, list[dict[str, Any]]]:
    """Returns (wrong patch or None, status, log). Status: caught | survived | failed. ``candidate`` > 0
    asks for another mistake on the same rule (sampled with seed + candidate)."""
    fields = {"rule": f"{rule.id} ({rule.kind}): given {rule.given}, when {rule.when}, then {rule.then}",
              "other_rules": [f"{r.id}: given {r.given}, when {r.when}, then {r.then}" for r in other_rules],
              "reference_source": ref_source}
    error: str | None = None
    log: list[dict[str, Any]] = []
    survivor: WrongPatch | None = None
    for t in range(1, 4):
        temperature = (0.0 if candidate == 0 else 0.7) if t == 1 else 0.4
        parsed, err, summary = runner.call("F1-wrong", fields, WrongDraft, candidate=candidate,
                                           temperature=temperature, error=error)
        problems = [err] if err else []
        patch = b""
        if not problems:
            tree = ref_tree.copy()
            try:
                apply_edits(tree, parsed.edits, editable)
                patch = unified_diff(tree)
            except EditError as exc:
                problems.append(str(exc))
            if not problems and patch == ref_patch:
                problems.append("the patch is identical to the reference: change the code so that it violates the rule")
        status = "failed"
        if not problems:
            run = checker.run(f"{label}-f1-{rule.id}-{t}", patch, tests)
            fails = _assertion_failures(run)
            if not run.applied or run.collection_errors:
                problems.append("the patch breaks the package import; keep the code importable and only get the rule wrong")
            elif fails:
                status = "caught"
                wp = WrongPatch(f"t-{rule.id.lower()}", "targeted", rule.id, f"{rule.id}: {parsed.mistake.strip()}",
                                patch, fails)
                runner._log({**summary, "gap": f"F1-{rule.id}", "try": t, "ok": True, "status": status,
                             "failing": fails[:8]})
                return wp, status, log
            elif not run.failing():
                status = "survived"
                survivor = WrongPatch("", "targeted", rule.id, f"{rule.id}: {parsed.mistake.strip()}", patch)
            else:
                problems.append("the patch makes the code crash instead of returning a wrong result; make a quiet, "
                                "plausible mistake that still runs")
        runner._log({**summary, "gap": f"F1-{rule.id}", "try": t, "ok": False, "status": status,
                     "problems": problems[:4]})
        if status == "survived":
            return survivor, status, log
        error = ("Your previous answer was rejected by automatic checks. Fix exactly these problems:\n"
                 + "\n".join(f"- {x}" for x in problems[:6]))
    return None, "failed", log


# --- F2 mechanical ---------------------------------------------------------------------------

@dataclass
class Mutant:
    kind: str
    file: str
    line: int
    description: str
    source: str


def _added_lines(old: str, new: str) -> set[int]:
    sm = difflib.SequenceMatcher(a=old.split("\n"), b=new.split("\n"), autojunk=False)
    return {j + 1 for tag, _a, _b, j1, j2 in sm.get_opcodes() if tag in ("replace", "insert") for j in range(j1, j2)}


def _annotation_ids(tree: ast.AST) -> set[int]:
    ids: set[int] = set()
    for node in ast.walk(tree):
        anns = []
        if isinstance(node, ast.arg) and node.annotation:
            anns.append(node.annotation)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.returns:
            anns.append(node.returns)
        if isinstance(node, ast.AnnAssign):
            anns.append(node.annotation)
        for a in anns:
            ids.update(id(n) for n in ast.walk(a))
    return ids


def _splice(src_lines: list[str], node: ast.AST, text: str) -> str:
    sl, sc, el, ec = node.lineno, node.col_offset, node.end_lineno, node.end_col_offset  # type: ignore[attr-defined]
    first, last = src_lines[sl - 1].encode(), src_lines[el - 1].encode()
    return "".join(src_lines[: sl - 1]) + first[:sc].decode() + text + last[ec:].decode() + "".join(src_lines[el:])


def mutant_candidates(rel: str, src: str, lines: set[int]) -> list[Mutant]:
    src_lines = src.splitlines(keepends=True)
    tree = ast.parse(src)
    skip = _annotation_ids(tree)
    found: list[Mutant] = []

    def inside(node: ast.AST) -> bool:
        return all(n in lines for n in range(node.lineno, node.end_lineno + 1))  # type: ignore[attr-defined]

    def add(kind: str, node: ast.AST, new_text: str, desc: str) -> None:
        found.append(Mutant(kind, rel, node.lineno, desc, _splice(src_lines, node, new_text)))  # type: ignore[attr-defined]

    for node in ast.walk(tree):
        if id(node) in skip or not hasattr(node, "lineno") or not inside(node):
            continue
        if isinstance(node, ast.Compare):
            for i, op in enumerate(node.ops):
                if type(op) in CMP_SWAP:
                    new = copy.deepcopy(node)
                    new.ops[i] = CMP_SWAP[type(op)]()
                    kind = "boundary" if type(op) in (ast.Lt, ast.LtE, ast.Gt, ast.GtE) else "comparison"
                    add(kind, node, f"({ast.unparse(new)})",
                        f"`{CMP_SYM[type(op)]}` -> `{CMP_SYM[CMP_SWAP[type(op)]]}` in `{ast.unparse(node)[:80]}`")
        elif isinstance(node, ast.Constant) and type(node.value) is int:
            for delta in (1, -1):
                add("boundary", node, f"({node.value + delta})", f"constant {node.value} -> {node.value + delta}")
        elif isinstance(node, ast.Constant) and type(node.value) is bool:
            add("boolean", node, str(not node.value), f"{node.value} -> {not node.value}")
        elif isinstance(node, ast.BoolOp):
            new = copy.deepcopy(node)
            new.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
            add("boolean", node, f"({ast.unparse(new)})",
                f"`{'and' if isinstance(node.op, ast.And) else 'or'}` swapped in `{ast.unparse(node)[:80]}`")
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            add("boolean", node, f"({ast.unparse(node.operand)})", f"`not` removed in `{ast.unparse(node)[:80]}`")
        if isinstance(node, (ast.If, ast.While, ast.Assert)) and inside(node.test):
            add("condition", node.test, f"(not ({ast.unparse(node.test)}))",
                f"condition negated: `{ast.unparse(node.test)[:80]}`")
        if isinstance(node, ast.Return) and node.value is not None and not (
                isinstance(node.value, ast.Constant) and node.value.value is None):
            add("return", node, "return None", f"`{ast.unparse(node)[:80]}` -> `return None`")
        if isinstance(node, (ast.Expr, ast.Assign, ast.AugAssign, ast.AnnAssign, ast.Raise)):
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
                continue  # docstring
            add("statement", node, "pass", f"statement removed: `{ast.unparse(node).splitlines()[0][:80]}`")
    return found


def select_mutants(found: list[Mutant], limit: int = MAX_MUTANT_RUNS) -> list[Mutant]:
    seen: set[str] = set()
    valid: list[Mutant] = []
    for m in sorted(found, key=lambda m: (m.file, m.line, m.kind, m.description)):
        if m.source in seen:
            continue
        try:
            compile(m.source, m.file, "exec")
        except SyntaxError:
            continue
        seen.add(m.source)
        valid.append(m)
    by_kind: dict[str, list[Mutant]] = {}
    for m in valid:
        by_kind.setdefault(m.kind, []).append(m)
    chosen: list[Mutant] = []
    while len(chosen) < limit and any(by_kind.values()):
        for kind in sorted(by_kind):
            if by_kind[kind] and len(chosen) < limit:
                chosen.append(by_kind[kind].pop(0))
    return chosen


def mechanical(*, ref_tree: Tree, checker: Any, tests: str, label: str, keep: int = 3) -> tuple[list[WrongPatch], list[dict[str, Any]]]:
    found: list[Mutant] = []
    for rel in sorted(ref_tree.changed):
        if rel.endswith(".py"):
            new = ref_tree.changed[rel]
            found += mutant_candidates(rel, new, _added_lines(ref_tree.original(rel) or "", new))
    kept: list[WrongPatch] = []
    log: list[dict[str, Any]] = []
    for i, m in enumerate(select_mutants(found), 1):
        if len(kept) >= keep:
            break
        tree = ref_tree.copy()
        tree.write(m.file, m.source)
        patch = unified_diff(tree)
        run = checker.run(f"{label}-f2-m{i:02d}", patch, tests)
        fails = _assertion_failures(run) if run.applied and not run.collection_errors else []
        log.append({"mutant": i, "kind": m.kind, "where": f"{m.file}:{m.line}", "change": m.description,
                    "result": "killed" if fails else ("crash/import" if run.failing() or run.collection_errors
                                                      else "survived (possibly equivalent)")})
        if fails:
            kept.append(WrongPatch(f"m-{m.kind}-{len(kept) + 1}", "mechanical", "*",
                                   f"mechanical mutant ({m.kind}): {m.description} at {m.file}:{m.line}", patch, fails))
    return kept, log
