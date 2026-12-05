"""Phase 2 Stage 9.3: the surviving envvar-default mutant (Phase 1, m1-flip-precedence-color-src).

1. The IR mutant (config over cli for --color) is NOT equivalent to the spec under the interpreter.
2. The compiled mutant patch is: the precedence binding emits one `if getattr(self, 'envvar_default', None):`
   block per resolve_precedence op, and every block has the same guard. Only the first block can run, so every
   option with the keyword gets the first block's source order. This script reads that order from the patch,
   builds the feature the compiled code realises (every keyword-bound precedence op takes it), and compares it with
   the spec under the interpreter (``synth.mutants.equivalent``: derived cases, 500+500 seeded rows, guards,
   declarations, help).
Usage: python scripts/research/p2_survivor.py <out.json>
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from repoforge.ir import load_feature
from repoforge.ir.models import Feature
from repoforge.synth.mutants import equivalent, mutants

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "specs" / "click" / "new-p1" / "envvar-default.ir.yaml"
DIFF = ROOT / "docs" / "research" / "phase1" / "evidence" / "07" / "envvar-default" / "mutants" / \
    "m1-flip-precedence-color-src.diff"
SOURCE = {"COMMANDLINE": "cli", "DEFAULT_MAP": "config", "ENVIRONMENT": "env", "DEFAULT": "default"}


def blocks(diff: str) -> list[list[str]]:
    out: list[list[str]] = []
    for line in diff.splitlines():
        if line.startswith("+") and "if getattr(self, 'envvar_default', None):" in line and "extra_items" not in line:
            out.append([])
        m = re.search(r"return (?:value|UNSET), ParameterSource\.(\w+)", line)
        if line.startswith("+") and m and out:
            src = SOURCE[m.group(1)]
            if src not in out[-1]:
                out[-1].append(src)
    return [b for b in out if b]


def main(argv: list[str]) -> int:
    f = load_feature(SPEC)
    m1 = next(m for m in mutants(f) if m.id.startswith("m1-flip-precedence-color"))
    ir_eq = equivalent(f, m1.feature)
    bl = blocks(DIFF.read_text(encoding="utf-8"))
    reachable = bl[0]
    keyword_params = {p.name for p in f.command.params if p.api_args.get("envvar_default")}
    data = f.model_dump(mode="json")
    for o in data["ops"]:
        if o["op"] == "resolve_precedence" and o["param"] in keyword_params:
            o["order"] = [s for s in reachable if s in o["order"]]
    realised = Feature.model_validate(data)
    real_eq = equivalent(f, realised)
    report = {"mutant": m1.id, "breaks": m1.breaks,
              "ir_mutant_vs_spec": ir_eq,
              "compiled_blocks_in_order": bl, "reachable_block": reachable,
              "keyword_params": sorted(keyword_params),
              "realised_vs_spec": real_eq,
              "conclusion": ("equivalent as compiled: the flipped order is emitted in an unreachable block "
                             "(same guard as an earlier block), so the patch behaves as the reference; "
                             "the IR mutant itself is distinguishable")
              if real_eq["equivalent"] and not ir_eq["equivalent"] else "see the fields"}
    Path(argv[0]).parent.mkdir(parents=True, exist_ok=True)
    Path(argv[0]).write_text(json.dumps(report, indent=1, default=str) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=1, default=str))
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
