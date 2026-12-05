"""Stage 3: golden calibration. Generate tests from each golden IR spec, run them in Docker against click at
the pin and against Step 2's hand-written reference patch, and record per-test outcomes.

Usage: uv run --no-sync python scripts/research/stage3_calibrate.py [spec-id ...]
Writes docs/research/phase0/evidence/03/<id>/{test_generated.py, pin/, reference/, results.json}.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from repoforge.adapters.click_bindings.tests_render import render_module
from repoforge.ir import load_feature
from repoforge.synth.cases import derive_cases, differential_rows
from repoforge.adapters.click_bindings.dockerrun import run_tests

ROOT = Path(__file__).resolve().parents[2]
EVROOT = Path(os.environ.get("RESEARCH_EVIDENCE_ROOT") or (ROOT / "docs" / "research" / "phase0" / "evidence"))
EVID = EVROOT / "03"


def main(ids: list[str]) -> int:
    ps = subprocess.run(["docker", "ps", "--format", "{{.Names}}"], capture_output=True, text=True).stdout.split()
    foreign = [n for n in ps if not n.startswith("research-")]
    print("docker ps (foreign containers):", foreign or "none")
    for sid in ids or ["conflicts-with", "duration"]:
        f = load_feature(ROOT / "specs" / "click" / "golden" / f"{sid}.ir.yaml")
        cases = derive_cases(f)
        rows = differential_rows(f)
        src = render_module(f, cases, rows)
        out = EVID / sid
        out.mkdir(parents=True, exist_ok=True)
        (out / "test_generated.py").write_text(src, encoding="utf-8", newline="\n")
        ref = (ROOT / "contracts" / "click" / sid / "reference.diff").read_text(encoding="utf-8")
        res = {}
        for label, patch in (("pin", None), ("reference", ref)):
            r = run_tests({"test_generated.py": src}, patch, keep=out / label)
            res[label] = {"applied": r.applied, "returncode": r.returncode, "counts": r.counts(),
                          "outcomes": r.outcomes}
            print(sid, label, "applied" if r.applied else "NOT APPLIED", r.counts())
        meta = {c.case_id: {"op": c.op_id, "kind": c.kind, "label": c.label, "tags": c.tags, "public": c.public,
                            "guard": c.plain, "argv": list(c.inv.argv), "env": dict(c.inv.env),
                            "config": {k: repr(v) for k, v in c.inv.config.items()},
                            "defaults": {k: repr(v) for k, v in c.inv.defaults.items()},
                            "expected": ("ok" if c.outcome.ok else c.outcome.error.message)} for c in cases}
        (out / "results.json").write_text(json.dumps({"cases": meta, "runs": res}, indent=1, sort_keys=True),
                                          encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
