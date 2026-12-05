"""Phase 3 Stage 2.1: golden calibration, model-only. Compile conflicts-with and duration at the pin with the
model rung alone (bindings and search off), then run Step 2's hand-written feature tests on the accepted patches
in Docker (hand bindings: 27/27 and 27/29).

Usage: python scripts/research/p3_golden.py <out-dir> [ids...]
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from p3_common import EV, ROOT, model, wait_docker  # noqa: E402

from repoforge.adapters.click_bindings.dockerrun import run_tests  # noqa: E402
from repoforge.adapters.click_bindings.llm_hooks import ClickHooks  # noqa: E402
from repoforge.ir import load_feature  # noqa: E402
from repoforge.synth.compile import compile_feature  # noqa: E402

PIN = ROOT / "workspace" / "click-pin"
SCRATCH = ROOT / "workspace" / "click-synth"


def main(argv: list[str]) -> int:
    out_root = Path(argv[0])
    m = model()
    for sid in argv[1:] or ["conflicts-with", "duration"]:
        foreign = wait_docker(EV / "docker-waits.log")
        f = load_feature(ROOT / "specs" / "click" / "golden" / f"{sid}.ir.yaml")
        out = out_root / sid
        out.mkdir(parents=True, exist_ok=True)
        res = compile_feature(f, PIN, SCRATCH, ladder=("llm",), model=m,
                              llm_opts={"stage": "2", "attempt": f"golden-{sid}", "hooks": ClickHooks(rows=40)})
        summary = {"feature": f.id, "foreign_containers_at_start": foreign, "rung": res.rung,
                   "patch": res.patch is not None, "llm": res.llm, "seconds": res.seconds}
        if res.patch:
            (out / "reference.diff").write_text(res.patch, encoding="utf-8", newline="\n")
            hand = (ROOT / "contracts" / "click" / sid / "test_feature.py").read_text(encoding="utf-8")
            r = run_tests({"test_feature.py": hand}, res.patch, keep=out / "hand-tests")
            summary["hand_tests"] = {"applied": r.applied, "counts": r.counts(),
                                     "failing": sorted(k for k, v in r.outcomes.items() if v != "passed")}
        (out / "summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(sid, json.dumps({k: v for k, v in summary.items() if k != "llm"}), flush=True)
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
