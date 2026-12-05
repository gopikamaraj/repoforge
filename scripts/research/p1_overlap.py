"""Phase 1 Stage 7.2: the D7 anchor-overlap score of candidate specs, measured BEFORE building them.

For each candidate spec: compile its reference at the pin (the same compiler the pipeline uses), map the
patch's changed lines to the enclosing functions exactly as ``repoforge variation report`` does
(``repoforge.packaging.variation``), and compute the functions-touched Jaccard against every existing
contract (Step 2's five in contracts/click/, Phase 0's in contracts/research-ir/, and Step 3's in
contracts/click/generated/ for information). D7: a candidate is a duplicate if any Jaccard >= 0.5.

Usage: python scripts/research/p1_overlap.py <spec.ir.yaml> ... -> docs/research/phase1/evidence/07/overlap.json
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from repoforge.ir import load_feature
from repoforge.packaging.variation import _changed_lines, _enclosing, _function_spans, jaccard, measure
from repoforge.synth.compile import compile_feature

ROOT = Path(__file__).resolve().parents[2]
PIN = ROOT / "workspace" / "click-pin"
SCRATCH = ROOT / "workspace" / "click-synth"
CLONE = ROOT / "workspace" / "click-full"
OUT = ROOT / "docs" / "research" / "phase1" / "evidence" / "07"


def functions_of(diff: str, commit: str) -> set[str]:
    out: set[str] = set()
    changed = _changed_lines(diff)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for rel in changed:
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_bytes(subprocess.run(["git", "-C", str(CLONE), "show", f"{commit}:{rel}"],
                                                    capture_output=True, check=True).stdout)
        old = {rel: (root / rel).read_text(encoding="utf-8") for rel in changed}
        (root / "patch.diff").write_text(diff, encoding="utf-8", newline="\n")
        subprocess.run(["git", "apply", "patch.diff"], cwd=root, check=True, capture_output=True)
        new = {rel: (root / rel).read_text(encoding="utf-8") for rel in changed}
    for rel, (removed, added) in changed.items():
        for source, lines in ((old[rel], removed), (new[rel], added)):
            spans = _function_spans(source) if source else []
            out |= {f"{rel}::{_enclosing(spans, n)}" for n in lines}
    return out


def main(argv: list[str]) -> int:
    candidates = [load_feature(s) for s in argv]
    ids = {f.id for f in candidates}  # a candidate's own earlier contract (a previous attempt) is not "existing"
    existing_dirs = [d for base in ("contracts/click", "contracts/research-ir", "contracts/click/generated")
                     for d in sorted((ROOT / base).iterdir()) if (d / "contract.toml").is_file()
                     and d.name not in ids]
    existing = {m.name: m.functions for m in measure(existing_dirs, CLONE)}
    OUT.mkdir(parents=True, exist_ok=True)
    report = {"threshold": 0.5, "existing": {k: sorted(v) for k, v in existing.items()}, "candidates": {}}
    for f in candidates:
        res = compile_feature(f, PIN, SCRATCH)
        if res.patch is None:
            report["candidates"][f.id] = {"compiled": False, "unresolved": res.unresolved, "log": res.log[-5:]}
            print(f.id, "DID NOT COMPILE", res.unresolved, res.log[-2:])
            continue
        fn = functions_of(res.patch, f.repo.commit)
        scores = {k: round(jaccard(fn, v), 3) for k, v in existing.items()}
        worst = max(scores.items(), key=lambda kv: kv[1])
        report["candidates"][f.id] = {"compiled": True, "functions": sorted(fn), "jaccard": scores,
                                      "max": {"with": worst[0], "jaccard": worst[1]},
                                      "duplicate": worst[1] >= 0.5, "tries": res.tried,
                                      "determinism": res.determinism}
        print(f.id, "functions", sorted(fn), "max", worst, "DUPLICATE" if worst[1] >= 0.5 else "ok")
    # Stage 7 retry: the candidates against each other (each built task becomes "existing" for the next)
    fns = {k: set(v["functions"]) for k, v in report["candidates"].items() if v.get("compiled")}
    report["pairwise"] = {f"{a} ~ {b}": round(jaccard(fns[a], fns[b]), 3)
                          for i, a in enumerate(fns) for b in list(fns)[i + 1:]}
    for k, v in report["pairwise"].items():
        print("pairwise", k, v, "DUPLICATE" if v >= 0.5 else "ok")
    (OUT / "overlap.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
