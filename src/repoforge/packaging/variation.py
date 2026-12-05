"""``repoforge variation report``: measure how different a set of contracts really is.

Declared tags (type, area, rule kinds, API surface) come from the contracts. Everything else is
measured from the contract files against the pinned repository:

* **touched files / functions**: every non-blank line the reference patch adds or removes is mapped
  to its innermost enclosing ``def`` or ``class`` (qualified as ``path::Class.method``) in the
  pre-patch file (removed lines) or the post-patch file (added lines). Lines outside both map to
  ``path::<module>`` (imports, module constants).
* **test API**: what the feature tests exercise: dotted names rooted at the adapter's module
  (``pkg.Thing``, ``pkg.sub.Enum``) plus method names called in the tests that
  the repository defines somewhere (``get_parameter_source``, ``make_metavar``).
* **pairwise overlap**: Jaccard similarity |A n B| / |A u B| of those sets for every pair. For the
  test API, names that every task's tests use (the shared test harness)
  are listed once and left out of the pairwise figure, so it compares what each task exercises.
  Method names are matched by name only: ``CliRunner.invoke`` and ``Context.invoke`` both count as
  ``.invoke()``.

Function mapping uses Python's ``ast``, so it is exact for Python sources. Files in other languages
are counted at file level only (``path::<file>``) until an adapter supplies a parser.
"""

from __future__ import annotations

import ast
import itertools
import re
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from repoforge.adapters import get_adapter
from repoforge.contracts.loader import LoadedContract, load_contract
from repoforge.packaging.factory import find_contracts
from repoforge.stepper import capture  # complete capture (no-op outside a captured run)

_HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


@dataclass
class Measured:
    name: str
    loaded: LoadedContract
    files: set[str] = field(default_factory=set)
    functions: set[str] = field(default_factory=set)
    added: int = 0
    removed: int = 0
    test_api: set[str] = field(default_factory=set)


def _git(clone: Path, *args: str) -> bytes:
    return subprocess.run(["git", "-C", str(clone), *args], check=True, capture_output=True).stdout


def _changed_lines(diff: str) -> dict[str, tuple[set[int], set[int]]]:
    """path -> (removed line numbers in the old file, added line numbers in the new file).

    Whitespace-only lines are not counted: they belong to no function.
    """
    out: dict[str, tuple[set[int], set[int]]] = {}
    path = None
    old_no = new_no = 0
    for line in diff.splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else None
            if path:
                out.setdefault(path, (set(), set()))
            continue
        if line.startswith(("--- ", "diff --git", "index ")):
            continue
        m = _HUNK.match(line)
        if m:
            old_no, new_no = int(m.group(1)), int(m.group(3))
            continue
        if path is None:
            continue
        if line.startswith("+"):
            if line[1:].strip():
                out[path][1].add(new_no)
            new_no += 1
        elif line.startswith("-"):
            if line[1:].strip():
                out[path][0].add(old_no)
            old_no += 1
        elif line.startswith(" "):
            old_no += 1
            new_no += 1
    return out


def _function_spans(source: str) -> list[tuple[int, int, str]]:
    spans: list[tuple[int, int, str]] = []

    def visit(node: ast.AST, prefix: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                name = f"{prefix}{child.name}"
                start = min([child.lineno, *(d.lineno for d in child.decorator_list)])
                spans.append((start, child.end_lineno or child.lineno, name))
                visit(child, f"{name}.")

    visit(ast.parse(source), "")
    return spans


def _enclosing(spans: list[tuple[int, int, str]], line: int) -> str:
    inside = [(end - start, name) for start, end, name in spans if start <= line <= end]
    return min(inside)[1] if inside else "<module>"


def _defined_names(clone: Path, commit: str) -> set[str]:
    names: set[str] = set()
    for rel in _git(clone, "ls-tree", "-r", "--name-only", commit).decode().splitlines():
        if not rel.endswith(".py") or rel.split("/")[0] in ("tests", "docs", "examples"):
            continue
        try:
            tree = ast.parse(_git(clone, "show", f"{commit}:{rel}").decode("utf-8"))
        except (SyntaxError, UnicodeDecodeError):
            continue
        names |= {n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    return names


def _test_api(source: str, module: str, defined: set[str]) -> set[str]:
    tree = ast.parse(source)
    api: set[str] = set()
    aliases: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] == module:
            for a in node.names:
                aliases[a.asname or a.name] = f"{node.module}.{a.name}"
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id in aliases:
            api.add(aliases[node.id])
        if isinstance(node, ast.Attribute):
            parts = [node.attr]
            base = node.value
            while isinstance(base, ast.Attribute):
                parts.append(base.attr)
                base = base.value
            # An imported name (``ParameterSource``) is counted by the ast.Name branch above;
            # member access on it (``ParameterSource.DEFAULT``) adds nothing new.
            if isinstance(base, ast.Name) and base.id == module:
                dotted = [module, *reversed(parts)]
                # keep module.attr and module.sub.Attr, not deeper member access
                api.add(".".join(dotted[: 3 if len(dotted) > 2 and dotted[1].islower() else 2]))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in defined:
            api.add(f".{node.func.attr}()")
    return api


def patched_sources(loaded: LoadedContract, clone: Path) -> tuple[dict, dict[str, str], dict[str, str]]:
    """(changed lines, old sources, new sources) of the reference patch.

    The patch applies to the pin, or, when the contract has a ``setup_patch`` (a bugfix task: the injected bug),
    to the pin with that patch applied first.
    """
    c = loaded.contract
    diff = loaded.read(c.reference_patch).decode("utf-8")
    changed = _changed_lines(diff)
    setup = loaded.read(c.setup_patch).decode("utf-8") if c.setup_patch else None
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for rel in set(changed) | set(_changed_lines(setup) if setup else ()):
            target = root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            try:
                target.write_bytes(_git(clone, "show", f"{c.repo.commit}:{rel}"))
            except subprocess.CalledProcessError:
                pass  # new file
        if setup:
            (root / "setup.diff").write_text(setup, encoding="utf-8", newline="\n")
            subprocess.run(["git", "apply", "--whitespace=nowarn", "setup.diff"], cwd=root, check=True,
                           capture_output=True)
        old = {rel: (root / rel).read_text(encoding="utf-8") if (root / rel).exists() else "" for rel in changed}
        (root / "patch.diff").write_text(diff, encoding="utf-8", newline="\n")
        subprocess.run(["git", "apply", "patch.diff"], cwd=root, check=True, capture_output=True)
        new = {rel: (root / rel).read_text(encoding="utf-8") for rel in changed}
    return changed, old, new


def reference_sites(loaded: LoadedContract, clone: Path) -> tuple[list[str], list[str]]:
    """(functions the reference touches, definitions it adds), as ``path::Qualified.name``. Python sources by
    ``ast``; any other file is one site."""
    changed, old, new = patched_sources(loaded, clone)
    touched: set[str] = set()
    added: set[str] = set()
    for rel, (removed, plus) in changed.items():
        if not rel.endswith(".py"):
            touched.add(f"{rel}::<file>")
            continue
        for source, lines in ((old[rel], removed), (new[rel], plus)):
            spans = _function_spans(source) if source else []
            touched |= {f"{rel}::{_enclosing(spans, n)}" for n in lines}
        before = {q for _, _, q in _function_spans(old[rel])} if old[rel] else set()
        after = {q for _, _, q in _function_spans(new[rel])}
        added |= {f"{rel}::{q}" for q in after - before if not q.split(".")[-1].startswith("_")}
    return sorted(touched), sorted(added)


def measure(contract_dirs: list[Path], clone: Path) -> list[Measured]:
    rows = []
    for d in contract_dirs:
        loaded = load_contract(d)
        c = loaded.contract
        adapter = get_adapter(c.repo.adapter)
        m = Measured(name=f"{adapter.name}-{c.task.id}", loaded=loaded)
        changed, old, new = patched_sources(loaded, clone)
        for rel, (removed, added) in changed.items():
            m.files.add(rel)
            m.added += len(added)
            m.removed += len(removed)
            if rel.endswith(".py"):
                for source, lines in ((old[rel], removed), (new[rel], added)):
                    spans = _function_spans(source) if source else []
                    m.functions |= {f"{rel}::{_enclosing(spans, n)}" for n in lines}
            else:
                m.functions.add(f"{rel}::<file>")
        defined = _defined_names(clone, c.repo.commit) | {
            n.name for src in new.values() if src for n in ast.walk(ast.parse(src))
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        m.test_api = _test_api(loaded.read(c.feature_tests).decode("utf-8"), adapter.module, defined)
        rows.append(m)
    if capture.active():
        capture.decision("variety.overlap", candidates=[
            {"a": a.name, "b": b.name, "functions_jaccard": round(jaccard(a.functions, b.functions), 4),
             "files_jaccard": round(jaccard(a.files, b.files), 4),
             "test_api_jaccard": round(jaccard(a.test_api, b.test_api), 4)}
            for i, a in enumerate(rows) for b in rows[i + 1:]], chosen=None,
            why="pairwise overlap per measure (functions touched, files, test API); D7 duplicate threshold 0.5",
            tasks={m.name: sorted(m.functions) for m in rows})
    return rows


def jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if a | b else 0.0


def report_markdown(rows: list[Measured]) -> str:
    lines = [
        "# Measured variation", "",
        "Generated by `repoforge variation report` from the contracts and the pinned repository.",
        "Declared tags come from each contract; every other column is measured (see the module docstring",
        "of `src/repoforge/packaging/variation.py`).", "",
        "## Per task", "",
        "| Task | Type | Area | Rule kinds | API surface | Prior attempt | Files | Functions touched | +/- lines | Test API calls | Wrong patches |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for m in rows:
        c = m.loaded.contract
        v = c.task.variation
        funcs = "<br>".join(f"`{f.split('::', 1)[1]}`" for f in sorted(m.functions))
        files = "<br>".join(f"`{f}`" for f in sorted(m.files))
        lines.append(
            f"| `{m.name}` | {c.task.type} | {v.area} | {', '.join(v.rule_kinds)} | {v.api_surface} "
            f"| {c.task.public_prior_attempt.kind} | {files} | {funcs} | +{m.added}/-{m.removed} "
            f"| {len(m.test_api)} | {len(c.wrong_patches)} |")
    kinds = sorted({k for m in rows for k in m.loaded.contract.task.variation.rule_kinds})
    lines += ["", "## Coverage", "",
              f"- task types: {', '.join(sorted({m.loaded.contract.task.type for m in rows}))}",
              f"- areas: {', '.join(sorted({m.loaded.contract.task.variation.area for m in rows}))}",
              f"- rule kinds ({len(kinds)}): {', '.join(kinds)}",
              f"- API surfaces: {', '.join(sorted({m.loaded.contract.task.variation.api_surface for m in rows}))}",
              "", "## Pairwise overlap (Jaccard: 0 = disjoint, 1 = identical)", "",
              "| Pair | Files | Functions touched | Test API (without shared harness) | Shared functions |", "|---|---|---|---|---|"]
    harness = set.intersection(*(m.test_api for m in rows)) if rows else set()
    for a, b in itertools.combinations(rows, 2):
        shared = sorted(f.split("::", 1)[1] for f in a.functions & b.functions)
        lines.append(f"| `{a.name}` / `{b.name}` | {jaccard(a.files, b.files):.2f} | "
                     f"{jaccard(a.functions, b.functions):.2f} | "
                     f"{jaccard(a.test_api - harness, b.test_api - harness):.2f} | "
                     f"{', '.join(f'`{s}`' for s in shared) or '-'} |")
    lines += ["", "## Test API per task", "",
              f"Used by every task (shared harness, left out of the pairwise figure): "
              f"{', '.join(f'`{x}`' for x in sorted(harness)) or '-'}", ""]
    for m in rows:
        lines.append(f"- `{m.name}`: {', '.join(f'`{x}`' for x in sorted(m.test_api - harness))}")
    return "\n".join(lines) + "\n"


def variation_report(contracts: Path, clone: Path, out: Path) -> list[Measured]:
    rows = measure(find_contracts(contracts), clone)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report_markdown(rows), encoding="utf-8", newline="\n")
    return rows
