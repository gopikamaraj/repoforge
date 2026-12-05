"""Stage 4: golden synthesis. Compile conflicts-with and duration from their IR, then run Step 2's
hand-written feature tests (and the IR-generated tests) against the synthesised patches in Docker.

Writes docs/research/phase0/evidence/04/<id>/{reference.diff, synthesis.json, hand-tests/, ir-tests/, summary.json}.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from repoforge.ir import load_feature
from repoforge.synth.compile import compile_feature
from repoforge.adapters.click_bindings.dockerrun import run_tests

ROOT = Path(__file__).resolve().parents[2]
EVROOT = Path(os.environ.get("RESEARCH_EVIDENCE_ROOT") or (ROOT / "docs" / "research" / "phase0" / "evidence"))
EVID = EVROOT / "04"
PIN = ROOT / "workspace" / "click-pin"
SCRATCH = ROOT / "workspace" / "click-synth"


def main(ids: list[str]) -> int:
    print("foreign containers:", [n for n in subprocess.run(["docker", "ps", "--format", "{{.Names}}"],
                                                            capture_output=True, text=True).stdout.split()
                                  if not n.startswith("research-")] or "none")
    for sid in ids or ["conflicts-with", "duration"]:
        f = load_feature(ROOT / "specs" / "click" / "golden" / f"{sid}.ir.yaml")
        out = EVID / sid
        out.mkdir(parents=True, exist_ok=True)
        res = compile_feature(f, PIN, SCRATCH)
        (out / "synthesis.json").write_text(json.dumps({
            "feature": f.id, "patch_produced": res.patch is not None, "tries": res.tried, "seconds": res.seconds,
            "determinism": res.determinism, "holes": res.holes, "unresolved": res.unresolved, "log": res.log},
            indent=1), encoding="utf-8", newline="\n")
        summary = {"synthesis": {"patch": res.patch is not None, "tries": res.tried, "seconds": res.seconds,
                                 "determinism": res.determinism}}
        if res.patch is None:
            print(sid, "NO PATCH", res.unresolved)
            (out / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8", newline="\n")
            continue
        (out / "reference.diff").write_text(res.patch, encoding="utf-8", newline="\n")
        hand = (ROOT / "contracts" / "click" / sid / "test_feature.py").read_text(encoding="utf-8")
        r = run_tests({"test_feature.py": hand}, res.patch, keep=out / "hand-tests")
        summary["hand_tests"] = {"applied": r.applied, "counts": r.counts(),
                                 "failing": sorted(k for k, v in r.outcomes.items() if v != "passed")}
        gen = (EVROOT / "03" / sid / "test_generated.py").read_text(
            encoding="utf-8")
        r2 = run_tests({"test_generated.py": gen}, res.patch, keep=out / "ir-tests")
        summary["ir_tests"] = {"applied": r2.applied, "counts": r2.counts(),
                               "failing": sorted(k for k, v in r2.outcomes.items() if v != "passed")}
        (out / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8", newline="\n")
        print(sid, json.dumps(summary))
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
