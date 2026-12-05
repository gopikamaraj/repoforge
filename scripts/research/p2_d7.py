"""Phase 2 Stage 9: both D7 duplicate measures over every pair of task contracts (P2-D14).

* function level (D7, unchanged): Jaccard of the functions a reference patch touches
  (``repoforge.packaging.variation.measure``);
* changed-line level (P2-D14): Jaccard of ``file::function::+|-::text`` elements, one per changed non-blank,
  non-comment line, whitespace collapsed, identifiers new to the patch replaced by ``<new>``.

Usage: python scripts/research/p2_d7.py <out-dir> [<extra contract dir> ...]
Writes <out-dir>/d7.json and <out-dir>/d7.md. Threshold 0.5 for both (fixed before measuring).
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from itertools import combinations
from pathlib import Path

from repoforge.contracts.loader import load_contract
from repoforge.packaging.variation import _changed_lines, _enclosing, _function_spans, jaccard, measure

ROOT = Path(__file__).resolve().parents[2]
CLONE = ROOT / "workspace" / "click-full"
BASES = ("contracts/click", "contracts/research-ir", "contracts/click/generated")
IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
THRESHOLD = 0.5


def contract_dirs(extra: list[str]) -> list[Path]:
    out = [d for base in BASES for d in sorted((ROOT / base).iterdir()) if (d / "contract.toml").is_file()]
    return out + [Path(e) for e in extra]


def line_elements(diff: str, commit: str) -> set[str]:
    changed = _changed_lines(diff)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for rel in changed:
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            try:
                (root / rel).write_bytes(subprocess.run(["git", "-C", str(CLONE), "show", f"{commit}:{rel}"],
                                                        capture_output=True, check=True).stdout)
            except subprocess.CalledProcessError:
                pass
        old = {rel: (root / rel).read_text(encoding="utf-8") if (root / rel).exists() else "" for rel in changed}
        (root / "patch.diff").write_text(diff, encoding="utf-8", newline="\n")
        subprocess.run(["git", "apply", "patch.diff"], cwd=root, check=True, capture_output=True)
        new = {rel: (root / rel).read_text(encoding="utf-8") for rel in changed}
    out: set[str] = set()
    for rel, (removed, added) in changed.items():
        known = set(IDENT.findall(old[rel]))
        added_ids = {i for n in added for i in IDENT.findall(new[rel].splitlines()[n - 1])}
        fresh = added_ids - known
        for sign, source, lines in (("-", old[rel], removed), ("+", new[rel], added)):
            spans = _function_spans(source) if source and rel.endswith(".py") else []
            text_lines = source.splitlines()
            for n in lines:
                text = " ".join(text_lines[n - 1].split())
                if not text or text.startswith("#"):
                    continue
                text = IDENT.sub(lambda m: "<new>" if m.group(0) in fresh else m.group(0), text)
                fn = _enclosing(spans, n) if spans else "<file>"
                out.add(f"{rel}::{fn}::{sign}::{text}")
    return out


def main(argv: list[str]) -> int:
    out_dir = Path(argv[0])
    dirs = contract_dirs(argv[1:])
    rows = measure(dirs, CLONE)
    lines = {}
    for d, m in zip(dirs, rows):
        c = load_contract(d)
        lines[m.name] = line_elements(c.read(c.contract.reference_patch).decode("utf-8"), c.contract.repo.commit)
    funcs = {m.name: m.functions for m in rows}
    pairs = []
    for a, b in combinations(sorted(funcs), 2):
        pairs.append({"a": a, "b": b, "function": round(jaccard(funcs[a], funcs[b]), 3),
                      "line": round(jaccard(lines[a], lines[b]), 3)})
    report = {"threshold": THRESHOLD, "measures": {"function": "D7 (unchanged)", "line": "P2-D14"},
              "tasks": {k: {"functions": sorted(funcs[k]), "line_elements": len(lines[k])} for k in sorted(funcs)},
              "pairs": pairs}
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "d7.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
    md = ["| task A | task B | function Jaccard | changed-line Jaccard |", "|---|---|---|---|"]
    for p in pairs:
        if p["function"] > 0 or p["line"] > 0:
            f = f"**{p['function']}**" if p["function"] >= THRESHOLD else str(p["function"])
            ln = f"**{p['line']}**" if p["line"] >= THRESHOLD else str(p["line"])
            md.append(f"| {p['a']} | {p['b']} | {f} | {ln} |")
    md.append("")
    md.append(f"{len(pairs)} pairs; pairs with both measures 0 are omitted. Bold: at or above {THRESHOLD}.")
    (out_dir / "d7.md").write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
