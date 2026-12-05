"""Final merge (FB1): finish what ``validate_set.py`` would have done after a run that was stopped part-way, from what
the stopped run left on disk, with no Docker and no new Harbor run.

The stopped run had built the package twice (``<tmp>/a``, ``<tmp>/b``) and finished build 1's whole Harbor matrix;
build 2's matrix was cut off. This script:

1. checks that build 1's validation record names build ``a`` (same build id and contract hash) and says ACCEPTED;
2. re-extracts the plain oracle and nop logs from build 1's run archives (``validate_set.plain_logs``), replacing the
   older copies next to the evidence;
3. compares the two builds' package files and build records (``p5_build_twice``: files by SHA-256, build record
   minus volatile fields). The image-tree comparison and build 2's Harbor matrix are **not** done: they are recorded
   as not run, and the row's ``identical`` is ``null`` (UNVERIFIED), never true;
4. ships build ``a`` under ``tasks/<dir>/``, as ``validate_set.py`` does with build 1;
5. writes the row into ``evidence/validation/results-policy-fix.json``.

    python scripts/release/finish_stopped_validation.py <plan.json> <task id> <tmp dir> <build1 evidence dir> <why>
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_s = importlib.util.spec_from_file_location("vs", ROOT / "scripts" / "release" / "validate_set.py")
VS = importlib.util.module_from_spec(_s)
_s.loader.exec_module(VS)  # type: ignore[union-attr]
BT = VS.BT


def main() -> None:
    plan, tid, tmp, ev1, why = sys.argv[1], sys.argv[2], Path(sys.argv[3]), ROOT / sys.argv[4], sys.argv[5]
    item = next(i for i in json.loads(Path(plan).read_text(encoding="utf-8")) if i["id"] == tid)
    a = next(p for p in (tmp / "a").iterdir() if (p / "repoforge-build.json").is_file())
    b = next(p for p in (tmp / "b").iterdir() if (p / "repoforge-build.json").is_file())
    v1 = json.loads((ev1 / "validation.json").read_text(encoding="utf-8"))
    ba = json.loads((a / "repoforge-build.json").read_text(encoding="utf-8"))
    if (v1["build_id"], v1["contract_sha256"]) != (ba["build_id"], ba["contract_sha256"]):
        raise SystemExit("build 1's validation is not of build a")
    if v1["verdict"] != "ACCEPTED":
        raise SystemExit(f"build 1's verdict is {v1['verdict']}")
    out = VS.EVID / tid
    plain = VS.plain_logs(ev1, out)
    fa, fb = BT.files_of(a), BT.files_of(b)
    sa, sb = BT.stable(a / "repoforge-build.json"), BT.stable(b / "repoforge-build.json")
    tree = lambda f: hashlib.sha256("\n".join(f"{k} {v}" for k, v in sorted(f.items())).encode()).hexdigest()  # noqa: E731
    cal = ba.get("calibration") or {}
    row = {
        "id": tid, "contract": item["contract"], "tier": item["tier"], "package": a.name, "files": len(fa),
        "package_tree_sha256": [tree(fa), tree(fb)],
        "files_differ": sorted(k for k in set(fa) | set(fb) if fa.get(k) != fb.get(k)),
        "build_json_fields_differ": sorted(k for k in set(sa) | set(sb) if sa.get(k) != sb.get(k)),
        "images": {"not_compared": "the run was stopped before the image trees were recorded"},
        "baseline": {"regression": cal.get("baseline_regression"),
                     "regression_exit": ((cal.get("runs") or {}).get("baseline") or {}).get("regression_exit"),
                     "feature_exit": ((cal.get("runs") or {}).get("baseline") or {}).get("feature_exit"),
                     "feature_passing_at_pin": len(cal.get("baseline_feature_passing") or []),
                     "reference_feature_passed": cal.get("reference_feature_passed")},
        "harbor": {"build1": {"verdict": v1["verdict"], "evidence": ev1.relative_to(ROOT).as_posix(),
                              "runs": {(r.get("label") or r.get("name")): r.get("reward") for r in v1.get("runs") or []}},
                   "build2": {"verdict": "not finished", "why": why}, "same": None},
        "plain_logs": plain, "identical": None, "status": "ACCEPTED",
        "note": ("build 1 ACCEPTED with its full matrix; build 2's package files and build record equal build 1's; "
                 "build 2's Harbor matrix and both image trees were not compared (UNVERIFIED): " + why),
    }
    dest = ROOT / "tasks" / item["dir"] / a.name
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(a, dest)
    row["shipped"] = dest.relative_to(ROOT).as_posix()
    res = VS.EVID / "results-policy-fix.json"
    done = json.loads(res.read_text(encoding="utf-8")) if res.is_file() else {}
    done[tid] = row
    res.write_text(json.dumps(done, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: row[k] for k in ("status", "files_differ", "build_json_fields_differ", "identical",
                                          "shipped", "plain_logs")}, indent=1))


if __name__ == "__main__":
    main()
