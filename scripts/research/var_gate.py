"""The strict code-site gate (PREREGISTER M3) for this run's tasks, bugfix setup patches included.

``S_site = max(function-level Jaccard, changed-line Jaccard)``, exactly as ``scripts/release/nearest.py`` and
``p2_d7.line_elements`` compute them, except that the "old" side of a bugfix task's reference patch is its buggy tree
(``repoforge.packaging.variation.patched_sources``). A contract whose sites were computed by its adapter's own tooling
(``extensions.repoforge_sites``: non-Python sources) uses those.

    python scripts/research/var_gate.py <out.json> <new contract dir> ...    # each against the counted set so far
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from repoforge.contracts.loader import load_contract
from repoforge.packaging.variation import _enclosing, _function_spans, jaccard, patched_sources

ROOT = Path(__file__).resolve().parents[2]
THRESHOLD = 0.5
IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def clone_for(adapter: str) -> Path:
    return ROOT / "workspace" / f"{adapter}-full"


def elements_from(changed: dict, old: dict[str, str], new: dict[str, str]) -> tuple[set[str], set[str]]:
    """(functions, changed-line elements) of one reference patch."""
    functions: set[str] = set()
    lines: set[str] = set()
    for rel, (removed, added) in changed.items():
        known = set(IDENT.findall(old[rel]))
        new_lines = new[rel].splitlines()
        fresh = {i for n in added for i in IDENT.findall(new_lines[n - 1])} - known
        if rel.endswith(".py"):
            for source, nums in ((old[rel], removed), (new[rel], added)):
                spans = _function_spans(source) if source else []
                functions |= {f"{rel}::{_enclosing(spans, n)}" for n in nums}
        else:
            functions.add(f"{rel}::<file>")
        for sign, source, nums in (("-", old[rel], removed), ("+", new[rel], added)):
            spans = _function_spans(source) if source and rel.endswith(".py") else []
            text_lines = source.splitlines()
            for n in nums:
                text = " ".join(text_lines[n - 1].split())
                if not text or text.startswith("#"):
                    continue
                text = IDENT.sub(lambda m: "<new>" if m.group(0) in fresh else m.group(0), text)
                fn = _enclosing(spans, n) if spans else "<file>"
                lines.add(f"{rel}::{fn}::{sign}::{text}")
    return functions, lines


def sites(contract_dir: Path) -> tuple[set[str], set[str]]:
    loaded = load_contract(contract_dir)
    c = loaded.contract
    extra = (c.extensions.model_extra or {}) if c.extensions else {}
    if "repoforge_sites" in extra:
        rec = extra["repoforge_sites"]
        return set(rec["functions"]), set(rec["lines"])
    return elements_from(*patched_sources(loaded, clone_for(c.repo.adapter)))


def counted_contracts() -> list[tuple[str, Path]]:
    out = []
    for name in ("tasks/set.json", "tasks/variety/set.json"):
        p = ROOT / name
        if p.is_file():
            out += [(t["id"], ROOT / t["contract"]) for t in json.loads(p.read_text(encoding="utf-8")) if t["counted"]]
    return out


class Gate:
    """The counted set's sites, computed once."""

    def __init__(self, existing: list[tuple[str, Path]] | None = None) -> None:
        self.facts = {i: sites(d) for i, d in (counted_contracts() if existing is None else existing)}

    def score(self, functions: set[str], lines: set[str], skip: str = "") -> dict:
        rows = []
        for other, (f, ln) in self.facts.items():
            if other == skip:
                continue
            fj, lj = jaccard(functions, f), jaccard(lines, ln)
            rows.append({"against": other, "function_level": round(fj, 3), "changed_line": round(lj, 3),
                         "s_site": round(max(fj, lj), 3)})
        rows.sort(key=lambda r: (-r["s_site"], r["against"]))
        top = rows[0] if rows else None
        return {"threshold": THRESHOLD, "passes": top is None or top["s_site"] < THRESHOLD, "nearest": top,
                "duplicates": [r["against"] for r in rows if r["s_site"] >= THRESHOLD], "compared": len(rows),
                "functions": sorted(functions)}

    def add(self, task_id: str, functions: set[str], lines: set[str]) -> None:
        self.facts[task_id] = (functions, lines)


def main() -> int:
    out = Path(sys.argv[1])
    new = [Path(d) for d in sys.argv[2:]]
    ids = {load_contract(d).contract.task.id for d in new}
    gate = Gate([(i, d) for i, d in counted_contracts() if i not in ids])
    report = {}
    for d in new:
        task_id = load_contract(d).contract.task.id
        f, ln = sites(d)
        report[task_id] = gate.score(f, ln)
        n = report[task_id]["nearest"]
        print(f"{task_id:44s} nearest {n['against']:34s} S_site {n['s_site']:.3f} "
              f"{'pass' if report[task_id]['passes'] else 'DUPLICATE'}")
        if report[task_id]["passes"]:
            gate.add(task_id, f, ln)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
