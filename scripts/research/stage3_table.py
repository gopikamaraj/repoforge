"""Render the per-test outcome table for evidence/03-golden-calibration.md from results.json files."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EVID = ROOT / "docs" / "research" / "phase0" / "evidence" / "03"


def table(run_dir: str) -> str:
    r = json.loads((EVID / run_dir / "results.json").read_text(encoding="utf-8"))
    pin, ref = r["runs"]["pin"]["outcomes"], r["runs"]["reference"]["outcomes"]
    lines = [f"#### `{run_dir}`: {len(ref)} generated tests", "",
             "| Generated test | At pin | Step 2 hand-written reference |", "|---|---|---|"]
    for name in sorted(ref, key=lambda n: (n.startswith("test_differential"), n)):
        lines.append(f"| `{name}` | {pin.get(name, '-')} | {ref[name]} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    print("\n".join(table(d) for d in (argv or ["conflicts-with", "duration"])))
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
