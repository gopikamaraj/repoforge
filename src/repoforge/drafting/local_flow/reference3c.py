"""D, Step 3c: a smaller job for the model, more samples, clearer feedback.

- **Skeleton by code** (``plan_skeleton``): when the API is one function or method (new, changed, or
  gaining a parameter), code writes its ``def`` line from C1's signature (keeping the decorators of an
  existing function) and a docstring holding the rules and the public cases. The model returns only the
  body (``BodyDraft``), plus optional whole-block helper edits of other code. Code assembles the
  function and builds the patch as before. Anything else (a new class, ``@overload`` stubs, several
  functions) falls back to whole-block edits.
- **Best-of-N, then repair from the best** (``draft_reference_v2``): N candidates are drafted and run on
  the public cases; when none passes all of them, up to 5 repair rounds start from the candidate that
  passes the most (ties: the smaller diff), showing the model that candidate's own code.
- **Clearer feedback**: for string or bytes results the expected and actual values are shown with
  whitespace made visible and the first differing position.
"""

from __future__ import annotations

import ast
import json
import re
import textwrap
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from repoforge.drafting.local_flow.models import ApiDraft, BodyDraft, CodeDraft
from repoforge.drafting.local_flow.reference import (REPAIR_ROUNDS, STALL_ROUNDS, RefResult, changed_size,
                                                     patch_import_problems)
from repoforge.drafting.local_flow.render import Case, failure_facts, render_module
from repoforge.drafting.local_flow.step import TEMPERATURE_RETRY, TEMPERATURE_SAMPLE, StepRunner
from repoforge.generation.edits import (EditError, InsertAfterSymbol, ReplaceSymbol, Tree, apply_edits,
                                        ensure_exports, unified_diff)
from repoforge.generation.pipeline import import_error_excerpt


# --- skeleton ---------------------------------------------------------------------------------

@dataclass
class Skeleton:
    path: str
    op: str  # "replace_symbol" (existing function) | "insert_after_symbol" (new function)
    symbol: str  # the symbol replaced, or the one the new function goes after
    head: str  # decorators + def line, at column 0
    doc: str
    name: str

    def view(self) -> str:
        """What the model sees: the function with a placeholder where the body goes."""
        return f"# {self.path}\n{self.head}\n{textwrap.indent(_docstring(self.doc), '    ')}\n    <BODY>\n"


def _docstring(doc: str) -> str:
    return '"""' + doc.replace('"""', "'''").strip() + '\n"""'


def _defs(text: str) -> dict[str, ast.AST]:
    out: dict[str, ast.AST] = {}
    for n in ast.parse(text).body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out.setdefault(n.name, n)
        elif isinstance(n, ast.ClassDef):
            out.setdefault(n.name, n)
            for m in n.body:
                if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    out.setdefault(f"{n.name}.{m.name}", m)
    return out


def _overloaded(text: str, name: str) -> bool:
    last = name.split(".")[-1]
    return bool(re.search(rf"@(?:t\.|typing\.)?overload\s*\n\s*def {re.escape(last)}\b", text))


def plan_skeleton(api: ApiDraft, base: Path, study: dict[str, Any], anchor_paths: list[str],
                  anchor_symbols: list[str], rules_text: list[str], examples: list[str]) -> Skeleton | None:
    items = [it for it in api.items if it.kind in ("function", "method", "parameter")]
    if not items or len(items) != len(api.items):
        return None
    names = {it.name.partition("(")[0] for it in items}
    if len(names) != 1:
        return None
    dotted = names.pop()
    sig = next((it.signature.strip() for it in items if it.signature.strip().startswith(("def ", "async def "))), None)
    if sig is None:
        return None
    sig = sig.rstrip(":").rstrip() + ":"
    try:
        node = ast.parse(sig + "\n    ...").body[0]
    except SyntaxError:
        return None
    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) or node.name != dotted.split(".")[-1]:
        return None
    parts = dotted.split(".")[1:]
    wanted = ".".join(parts[-2:]) if len(parts) >= 2 else parts[0]  # 'Class.meth' or 'func'
    doc = (items[0].summary.strip() or node.name) + "\n\nRules:\n" + "\n".join(f"- {r}" for r in rules_text)
    if examples:
        doc += "\n\nExamples:\n" + "\n".join(f"- {e}" for e in examples)
    paths = [m["path"] for m in study["api"].values() if m.get("path")]
    preferred = [p for p in paths if parts[:-1] and p.endswith("/" + "/".join(parts[:-1]) + ".py")]
    for path in [*preferred, *anchor_paths, *paths]:
        text = (base / path).read_text(encoding="utf-8") if (base / path).is_file() else None
        if text is None:
            continue
        defs = _defs(text)
        if len(parts) >= 2 and wanted in defs and "." in wanted:
            key = wanted  # Class.method
        elif parts[-1] in defs and (len(parts) == 1 or path in preferred):
            key = parts[-1]  # a function, optionally module-qualified ('pkg.mod.func')
        else:
            continue
        if _overloaded(text, key):
            return None
        fn = defs[key]
        if isinstance(fn, ast.ClassDef):
            return None
        decos = [ast.get_source_segment(text, d) for d in getattr(fn, "decorator_list", [])]
        head = "\n".join([*(f"@{d}" for d in decos if d), sig])
        return Skeleton(path=path, op="replace_symbol", symbol=key, head=head, doc=doc, name=node.name)
    # a new function: next to the first anchor of the idea (a new method: after its class's last method)
    if not anchor_paths:
        return None
    path = anchor_paths[0]
    text = (base / path).read_text(encoding="utf-8")
    defs = _defs(text)
    if len(parts) >= 2 and parts[-2] in defs and isinstance(defs[parts[-2]], ast.ClassDef):
        cls = defs[parts[-2]]
        methods = [m.name for m in cls.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))]
        if not methods:
            return None
        return Skeleton(path=path, op="insert_after_symbol", symbol=f"{cls.name}.{methods[-1]}", head=sig, doc=doc,
                        name=node.name)
    top = next((s.split(".")[0] for s in anchor_symbols if s.split(".")[0] in defs), None)
    if top is None:
        return None
    return Skeleton(path=path, op="insert_after_symbol", symbol=top, head=sig, doc=doc, name=node.name)


def assemble(sk: Skeleton, body: str) -> str:
    """The whole function from the skeleton and the model's body. A body that repeats the def line (and the
    docstring) is unwrapped first."""
    b = textwrap.dedent(body).strip("\n")
    try:
        mod = ast.parse(b)
        if len(mod.body) == 1 and isinstance(mod.body[0], (ast.FunctionDef, ast.AsyncFunctionDef)) \
                and mod.body[0].name == sk.name:
            stmts = mod.body[0].body
            if stmts and isinstance(stmts[0], ast.Expr) and isinstance(getattr(stmts[0], "value", None), ast.Constant) \
                    and isinstance(stmts[0].value.value, str) and len(stmts) > 1:
                stmts = stmts[1:]
            src_lines = b.split("\n")
            first, last = stmts[0].lineno, stmts[-1].end_lineno or stmts[-1].lineno
            b = textwrap.dedent("\n".join(src_lines[first - 1 : last]))
    except SyntaxError:
        pass
    return f"{sk.head}\n{textwrap.indent(_docstring(sk.doc), '    ')}\n{textwrap.indent(b or 'pass', '    ')}\n"


def skeleton_edits(sk: Skeleton, draft: BodyDraft) -> list[Any]:
    whole = assemble(sk, draft.body)
    main = (ReplaceSymbol(op="replace_symbol", path=sk.path, symbol=sk.symbol, new=whole) if sk.op == "replace_symbol"
            else InsertAfterSymbol(op="insert_after_symbol", path=sk.path, symbol=sk.symbol, new=whole))
    return [main, *draft.helpers]


# --- feedback -----------------------------------------------------------------------------------

def visible(s: str) -> str:
    return s.replace(" ", "·").replace("\t", "→").replace("\n", "↵")


_GOT = re.compile(r"got (.+?)(?:\nassert\b|\Z)", re.DOTALL)


def whitespace_detail(expected: str, actual_msg: str) -> str | None:
    """For a value case: expected and actual with whitespace shown and the first differing position; for
    other values both reprs. None when the values cannot be read back."""
    try:
        e = ast.literal_eval(expected)
    except (ValueError, SyntaxError):
        return None
    m = _GOT.search(actual_msg)
    if not m:
        return None
    try:
        a = ast.literal_eval(m.group(1).strip())
    except (ValueError, SyntaxError):
        return f"expected repr {e!r}; actual repr {m.group(1).strip()[:300]}"
    if isinstance(e, bytes) and isinstance(a, bytes):
        e, a = e.decode("latin-1"), a.decode("latin-1")
    if isinstance(e, str) and isinstance(a, str):
        i = next((k for k, (x, y) in enumerate(zip(e, a)) if x != y), min(len(e), len(a)))
        return (f"expected (whitespace shown): {visible(e)}\n  actual   (whitespace shown): {visible(a)}\n"
                f"  first difference at index {i}: expected {e[i:i + 1]!r}, got {a[i:i + 1]!r}"
                + (f" (lengths {len(e)} and {len(a)})" if len(e) != len(a) else ""))
    return f"expected repr {e!r}; actual repr {a!r}"


def describe(facts: list[dict[str, Any]], show_whitespace: bool) -> str:
    lines = []
    for f in facts[:4]:
        line = (f"- {f['case']} (rule {f['rule']}): input {f['input']}; expected {f['expected']}; "
                f"actual: {f['actual']}")
        if show_whitespace:
            d = whitespace_detail(str(f["expected"]), str(f["actual"]))
            if d:
                line += "\n  " + d
        lines.append(line)
    return "\n".join(lines)


# --- best-of-N, repair from the best --------------------------------------------------------------

@dataclass
class _Eval:
    k: int
    parsed: Any
    problems: list[str]
    facts: list[dict[str, Any]]
    patch: bytes
    tree: Tree | None
    added: list[str]
    passed: int

    @property
    def ok(self) -> bool:
        return not self.problems and not self.facts

    def key(self) -> tuple[int, int]:
        return (self.passed, -changed_size(self.patch) if self.patch else 0)


def draft_reference_v2(*, runner: StepRunner, fields: dict[str, Any], base: Path, editable: tuple[str, ...],
                       export_names: list[str], public: list[Case], checker: Any, adapter: Any, pkg: str,
                       importable: dict[str, list[str]], new_idents: set[str], pin_names: dict[str, set[str]],
                       label: str, best_of: int, skeleton: Skeleton | None, show_whitespace: bool) -> RefResult:
    harness = render_module(public, adapter, pkg, importable, new_idents, title="public cases")
    step, output = ("D-body", BodyDraft) if skeleton else ("D-reference", CodeDraft)
    res = RefResult(ok=False)
    base_fields = {**fields, **({"skeleton": skeleton.view()} if skeleton else {})}
    n = 0

    def evaluate(k: int, parsed: Any, err: str | None) -> _Eval:
        nonlocal n
        n += 1
        problems: list[str] = [err] if err else []
        patch, tree, added = b"", None, []
        if not problems:
            tree = Tree(base)
            try:
                apply_edits(tree, skeleton_edits(skeleton, parsed) if skeleton else parsed.edits, editable)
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
            run = checker.run(f"{label}-d{k}-{n}", patch, harness)
            if not run.applied:
                problems.append(f"the patch does not apply: {run.apply_error[:300]}")
            elif run.collection_errors or not run.tests:
                problems.append("with your edits the package fails to import:\n" + import_error_excerpt(run.output_tail))
            else:
                facts = failure_facts(run.tests, public)
        passed = -1 if problems else len(public) - len(facts)
        return _Eval(k, parsed, problems, facts, patch, tree, added, passed)

    def previous(e: _Eval) -> str:
        if e.parsed is None:
            return ""
        if skeleton:
            return textwrap.dedent(e.parsed.body).strip("\n")
        return json.dumps([x.model_dump() for x in e.parsed.edits], indent=1, ensure_ascii=False)

    def log(summary: dict[str, Any], e: _Eval, tr: int, phase: str) -> None:
        runner._log({**summary, "gap": "D", "try": tr, "ok": e.ok, "problems": e.problems[:6], "phase": phase,
                     "public_failures": [f["case"] for f in e.facts], "public_passed": e.passed,
                     "skeleton": bool(skeleton)})

    evals: list[_Eval] = []
    for k in range(best_of):
        temperature = 0.0 if k == 0 else TEMPERATURE_SAMPLE
        parsed, err, summary = runner.call(step, base_fields, output, candidate=k, temperature=temperature)
        res.calls += 1
        e = evaluate(k, parsed, err)
        log(summary, e, 1, "sample")
        evals.append(e)
    passing = [e for e in evals if e.ok]
    if not passing:
        best = max(evals, key=lambda e: e.key())
        prev_sig: tuple[Any, ...] | None = None
        same = 0
        for rnd in range(1, REPAIR_ROUNDS + 1):
            if best.facts:
                feedback = ((fields.get("feedback") or "") + "\n\nYour implementation (in <previous>) fails these public "
                            "examples (input, expected, actual). Fix it:\n" + describe(best.facts, show_whitespace)).strip()
                error = None
            else:
                feedback = fields.get("feedback")
                error = ("Your previous answer (in <previous>) was rejected by automatic checks. Fix exactly these "
                         "problems:\n" + "\n".join(f"- {x}" for x in best.problems[:6]))
            parsed, err, summary = runner.call(step, {**base_fields, "feedback": feedback, "previous": previous(best)},
                                               output, candidate=best.k, temperature=TEMPERATURE_RETRY, error=error)
            res.calls += 1
            e = evaluate(best.k, parsed, err)
            log(summary, e, rnd + 1, "repair")
            if e.ok:
                passing.append(e)
                break
            if e.key() >= best.key():
                best = e
            sig = tuple(sorted((f["case"], f["actual"][:300]) for f in e.facts))
            same = same + 1 if (e.facts and sig == prev_sig) else 0
            prev_sig = sig if e.facts else None
            if same >= STALL_ROUNDS:
                break
        if not passing:
            for f in best.facts:
                s = res.stuck.setdefault(f["case"], {"actual": f["actual"], "candidates": 0})
                s["actual"], s["candidates"] = f["actual"], s["candidates"] + 1
            res.error = "; ".join((best.problems or [f"{f['case']}: {f['actual'][:200]}" for f in best.facts])[:3])
    res.candidates = [{"candidate": e.k, "ok": e.ok, "public_passed": e.passed,
                       "size": changed_size(e.patch) if e.patch else None} for e in evals]
    if passing:
        win = min(passing, key=lambda e: (changed_size(e.patch), e.k))
        res.ok, res.patch, res.tree, res.exports, res.size = True, win.patch, win.tree, win.added, changed_size(win.patch)
    return res
