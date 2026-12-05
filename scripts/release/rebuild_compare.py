"""Final merge Stage 4.1: rebuild every shipped package from its contract with the merged code, and compare it with
the shipped package (no model; Docker for the build's calibration).

For each package in ``tasks/set.json``: ``repoforge task build <contract> --out <tmp> --clone workspace/click-full``
(``p5_build_twice.build``), then

- the package tree hash (``scripts/release/manifest.py``'s ``tree``: every file except ``repoforge-build.json``)
  against the hash recorded in the Stage 0 baseline (``tasks/MANIFEST.json`` at the start of the final merge);
- the files that differ from the shipped package, by SHA-256;
- ``repoforge-build.json`` against the shipped one, minus the volatile fields (``p5_build_twice.VOLATILE``).

Identical packages keep their Harbor evidence. A package that differs is listed with its differing files; the
regenerated Path task (Stage 2) is expected to differ from the baseline and to equal its re-validated package.
The rebuilt packages are deleted afterwards; nothing under ``tasks/`` is changed.

    python scripts/release/rebuild_compare.py <baseline MANIFEST.json> <out.json> [<id> ...]
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("p5bt", ROOT / "scripts" / "research" / "p5_build_twice.py")
BT = importlib.util.module_from_spec(spec)
spec.loader.exec_module(BT)  # type: ignore[union-attr]
spec2 = importlib.util.spec_from_file_location("manifest", ROOT / "scripts" / "release" / "manifest.py")
MF = importlib.util.module_from_spec(spec2)
spec2.loader.exec_module(MF)  # type: ignore[union-attr]


def one(item: dict, baseline: dict[str, str]) -> dict:
    shipped = ROOT / item["package"]
    tmp = Path(tempfile.mkdtemp(prefix="release-final-rebuild-"))
    row: dict = {"id": item["id"], "package": item["package"]}
    t0 = time.monotonic()
    try:
        pkg = None
        for attempt in range(2):
            try:
                pkg = BT.build(ROOT / item["contract"], tmp / f"b{attempt}")
                break
            except RuntimeError as exc:
                row.setdefault("build_errors", []).append(str(exc)[-400:])
        if pkg is None:
            row["status"] = "UNVERIFIED: build failed"
            return row
        new_tree, shipped_tree = MF.tree(pkg), MF.tree(shipped)
        fa, fb = BT.files_of(pkg), BT.files_of(shipped)
        sa, sb = BT.stable(pkg / "repoforge-build.json"), BT.stable(shipped / "repoforge-build.json")
        row.update({
            "baseline_sha256": baseline.get(item["id"]), "shipped_sha256": shipped_tree, "rebuilt_sha256": new_tree,
            "identical_to_baseline": new_tree == baseline.get(item["id"]),
            "identical_to_shipped": new_tree == shipped_tree,
            "files_differ": sorted(k for k in set(fa) | set(fb) if fa.get(k) != fb.get(k)),
            "build_json_fields_differ": sorted(k for k in set(sa) | set(sb) if sa.get(k) != sb.get(k)),
        })
        row["status"] = ("identical" if row["identical_to_shipped"] and not row["build_json_fields_differ"]
                         else "differs")
    finally:
        row["seconds"] = round(time.monotonic() - t0, 1)
        shutil.rmtree(tmp, ignore_errors=True)
    return row


def main() -> None:
    base = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    baseline = {t["id"]: t["package_sha256"] for t in base["tasks"]}
    out = Path(sys.argv[2])
    only = set(sys.argv[3:])
    items = json.loads((ROOT / "tasks" / "set.json").read_text(encoding="utf-8"))
    done = json.loads(out.read_text(encoding="utf-8")) if out.is_file() else {}
    for item in items:
        if (only and item["id"] not in only) or (not only and item["id"] in done):
            continue
        row = one(item, baseline)
        done[item["id"]] = row
        out.write_text(json.dumps(done, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        print(item["id"], row["status"], row["seconds"], "s", row.get("files_differ", ""), flush=True)


if __name__ == "__main__":
    main()
