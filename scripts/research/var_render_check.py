"""Byte-identity check without Docker: every shipped package, re-rendered from its contract by the current code, equals
the shipped files (the two id lists, ``task.toml``'s calibrated counts and the build record come from calibration, so
those are compared by ``scripts/release/rebuild_compare.py``).

    python scripts/research/var_render_check.py <out.json>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from repoforge.contracts.loader import load_contract
from repoforge.packaging.render import render

ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    items = json.loads((ROOT / "tasks" / "set.json").read_text(encoding="utf-8"))
    report = {}
    for it in items:
        pkg = ROOT / it["package"]
        files = render(load_contract(ROOT / it["contract"]), pkg)
        differ = sorted(rel for rel, data in files.items()
                        if rel != "task.toml" and (not (pkg / rel).is_file() or (pkg / rel).read_bytes() != data))
        new = files["task.toml"].decode().splitlines()
        old = (pkg / "task.toml").read_text(encoding="utf-8").splitlines()
        calibrated = ("feature_tests = ", "regression_tests = ", "repoforge_snapshot_id = ")
        if [x for x in old if not x.startswith(calibrated)] != new:
            differ.append("task.toml")
        report[it["id"]] = differ
    bad = {k: v for k, v in report.items() if v}
    out = {"packages": len(report), "rendered_identical": len(report) - len(bad), "differ": bad}
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(out)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
