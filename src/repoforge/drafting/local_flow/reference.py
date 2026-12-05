"""D. Reference implementation (best-of-3, each with a fast self-check and up to 5 repair rounds).

Input: the API, the rules, the PUBLIC cases, the anchor source and the API facts. Never the hidden
cases or the tests. Output: whole replacement blocks; code builds the patch with difflib.

Fast checks, in order: the edits apply; the result compiles; new imports resolve at the pin; then a
public-case harness (code renders the public cases into a tiny test module) runs against the patched
tree in Docker. A repair round feeds back only the failing public case's input, expected and actual.
Among candidates that pass every public case, the smallest diff wins.
"""

from __future__ import annotations

import ast
import difflib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from repoforge.drafting.local_flow.models import CodeDraft
from repoforge.drafting.local_flow.render import Case, failure_facts, render_module
from repoforge.drafting.local_flow.step import StepRunner, TEMPERATURE_RETRY, TEMPERATURE_SAMPLE
from repoforge.generation.edits import EditError, Tree, apply_edits, ensure_exports, unified_diff
from repoforge.generation.pipeline import import_error_excerpt

REPAIR_ROUNDS = 5
STALL_ROUNDS = 2  # stop repairing a candidate after 3 rounds with identical public failures


def _module_names(tree: Tree, source_root: str, module: str) -> set[str] | None:
    """Top-level names of a package module as it is at the pin, or None if it has no file."""
    base = f"{source_root}/{module.replace('.', '/')}"
    for rel in (f"{base}.py", f"{base}/__init__.py"):
        text = tree.original(rel)
        if text is not None:
            try:
                body = ast.parse(text).body
            except SyntaxError:
                return set()
            names: set[str] = set()
            for n in body:
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    names.add(n.name)
                elif isinstance(n, ast.Assign):
                    names |= {t.id for t in n.targets if isinstance(t, ast.Name)}
                elif isinstance(n, (ast.Import, ast.ImportFrom)):
                    names |= {a.asname or a.name.split(".")[0] for a in n.names}
            return names
    return None


def patch_import_problems(tree: Tree, pkg: str, source_root: str, pin_names: dict[str, set[str]]) -> list[str]:
    """New import lines in changed files must name modules and names that exist at the pin, or that
    the patch itself defines."""
    p: list[str] = []
    defined: dict[str, set[str]] = {}
    for rel, text in tree.changed.items():
        if rel.endswith(".py"):
            mod = rel[len(source_root) + 1 : -3].replace("/", ".").removesuffix(".__init__")
            try:
                body = ast.parse(text).body
            except SyntaxError:
                continue
            defined[mod] = {n.name for n in body if isinstance(n, (ast.FunctionDef, ast.ClassDef))} | {
                t.id for n in body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
    for rel, text in sorted(tree.changed.items()):
        if not rel.endswith(".py"):
            continue
        old = {ln.strip() for ln in (tree.original(rel) or "").split("\n")}  # an import inside a function is indented
        mod = rel[len(source_root) + 1 : -3].replace("/", ".")
        package = mod.rsplit(".", 1)[0] if not mod.endswith(".__init__") else mod.removesuffix(".__init__")
        try:
            body = ast.parse(text).body
        except SyntaxError:
            continue
        for node in ast.walk(ast.Module(body=body, type_ignores=[])):
            if not isinstance(node, ast.ImportFrom):
                continue
            line = ast.get_source_segment(text, node) or ""
            if line.split("\n")[0].strip() in old:
                continue
            if node.level:
                base = package.split(".")
                base = base[: len(base) - (node.level - 1)] if node.level > 1 else base
                target = ".".join([*base, *(node.module.split(".") if node.module else [])])
            else:
                target = node.module or ""
            if target.split(".")[0] != pkg:
                continue
            on_disk = _module_names(tree, source_root, target)  # private modules are not in the API study
            known = pin_names.get(target, set()) | defined.get(target, set()) | (on_disk or set())
            if target != pkg and target not in pin_names and target not in defined and on_disk is None:
                p.append(f"{rel}: 'from {'.' * node.level}{node.module or ''} import ...': module {target} does not exist")
                continue
            for a in node.names:
                if a.name != "*" and a.name not in known and f"{target}.{a.name}" not in pin_names:
                    p.append(f"{rel}: '{line.strip()}': {target}.{a.name} does not exist at the pin or in the patch")
    return p


def changed_size(patch: bytes) -> int:
    return sum(1 for ln in patch.decode("utf-8", "replace").splitlines()
               if ln[:1] in "+-" and not ln.startswith(("+++", "---")) and ln[1:].strip())


@dataclass
class RefResult:
    ok: bool
    patch: bytes = b""
    tree: Tree | None = None
    exports: list[str] = field(default_factory=list)
    size: int = 0
    candidates: list[dict[str, Any]] = field(default_factory=list)
    error: str = ""
    calls: int = 0
    # public cases that kept failing with the same actual result while the model repaired (case id ->
    # last actual, candidates): the case itself may be wrong, which only arbitration can settle
    stuck: dict[str, dict[str, Any]] = field(default_factory=dict)


def draft_reference(*, runner: StepRunner, fields: dict[str, Any], base: Path, editable: tuple[str, ...],
                    export_names: list[str], public: list[Case], checker: Any, adapter: Any, pkg: str,
                    importable: dict[str, list[str]], new_idents: set[str], pin_names: dict[str, set[str]],
                    label: str, best_of: int = 3) -> RefResult:
    harness = render_module(public, adapter, pkg, importable, new_idents, title="public cases")
    res = RefResult(ok=False)
    passing: list[tuple[int, int, bytes, Tree, list[str]]] = []
    for k in range(best_of):
        error: str | None = None
        feedback = fields.get("feedback")
        prev_sig: tuple[tuple[str, str], ...] | None = None
        same = 0
        for rnd in range(REPAIR_ROUNDS + 1):
            temperature = 0.0 if (k == 0 and rnd == 0) else (TEMPERATURE_SAMPLE if rnd == 0 else TEMPERATURE_RETRY)
            parsed, err, summary = runner.call("D-reference", {**fields, "feedback": feedback}, CodeDraft,
                                               candidate=k, temperature=temperature, error=error)
            res.calls += 1
            problems: list[str] = [err] if err else []
            patch, tree, added = b"", None, []
            if not problems:
                tree = Tree(base)
                try:
                    apply_edits(tree, parsed.edits, editable)
                    added = ensure_exports(tree, editable[0], export_names) if export_names else []
                    patch = unified_diff(tree)
                except EditError as exc:
                    problems.append(str(exc))
                if not problems and not patch.strip():
                    problems.append("the edits change nothing")
                if not problems:
                    problems += patch_import_problems(tree, pkg, adapter.source_root, pin_names)
            facts: list[dict[str, Any]] = []
            if not problems:
                run = checker.run(f"{label}-d{k}-{rnd}", patch, harness)
                if not run.applied:
                    problems.append(f"the patch does not apply: {run.apply_error[:300]}")
                elif run.collection_errors or not run.tests:
                    problems.append("with your edits the package fails to import:\n" + import_error_excerpt(run.output_tail))
                else:
                    facts = failure_facts(run.tests, public)
            ok = not problems and not facts
            runner._log({**summary, "gap": "D", "try": rnd + 1, "ok": ok, "problems": problems[:6],
                         "public_failures": [f["case"] for f in facts]})
            if ok:
                passing.append((changed_size(patch), k, patch, tree, added))  # type: ignore[arg-type]
                res.candidates.append({"candidate": k, "rounds": rnd + 1, "ok": True, "size": changed_size(patch)})
                break
            if facts:
                sig = tuple(sorted((f["case"], f["actual"][:300]) for f in facts))
                same = same + 1 if sig == prev_sig else 0
                prev_sig = sig
                if same >= STALL_ROUNDS:
                    # the same public cases fail with the same actual values round after round
                    for f in facts:
                        s = res.stuck.setdefault(f["case"], {"actual": f["actual"], "candidates": 0})
                        s["actual"], s["candidates"] = f["actual"], s["candidates"] + 1
                    res.error = "; ".join(f"{f['case']}: {f['actual'][:200]}" for f in facts[:3])
                    res.candidates.append({"candidate": k, "rounds": rnd + 1, "ok": False, "stalled": True,
                                           "error": res.error[:300]})
                    break
                error = None
                feedback = ((fields.get("feedback") or "") + "\n\nYour implementation fails these public examples "
                            "(input, expected, actual). Fix the implementation:\n"
                            + "\n".join(f"- {f['case']} (rule {f['rule']}): input {f['input']}; expected {f['expected']}; "
                                        f"actual: {f['actual']}" for f in facts[:4])).strip()
            else:
                error = ("Your previous answer was rejected by automatic checks. Fix exactly these problems:\n"
                         + "\n".join(f"- {x}" for x in problems[:6]))
            res.error = "; ".join((problems or [f"{f['case']}: {f['actual'][:200]}" for f in facts])[:3])
        else:
            res.candidates.append({"candidate": k, "rounds": REPAIR_ROUNDS + 1, "ok": False, "error": res.error[:300]})
    if passing:
        size, _, patch, tree, added = min(passing, key=lambda x: (x[0], x[1]))
        res.ok, res.patch, res.tree, res.exports, res.size = True, patch, tree, added, size
    return res


def reference_source(tree: Tree) -> str:
    """Exact post-reference source of every symbol the reference changed (for F1)."""
    from repoforge.generation.edits import changed_symbols, symbol_source

    chunks = []
    for rel, syms in changed_symbols(tree).items():
        text = tree.read(rel)
        parts = []
        for s in syms:
            try:
                parts.append(f"# --- {s} ---\n{symbol_source(text, s)}")
            except (EditError, StopIteration):
                continue
        if parts:
            chunks.append(f"### {rel}\n```python\n" + "\n\n".join(parts) + "\n```")
    return "\n\n".join(chunks)


def diff_lines(a: str, b: str) -> int:
    return sum(1 for ln in difflib.unified_diff(a.splitlines(), b.splitlines(), lineterm="")
               if ln[:1] in "+-" and not ln.startswith(("+++", "---")))
