"""C. The spec, field by field: C1 API, C2 rules, C3 cases (the oracle table), C4 instruction, contract.

The model fills C1-C3, each checked by the functions here. C4 and the contract are code only: the
instruction is rendered from a template with the public cases, so hidden cases cannot leak into it.
"""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from repoforge.drafting.local_flow.models import ApiDraft, CaseItem, Idea, RulesDraft
from repoforge.drafting.local_flow.render import Case, case_problems
from repoforge.generation import checks
from repoforge.generation.pipeline import _toml_str, contract_toml
from repoforge.generation.roles import KINDS_FOR_RULE

VAGUE = re.compile(r"\b(appropriate(ly)?|should handle|etc\.?|properly|correctly|reasonabl[ey]|as expected|gracefully|"
                   r"suitable|some kind of|and so on|various|meaningful|sensible|user[- ]friendly)\b", re.IGNORECASE)
LITERAL = re.compile(r"`[^`]+`|'[^']*'|\"[^\"]*\"|\b\d+(\.\d+)?\b|\b(True|False|None)\b|\b[A-Z]\w*(Error|Exception)\b")


# --- C1 API --------------------------------------------------------------------------------

def _sig_tree(signature: str) -> ast.AST | None:
    s = signature.strip().rstrip(":").strip()
    try:
        node = ast.parse(s + ":\n    ...").body[0]
    except SyntaxError:
        return None
    return node if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) else None


def _params(node: ast.AST) -> set[str]:
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        a = node.args
        return {x.arg for x in (*a.posonlyargs, *a.args, *a.kwonlyargs)}
    return set()


def api_problems(api: ApiDraft, idea: Idea, study: dict[str, Any]) -> list[str]:
    pkg = study["module"]
    pin = checks.pin_import_names(study)
    p: list[str] = []
    for i, item in enumerate(api.items, 1):
        node = _sig_tree(item.signature)
        if node is None:
            p.append(f"item {i}: signature {item.signature!r} is not a Python 'def ...' or 'class ...' line")
            continue
        last = item.name.partition("(")[0].split(".")[-1]
        if node.name != last:
            p.append(f"item {i}: the signature defines {node.name!r} but name ends with {last!r}")
        if not item.name.startswith(pkg + "."):
            p.append(f"item {i}: name must be an importable path starting with {pkg}.")
    for n in idea.new_names:
        owner, last, params = checks._split_new(n)
        if params:
            fn = ".".join(owner)
            match = [it for it in api.items if it.name.partition("(")[0] == fn]
            if not match:
                p.append(f"the new parameter(s) {params} of {fn} need an item named {fn!r} with the full new signature")
            for it in match:
                node = _sig_tree(it.signature)
                missing = [x for x in params if node is not None and x not in _params(node)]
                if missing:
                    p.append(f"the signature of {fn} must include the new parameter(s) {missing}")
        elif last and not any(it.name.partition("(")[0].split(".")[-1] == last for it in api.items):
            p.append(f"the new name {n!r} needs an item (its full signature)")
    for n in idea.changed_names:
        if not any(it.name.partition("(")[0] == n.partition("(")[0] for it in api.items):
            p.append(f"the changed name {n!r} needs an item with its signature")
    return p + checks.owner_problems(idea.new_names, pkg, pin)


# --- C2 rules ------------------------------------------------------------------------------

def rules_problems(rules: RulesDraft, brief: dict[str, Any]) -> list[str]:
    cell = brief["cell"]
    p: list[str] = []
    ids = [r.id for r in rules.rules]
    if ids != [f"R{i}" for i in range(1, cell["rule_count"] + 1)]:
        p.append(f"write exactly {cell['rule_count']} rule(s) with ids "
                 f"{[f'R{i}' for i in range(1, cell['rule_count'] + 1)]}, got {ids}")
    if cell["rule_kind"] not in {r.kind for r in rules.rules}:
        p.append(f"at least one rule must have kind {cell['rule_kind']!r}")
    for r in rules.rules:
        for part in ("given", "when", "then"):
            m = VAGUE.search(getattr(r, part))
            if m:
                p.append(f"{r.id}.{part} uses the vague word {m.group(0)!r}; state exactly what happens")
        if not LITERAL.search(r.then):
            p.append(f"{r.id}.then must contain a concrete literal: an exact value in quotes or backticks, a number, "
                     "True/False/None, or an exception type such as ValueError")
        if checks._LEAK.search(f"{r.given} {r.when} {r.then}"):
            p.append(f"{r.id} mentions tests; describe behaviour only")
    return p


def rule_literals(text: str) -> set[str]:
    out = set()
    for m in LITERAL.finditer(text):
        tok = m.group(0)
        out.add(tok.strip("`'\""))
    return out


# --- C3 cases ------------------------------------------------------------------------------

def required_kinds(rule_kind: str, n_rules: int) -> list[str]:
    return list(KINDS_FOR_RULE[rule_kind]) + (["interaction"] if n_rules > 1 else [])


def make_cases(rule_id: str, items: list[CaseItem], start: dict[str, int], origin: str = "C3") -> list[Case]:
    """Code assigns ids (``R1-normal-1``) and visibility: the first normal case of a rule is public."""
    out = []
    for it in items:
        kind = "guard" if rule_id == "*" else it.kind
        start[kind] = start.get(kind, 0) + 1
        cid = f"{'G' if rule_id == '*' else rule_id}-{kind}-{start[kind]}"
        out.append(Case(cid, rule_id, kind, "hidden", it, origin))
    return out


def assign_visibility(cases: list[Case]) -> None:
    seen: set[str] = set()
    for c in cases:
        if c.rule != "*" and c.kind == "normal" and c.rule not in seen:
            c.visibility = "public"
            seen.add(c.rule)


def _key(it: CaseItem) -> tuple[Any, ...]:
    return (it.setup.strip(), (it.expr or "").strip(), (it.command or "").strip(), tuple(it.args or []), it.input)


def cases_problems(items: list[CaseItem], rule_id: str, kinds: list[str], adapter: Any, study: dict[str, Any],
                   importable: dict[str, list[str]], new_names: list[str], *, guards: bool = False,
                   targets: list[str] | None = None) -> list[str]:
    pkg = study["module"]
    pin = checks.pin_import_names(study)
    p: list[str] = []
    have = {c.kind for c in items}
    if guards:
        if len(items) < 2:
            p.append("write at least 2 guard cases")
        if any(c.kind != "guard" for c in items):
            p.append("every case here must have kind 'guard'")
    else:
        missing = [k for k in kinds if k not in have]
        if missing:
            p.append(f"cover every required kind for {rule_id}: missing {missing}")
        extra = sorted(have - set(kinds))
        if extra:
            p.append(f"only these kinds are allowed for {rule_id}: {kinds}; remove {extra}")
    cases = make_cases(rule_id, items, {})
    for c in cases:
        p += case_problems(c, adapter, pkg, importable, [] if guards else new_names, pin,
                           adapter.test_import_roots)
    p += mock_problems(items, targets or [])
    keys = [_key(c) for c in items]
    if len(set(keys)) != len(keys):
        p.append("two cases have exactly the same input; every case must test something different")
    return p


PATCHED = re.compile(r"""patch(?:\.object)?\(\s*(?:['"]([\w.]+)['"]|([\w.]+)\s*,\s*['"](\w+)['"])""")


def mock_problems(items: list[CaseItem], targets: list[str]) -> list[str]:
    """A case that patches the code under test proves nothing about it."""
    names = {t.partition("(")[0].split(".")[-1] for t in targets} - {""}
    p = []
    for i, it in enumerate(items, 1):
        for m in PATCHED.finditer("\n".join([it.setup, it.expr or "", it.command or ""])):
            hit = (m.group(1) or "").split(".")[-1] or m.group(3)
            if hit in names:
                p.append(f"case {i}: do not patch or mock {hit!r}; the case must run the real code under test")
    return p


# --- C4 instruction (code only) --------------------------------------------------------------

def _example(c: Case) -> str:
    it, e = c.item, c.item.expect
    setup = f"after `{' ; '.join(ln.strip() for ln in it.setup.strip().splitlines())}`, " if it.setup.strip() else ""
    if it.type == "call":
        if e.raises:
            return (f"{setup}`{it.expr}` raises `{e.raises}`"
                    + (f" with a message containing {e.match!r}." if e.match else "."))
        return f"{setup}`{it.expr}` returns `{e.value}`."
    outs = " and ".join(repr(x) for x in (e.output_contains or []))
    return (f"with the command below, arguments `{list(it.args or [])}` exit with code {e.exit_code}"
            + (f" and the output contains {outs}" if outs else "") + ".\n\n  ```python\n"
            + "\n".join("  " + ln for ln in (it.setup.strip() + "\n" + (it.command or "").strip()).strip().splitlines())
            + "\n  ```")


def render_instruction(*, idea: Idea, api: ApiDraft, rules: RulesDraft, cases: list[Case], repo: Any,
                       adapter: Any, task_type: str) -> str:
    project = repo.url.removeprefix("https://github.com/")
    what = {"feature": "feature", "change": "change", "bugfix": "fix"}[task_type]
    sigs = "\n".join(f"{it.signature.strip().rstrip(':')}  # {it.name}: {it.summary.strip()}" for it in api.items)
    lines = [f"# {idea.title.strip()}", "",
             f"The repository in `/app` is [{project}]({repo.url}) at release {repo.tag}, installed in editable mode. "
             f"Implement the {what} below in {adapter.module}'s source code (`/app/{adapter.source_root}/{adapter.module}`).",
             "", "## Goal", "", idea.behaviour.strip(), "", "## Public API", "", "```python", sigs, "```", "",
             "## Rules", ""]
    for r in rules.rules:
        lines.append(f"- **{r.id}** ({r.kind}). Given {r.given.strip().rstrip('.')}, when {r.when.strip().rstrip('.')}, "
                     f"then {r.then.strip().rstrip('.')}.")
        for c in cases:
            if c.rule == r.id and c.visibility == "public":
                lines.append(f"  - Example: {_example(c)}")
    lines += ["", "## Constraints", "",
              f"- Keep all existing behaviour and {adapter.module}'s existing test suite passing.",
              "- Do not add new dependencies.", ""]
    return "\n".join(lines)


# --- contract assembly ------------------------------------------------------------------------

def difficulty(changed_lines: int) -> tuple[str, int, int]:
    if changed_lines <= 20:
        return "easy", 20, 60
    if changed_lines <= 60:
        return "medium", 45, 150
    return "hard", 90, 300


def write_contract(cdir: Path, *, idea: Idea, rules: RulesDraft, repo: Any, brief: dict[str, Any], instruction: str,
                   ref_patch: bytes, tests: str, wrong: list[dict[str, Any]], has_guards: bool, provenance: str,
                   local_data: dict[str, Any], changed_lines: int) -> None:
    level, expert, junior = difficulty(changed_lines)
    cell = brief["cell"]
    spec = SimpleNamespace(
        task_id=idea.name, title=idea.title, description=idea.behaviour, difficulty=level,
        expert_time_estimate_min=expert, junior_time_estimate_min=junior,
        keywords=[cell["area"], cell["rule_kind"], cell["api_surface"], cell["task_type"]],
        guard_note=("Existing behaviour exercised by the guard tests (the API without the new feature) must not change."),
        rules=[SimpleNamespace(kind=r.kind) for r in rules.rules])
    (cdir / "wrong").mkdir(parents=True)
    (cdir / "instruction.md").write_text(instruction, encoding="utf-8", newline="\n")
    (cdir / "reference.diff").write_bytes(ref_patch)
    (cdir / "test_feature.py").write_text(tests, encoding="utf-8", newline="\n")
    for w in wrong:
        (cdir / w["path"]).write_bytes(w["patch"])
    toml = contract_toml(spec, repo, brief, wrong, has_guards, provenance)  # type: ignore[arg-type]
    toml = toml.replace("Drafted by models, checked by code", "Local flow: code rendered the instruction and tests; "
                        "a local model filled small checked gaps")
    toml += ("\n[extensions.local_flow]\n" 'format = "repoforge-local-flow/1"\n' f"data = {_toml_str('local_flow.json')}\n")
    (cdir / "contract.toml").write_text(toml, encoding="utf-8", newline="\n")
    (cdir / "local_flow.json").write_text(json.dumps({"schema": "repoforge-local-flow/1", **local_data}, indent=2,
                                                     sort_keys=True, ensure_ascii=False, default=str) + "\n",
                                          encoding="utf-8", newline="\n")
