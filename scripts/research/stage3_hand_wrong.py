"""Stage 3 extra: run the IR-generated tests against Step 2's hand-written wrong patches (do they catch them?)."""

from __future__ import annotations

import json
from pathlib import Path

from repoforge.adapters.click_bindings.dockerrun import run_tests

ROOT = Path(__file__).resolve().parents[2]
EVID = ROOT / "docs" / "research" / "phase0" / "evidence" / "03"


def main() -> int:
    summary = {}
    for sid in ("conflicts-with", "duration"):
        src = (EVID / sid / "test_generated.py").read_text(encoding="utf-8")
        for w in sorted((ROOT / "contracts" / "click" / sid / "wrong").glob("*.diff")):
            r = run_tests({"test_generated.py": src}, w.read_text(encoding="utf-8"), keep=EVID / sid / f"wrong-{w.stem}")
            failed = sorted(k for k, v in r.outcomes.items() if v != "passed")
            summary[f"{sid}/{w.stem}"] = {"applied": r.applied, "counts": r.counts(), "failing_tests": failed}
            print(sid, w.stem, "applied" if r.applied else "NOT APPLIED", r.counts(), failed[:5])
    (EVID / "hand-wrong-patches.json").write_text(json.dumps(summary, indent=1), encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
