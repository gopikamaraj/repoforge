"""Examples added to drafting prompts (local-model improvements, Step 3).

* **Worked examples** for the spec writer: 2-3 tasks already ACCEPTED for this repository. A generated
  contract is shown as the spec draft it came from (exactly the output format asked for); a
  hand-written one as its title, variation axes and the start of its instruction. Contracts in
  other areas are preferred, so the model sees the expected precision without a feature to copy.
* **Style examples** for the test writer: 1-2 short existing tests of the repository at the pin,
  from the area's test files (the adapter's ``area_tests``, else ``<tests_dir>/test_<module>.py``).
  Tests that need no repository fixtures are preferred, because generated modules do not get them.

Both are chosen deterministically and recorded in the call's inputs like every other prompt field.
Nothing here is repository-specific.
"""

from __future__ import annotations

import ast
import json
import tomllib
from pathlib import Path
from typing import Any

from repoforge.generation.study import list_files, show
from repoforge.packaging.factory import find_contracts

BUILTIN_FIXTURES = {"tmp_path", "tmp_path_factory", "monkeypatch", "capsys", "capfd", "caplog", "recwarn", "request"}
SPEC_FIELDS = ("title", "api_sketch", "rules", "new_public_names", "touch_points", "guard_note")


def _accepted_generated(cdir: Path, drafts_root: Path) -> dict[str, Any] | None:
    gen = cdir / "generation.json"
    if not gen.is_file():
        return None
    meta = json.loads(gen.read_text(encoding="utf-8"))
    spec = drafts_root / meta.get("run_id", "") / meta.get("attempt_id", "") / "spec.json"
    if not spec.is_file():
        return None
    data = json.loads(spec.read_text(encoding="utf-8"))
    return {k: data[k] for k in SPEC_FIELDS if k in data}


def _instruction_excerpt(cdir: Path, limit: int) -> str:
    text = (cdir / "instruction.md").read_text(encoding="utf-8")
    # drop the boilerplate first paragraph about /app; keep Goal, Public API and what follows
    start = text.find("## ")
    body = text[start:] if start >= 0 else text
    return body if len(body) <= limit else body[: limit - 40].rsplit("\n", 1)[0] + "\n[... instruction continues ...]"


def worked_examples(contract_roots: list[Path], drafts_root: Path, brief: dict[str, Any], *, limit: int = 3,
                    instruction_chars: int = 2200) -> str | None:
    cell = brief["cell"]
    found: list[tuple[tuple[Any, ...], str]] = []
    for root in contract_roots:
        for cdir in find_contracts(root) if root.is_dir() else []:
            task = tomllib.loads((cdir / "contract.toml").read_text(encoding="utf-8"))["task"]
            v = task["variation"]
            head = (f"### Accepted task `{task['id']}` (type {task['type']}, area {v['area']}, rule kinds "
                    f"{', '.join(v['rule_kinds'])}, api surface {v['api_surface']})")
            spec = _accepted_generated(cdir, drafts_root)
            if spec is not None:
                body = "Spec draft it was generated from:\n```json\n" + json.dumps(spec, indent=1, ensure_ascii=False) + "\n```"
            else:
                body = f"Title: {task['title']}\n\nInstruction (excerpt):\n\n{_instruction_excerpt(cdir, instruction_chars)}"
            key = (v["area"] == cell["area"], task["type"] != cell["task_type"], spec is None, task["id"])
            found.append((key, head + "\n" + body))
    if not found:
        return None
    found.sort(key=lambda x: x[0])
    return "\n\n".join(text for _, text in found[:limit])


def _test_files(clone: Path, commit: str, adapter: Any, area: str) -> list[str]:
    configured = getattr(adapter, "area_tests", {}).get(area)
    if configured:
        files: list[str] = []
        for entry in configured:
            files += [entry] if entry.endswith(".py") else list_files(clone, commit, entry.rstrip("/") + "/")
        return [f for f in files if f.rsplit("/", 1)[-1].startswith("test_")]
    stems = [f.rsplit("/", 1)[-1][:-3] for f in adapter.areas.get(area, ())]
    have = set(list_files(clone, commit, adapter.tests_dir + "/"))
    return [f"{adapter.tests_dir}/test_{s}.py" for s in stems if f"{adapter.tests_dir}/test_{s}.py" in have]


def style_examples(clone: Path, commit: str, adapter: Any, area: str, *, limit: int = 2, max_lines: int = 22) -> str | None:
    picked: list[tuple[str, str, bool]] = []  # (file, source, needs repository fixtures)
    for rel in _test_files(clone, commit, adapter, area):
        text = show(clone, commit, rel)
        try:
            tree = ast.parse(text)
        except SyntaxError:
            continue
        lines = text.split("\n")
        for n in tree.body:
            if not (isinstance(n, ast.FunctionDef) and n.name.startswith("test_")):
                continue
            first = min([n.lineno, *(d.lineno for d in n.decorator_list)])
            last = n.end_lineno or n.lineno
            if not 4 <= last - first + 1 <= max_lines:
                continue
            src = "\n".join(lines[first - 1 : last])
            if "assert" not in src and "raises" not in src:
                continue
            used = {x.id for x in ast.walk(n) if isinstance(x, ast.Name)} | {
                x.attr for x in ast.walk(n) if isinstance(x, ast.Attribute)}
            if any(u.startswith("_") and u != "_" and not u.startswith("__") for u in used):
                continue  # uses private API, which generated tests must not
            params = {a.arg for a in n.args.args}
            picked.append((rel, src, bool(params - BUILTIN_FIXTURES)))
    if not picked:
        return None
    # fixture-free first, then file order; at most one example per file while others remain
    ordered = [p for p in picked if not p[2]] + [p for p in picked if p[2]]
    chosen: list[tuple[str, str, bool]] = []
    for p in ordered:
        if len(chosen) < limit and all(c[0] != p[0] for c in chosen):
            chosen.append(p)
    for p in ordered:
        if len(chosen) < limit and p not in chosen:
            chosen.append(p)
    out = []
    for rel, src, needs in chosen:
        note = " (uses the repository's own fixtures, which your module does not have)" if needs else ""
        out.append(f"# from {rel}{note}\n{src}")
    return "\n\n".join(out)
