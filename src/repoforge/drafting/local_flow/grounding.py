"""A. Grounding (code only): the context pack every later step draws its facts from.

* the area's public API: names, signatures, and where each name is importable from;
* the full source of up to 5 anchor functions, methods or classes in the area's files, chosen
  deterministically from the seed (so different attempts on one area see different anchors);
* 1-2 short existing tests of the area (no private helpers);
* 2 accepted contracts as format examples;
* API facts: "importable from pkg: ...", "NOT importable from pkg top level: x (use pkg.mod.x)".

The pack is capped at a token budget (anchors are dropped from the end first) and its size recorded.
"""

from __future__ import annotations

import ast
import textwrap
import random
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from repoforge.drafting.base import estimate_tokens
from repoforge.generation.examples import style_examples, worked_examples
from repoforge.generation.study import show

ANCHOR_MAX_LINES = 120


@dataclass
class Anchor:
    id: str  # 'path::Symbol' or 'path::Class.method'
    path: str
    symbol: str
    lines: int
    source: str
    exported: bool


@dataclass
class ContextPack:
    area: str
    module: str
    api_text: str
    api_facts: str
    importable: dict[str, list[str]]  # module -> names importable from it at the pin
    anchors: list[Anchor]
    style_examples: str | None
    format_examples: str | None
    tokens: int = 0
    dropped_anchors: list[str] = field(default_factory=list)

    def anchor(self, anchor_id: str) -> Anchor | None:
        return next((a for a in self.anchors if a.id == anchor_id), None)

    def anchor_listing(self) -> str:
        return "\n\n".join(f"### anchor {a.id} ({a.lines} lines)\n```python\n{a.source}\n```" for a in self.anchors)

    def summary(self) -> dict[str, Any]:
        d = asdict(self)
        d["anchors"] = [{"id": a.id, "lines": a.lines, "exported": a.exported} for a in self.anchors]
        for k in ("api_text", "style_examples", "format_examples", "api_facts"):
            d[k] = len(d[k] or "")
        return d


def _area_modules(study: dict[str, Any], area: str) -> list[str]:
    files = set(study["areas"].get(area, ()))
    return sorted(m for m, i in study["api"].items() if i["path"] in files)


def api_facts(study: dict[str, Any], area: str) -> tuple[str, dict[str, list[str]]]:
    pkg = study["module"]
    exports = sorted(study["exports"])
    importable: dict[str, list[str]] = {pkg: exports}
    lines = [f"Importable from `{pkg}` (top level): {', '.join(exports)}."]
    not_top: list[str] = []
    for mod in _area_modules(study, area):
        info = study["api"][mod]
        names = sorted({*info["classes"], *info["functions"], *info["attributes"]})
        importable[mod] = names
        lines.append(f"Importable from `{mod}`: {', '.join(names)}.")
        not_top += [f"{n} (use {mod}.{n})" for n in names if n not in study["exports"]]
    if not_top:
        lines.append(f"NOT importable from `{pkg}` top level: {', '.join(not_top)}.")
    lines.append(f"Never use names that are not listed here unless the task itself adds them.")
    return "\n".join(lines), importable


def api_text(study: dict[str, Any], area: str) -> str:
    out = []
    for mod in _area_modules(study, area):
        info = study["api"][mod]
        out.append(f"## {mod} ({info['path']})")
        for cname, c in info["classes"].items():
            where = f"{study['module']}.{cname}" if cname in study["exports"] else f"{mod}.{cname}"
            out.append(f"class {where}({', '.join(c['bases'])})")
            for mname, m in c["methods"].items():
                out.append(f"    def {mname}{m['signature']}")
        for fname, f in info["functions"].items():
            where = f"{study['module']}.{fname}" if fname in study["exports"] else f"{mod}.{fname}"
            out.append(f"def {where}{f['signature']}")
    return "\n".join(out)


def anchor_candidates(clone: Path, commit: str, study: dict[str, Any], area: str) -> list[Anchor]:
    out: list[Anchor] = []
    exports = set(study["exports"])
    for path in sorted(set(study["areas"].get(area, ()))):
        text = show(clone, commit, path)
        lines = text.split("\n")
        for node in ast.parse(text).body:
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and not node.name.startswith("_"):
                first = min([node.lineno, *(d.lineno for d in node.decorator_list)])
                n = (node.end_lineno or node.lineno) - first + 1
                if 3 <= n <= ANCHOR_MAX_LINES:
                    out.append(Anchor(f"{path}::{node.name}", path, node.name, n,
                                      "\n".join(lines[first - 1 : node.end_lineno]), node.name in exports))
                if isinstance(node, ast.ClassDef):
                    for m in node.body:
                        if not isinstance(m, ast.FunctionDef) or (m.name.startswith("_") and m.name != "__init__"):
                            continue
                        mf = min([m.lineno, *(d.lineno for d in m.decorator_list)])
                        mn = (m.end_lineno or m.lineno) - mf + 1
                        if 3 <= mn <= ANCHOR_MAX_LINES and n > ANCHOR_MAX_LINES:
                            out.append(Anchor(f"{path}::{node.name}.{m.name}", path, f"{node.name}.{m.name}", mn,
                                              "\n".join(lines[mf - 1 : m.end_lineno]), node.name in exports))
    # @overload stubs share a name with the real definition: keep one anchor per id, the longest
    best: dict[str, Anchor] = {}
    for a in out:
        if a.id not in best or a.lines > best[a.id].lines:
            best[a.id] = a
    return list(best.values())


def _symbol_source(text: str, name: str) -> str | None:
    lines = text.split("\n")
    for node in ast.parse(text).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name == name:
            first = min([node.lineno, *(d.lineno for d in node.decorator_list)])
            return "\n".join(lines[first - 1 : node.end_lineno])
    return None


def callee_sources(clone: Path, commit: str, anchor: Anchor, module: str, max_callees: int = 4,
                   max_lines: int = 80) -> list[tuple[str, str]]:
    """Package functions an anchor calls (imported from a sibling module or defined in the same file),
    as (id, source). A change often has to reach into one of them (seen: open_file -> open_stream)."""
    text = show(clone, commit, anchor.path)
    tree = ast.parse(text)
    pkg_dir = anchor.path.rsplit("/", 1)[0]
    imported: dict[str, tuple[str, str]] = {}
    for n in tree.body:
        if isinstance(n, ast.ImportFrom) and n.module is not None and (n.level == 1 or n.module.startswith(module + ".")):
            mod = n.module if n.level == 0 else f"{module}.{n.module}"
            path = f"{pkg_dir}/{mod.split('.', 1)[1].replace('.', '/')}.py" if "." in mod else None
            for a in n.names:
                if path:
                    imported[a.asname or a.name] = (path, a.name)
    local = {n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    try:
        body = ast.parse(textwrap.dedent(anchor.source))
    except SyntaxError:
        return []
    called: list[str] = []
    for node in ast.walk(body):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id not in called:
            called.append(node.func.id)
    out: list[tuple[str, str]] = []
    for name in called:
        if name == anchor.symbol.split(".")[-1]:
            continue
        if name in imported:
            path, orig = imported[name]
        elif name in local:
            path, orig = anchor.path, name
        else:
            continue
        try:
            src = _symbol_source(show(clone, commit, path), orig)
        except Exception:  # noqa: BLE001 - a callee we cannot read is simply not shown
            src = None
        if src and len(src.split("\n")) <= max_lines:
            out.append((f"{path}::{orig}", src))
        if len(out) >= max_callees:
            break
    return out


def choose_anchors(candidates: list[Anchor], seed: str, k: int = 5) -> list[Anchor]:
    """Deterministic: exported names first, then the rest, each tier shuffled by the seed."""
    rng = random.Random(seed)
    tiers = [[a for a in candidates if a.exported and "." not in a.symbol],
             [a for a in candidates if a.exported and "." in a.symbol],
             [a for a in candidates if not a.exported]]
    picked: list[Anchor] = []
    for tier in tiers:
        tier = sorted(tier, key=lambda a: a.id)
        rng.shuffle(tier)
        picked += tier
    # at most 2 from the first tier, then fill: mixes functions, methods and less central names
    first = picked[: min(2, len(tiers[0]))]
    rest = [a for a in picked if a not in first]
    return (first + rest)[:k]


def build_pack(*, study: dict[str, Any], clone: Path, commit: str, adapter: Any, brief: dict[str, Any],
               contract_roots: list[Path], drafts_root: Path, seed: str, budget_tokens: int = 12000) -> ContextPack:
    area = brief["cell"]["area"]
    facts, importable = api_facts(study, area)
    blocked = set(getattr(adapter, "interactive_names", ()))
    candidates = [a for a in anchor_candidates(clone, commit, study, area)
                  if not blocked & set(a.symbol.split("."))]
    anchors = choose_anchors(candidates, seed)
    pack = ContextPack(area=area, module=study["module"], api_text=api_text(study, area), api_facts=facts,
                       importable=importable, anchors=anchors,
                       style_examples=style_examples(clone, commit, adapter, area, limit=2),
                       format_examples=worked_examples(contract_roots, drafts_root, brief, limit=2))

    def size() -> int:
        return estimate_tokens("\n".join([pack.api_text, pack.api_facts, pack.anchor_listing(),
                                          pack.style_examples or "", pack.format_examples or ""]))

    while size() > budget_tokens and len(pack.anchors) > 1:
        pack.dropped_anchors.append(pack.anchors.pop().id)
    pack.tokens = size()
    return pack
