"""``repoforge repo study``: what a drafting model may know about the repository at the pin (STEP3 §2).

Everything is read from git objects at the pinned commit (``git show <pin>:<path>``), never from the
working tree, so the study is the same whatever the clone has checked out. The adapter supplies the
source root, the module, the test directory and the code areas; nothing here is repository-specific.

``study.json`` holds:
  * ``api``: per module, the public classes (with public methods and signatures) and functions, with
    docstrings trimmed to their first paragraph;
  * ``exports``: names the package's ``__init__`` re-exports;
  * ``tests``: each existing test file mapped to the modules whose public names it uses;
  * ``areas``: the adapter's areas and their files;
  * ``index``: a flat symbol index used by the novelty check (``novelty.py``).
"""

from __future__ import annotations

import ast
import json
import subprocess
from pathlib import Path
from typing import Any

from repoforge.core.exceptions import RepoForgeError
from repoforge.core.hashing import sha256_bytes
from repoforge.stepper import capture  # complete capture (no-op outside a captured run)

STUDY_VERSION = "repoforge-study/1"
DOC_CHARS = 240


class StudyError(RepoForgeError):
    code = "STUDY_FAILED"
    exit_code = 3


def git(clone: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(clone), *args], capture_output=True, check=False)  # noqa: S603,S607
    if proc.returncode != 0:
        raise StudyError("git command failed", args=list(args[:3]), stderr=proc.stderr.decode("utf-8", "replace")[-800:])
    return proc.stdout.decode("utf-8", "replace")


def show(clone: Path, commit: str, path: str) -> str:
    return git(clone, "show", f"{commit}:{path}")


def list_files(clone: Path, commit: str, prefix: str) -> list[str]:
    return [p for p in git(clone, "ls-tree", "-r", "--name-only", commit, "--", prefix).splitlines() if p.endswith(".py")]


def _doc(node: ast.AST) -> str | None:
    doc = ast.get_docstring(node, clean=True) if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef, ast.Module)) else None
    if not doc:
        return None
    first = doc.split("\n\n", 1)[0].replace("\n", " ").strip()
    return first if len(first) <= DOC_CHARS else first[: DOC_CHARS - 1] + "…"


def _signature(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    args = ast.unparse(fn.args)
    ret = f" -> {ast.unparse(fn.returns)}" if fn.returns is not None else ""
    return f"({args}){ret}"


def _params(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> list[str]:
    a = fn.args
    names = [x.arg for x in (*a.posonlyargs, *a.args, *a.kwonlyargs)]
    return [n for n in names if n not in ("self", "cls")]


def _public(name: str) -> bool:
    return not name.startswith("_") or (name.startswith("__") and name.endswith("__") and name == "__init__")


def module_api(source: str) -> dict[str, Any]:
    tree = ast.parse(source)
    classes: dict[str, Any] = {}
    functions: dict[str, Any] = {}
    attributes: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
            methods: dict[str, Any] = {}
            members: list[str] = []
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)) and _public(sub.name):
                    methods[sub.name] = {"signature": _signature(sub), "params": _params(sub), "doc": _doc(sub),
                                         "lines": [sub.lineno, sub.end_lineno]}
                elif isinstance(sub, (ast.Assign, ast.AnnAssign)):
                    targets = sub.targets if isinstance(sub, ast.Assign) else [sub.target]
                    members += [t.id for t in targets if isinstance(t, ast.Name) and not t.id.startswith("_")]
            classes[node.name] = {"bases": [ast.unparse(b) for b in node.bases], "doc": _doc(node),
                                  "methods": methods, "attributes": members, "lines": [node.lineno, node.end_lineno]}
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith("_"):
            functions[node.name] = {"signature": _signature(node), "params": _params(node), "doc": _doc(node),
                                    "lines": [node.lineno, node.end_lineno]}
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            attributes += [t.id for t in targets if isinstance(t, ast.Name) and not t.id.startswith("_")]
    return {"doc": _doc(tree), "classes": classes, "functions": functions, "attributes": attributes}


def _exports(init_source: str) -> dict[str, str]:
    """Name -> module it is re-exported from (``from .types import Choice as Choice``)."""
    out: dict[str, str] = {}
    for node in ast.parse(init_source).body:
        if isinstance(node, ast.ImportFrom) and node.level == 1 and node.module:
            for a in node.names:
                out[a.asname or a.name] = node.module
    return out


def _test_names(source: str) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Attribute):
            names.add(node.attr)
        elif isinstance(node, ast.Name):
            names.add(node.id)
        elif isinstance(node, ast.alias):
            names.add(node.asname or node.name.split(".")[-1])
    return names


def study(clone: Path, commit: str, adapter: Any) -> dict[str, Any]:
    pkg = f"{adapter.source_root}/{adapter.module}"
    api: dict[str, Any] = {}
    for path in list_files(clone, commit, pkg):
        mod = path[len(adapter.source_root) + 1 : -3].replace("/", ".")
        if mod.endswith(".__init__"):
            continue
        if any(part.startswith("_") for part in mod.split(".")):
            continue
        api[mod] = {"path": path, **module_api(show(clone, commit, path))}
    exports = _exports(show(clone, commit, f"{pkg}/__init__.py"))

    # where each public name is defined, for mapping tests to modules
    owner: dict[str, str] = {}
    for mod, info in api.items():
        for name in (*info["classes"], *info["functions"]):
            owner.setdefault(name, mod)
    tests: dict[str, list[str]] = {}
    for path in list_files(clone, commit, adapter.tests_dir):
        if not Path(path).name.startswith("test_"):
            continue
        used = _test_names(show(clone, commit, path))
        tests[path] = sorted({owner[n] for n in used if n in owner})

    index: dict[str, Any] = {"exports": sorted(exports), "classes": {}, "functions": {}, "attributes": []}
    for mod, info in api.items():
        for cname, c in info["classes"].items():
            index["classes"][cname] = {
                "module": mod, "members": sorted({*c["methods"], *c["attributes"]}),
                "init_params": c["methods"].get("__init__", {}).get("params", []),
                "bases": [b.split(".")[-1].split("[")[0] for b in c["bases"]],
                "method_params": {m: v["params"] for m, v in c["methods"].items()},
            }
        for fname, f in info["functions"].items():
            index["functions"][fname] = {"module": mod, "params": f["params"]}
        index["attributes"] += info["attributes"]
    index["attributes"] = sorted(set(index["attributes"]))

    areas = {name: list(files) for name, files in adapter.areas.items()}
    capture.record("study.api", modules=sorted(api), exports=len(exports),
                   classes=len(index["classes"]), functions=len(index["functions"]))
    capture.record("study.test_map", tests={k: v for k, v in tests.items()})
    capture.record("study.areas", areas=areas)
    return {"schema": STUDY_VERSION, "adapter": adapter.name, "commit": commit, "module": adapter.module,
            "source_root": adapter.source_root, "api": api, "exports": exports, "tests": tests, "areas": areas,
            "index": index}


def write_study(data: dict[str, Any], out: Path) -> str:
    raw = (json.dumps(data, indent=1, sort_keys=True, ensure_ascii=False) + "\n").encode()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(raw)
    return sha256_bytes(raw)


def area_excerpt(data: dict[str, Any], area: str, max_chars: int = 14000) -> str:
    """A compact, prompt-sized view of one area: the public API of its modules, and its test files."""
    files = set(data["areas"].get(area, ()))
    lines: list[str] = [f"Area `{area}`: files {sorted(files)}", ""]
    for mod, info in sorted(data["api"].items()):
        if info["path"] not in files:
            continue
        lines.append(f"## module {mod} ({info['path']})")
        for cname, c in info["classes"].items():
            bases = f"({', '.join(c['bases'])})" if c["bases"] else ""
            lines.append(f"class {cname}{bases}: {c['doc'] or ''}")
            for mname, m in c["methods"].items():
                lines.append(f"    def {mname}{m['signature']}" + (f"  # {m['doc'][:100]}" if m["doc"] else ""))
        for fname, f in info["functions"].items():
            lines.append(f"def {fname}{f['signature']}" + (f"  # {f['doc'][:100]}" if f["doc"] else ""))
        lines.append("")
    mods = {m for m, i in data["api"].items() if i["path"] in files}
    covering = sorted(p for p, ms in data["tests"].items() if mods & set(ms))
    lines.append(f"Existing test files covering these modules: {covering}")
    lines.append(f"Names exported by the package: {', '.join(sorted(data['exports']))}")
    text = "\n".join(lines)
    return text if len(text) <= max_chars else text[: max_chars - 40] + "\n… (excerpt truncated)\n"
