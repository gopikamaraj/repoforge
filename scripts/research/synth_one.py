"""Compile one IR spec into a reference patch (Stage 4). Usage: synth_one.py <spec.ir.yaml> <out-dir> [--verbose]

Writes <out-dir>/reference.diff (if every hole resolved) and <out-dir>/synthesis.json (holes, tries, log).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from repoforge.ir import load_feature
from repoforge.synth.compile import compile_feature

ROOT = Path(__file__).resolve().parents[2]
PIN = ROOT / "workspace" / "click-pin"
SCRATCH = ROOT / "workspace" / "click-synth"


def main(argv: list[str]) -> int:
    spec, out = Path(argv[0]), Path(argv[1])
    f = load_feature(spec)
    res = compile_feature(f, PIN, SCRATCH, verbose="--verbose" in argv)
    out.mkdir(parents=True, exist_ok=True)
    if res.patch is not None:
        (out / "reference.diff").write_text(res.patch, encoding="utf-8", newline="\n")
    (out / "synthesis.json").write_text(json.dumps({
        "feature": f.id, "spec": spec.as_posix(), "provenance_of_spec": f.provenance,
        "patch_produced": res.patch is not None, "tries": res.tried, "seconds": res.seconds,
        "determinism": res.determinism, "holes": res.holes, "unresolved": res.unresolved, "log": res.log,
    }, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps({"feature": f.id, "patch": res.patch is not None, "tries": res.tried, "seconds": res.seconds,
                      "determinism": res.determinism}, indent=1))
    return 0 if res.patch is not None else 1


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
