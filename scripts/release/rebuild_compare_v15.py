"""v1.5 Stage 3.1: rebuild all 34 shipped packages from their contracts with the merged code and compare each with the
shipped package (no model; Docker for the build's calibration). Same comparison as ``rebuild_compare.py`` (package tree
hash, differing files, ``repoforge-build.json`` minus the volatile fields), but over ``tasks/MANIFEST.json`` and with the
clone chosen by repository: click from ``workspace/click-full``, zod from the clone path given by ``--zod-clone``
(read only: ``task build`` snapshots it at the pin).

    python scripts/release/rebuild_compare_v15.py <baseline MANIFEST.json> <out.json> --zod-clone <path> [<id> ...]

Resumable: ids already in ``<out.json>`` are skipped.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load(name: str, rel: str):
    sp = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


BT = load("p5bt", "scripts/research/p5_build_twice.py")
MF = load("manifest", "scripts/release/manifest.py")


def build(contract: Path, out: Path, clone: Path) -> Path:
    proc = subprocess.run([str(BT.RF), "task", "build", str(contract), "--out", str(out), "--clone", str(clone)],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RuntimeError(f"build failed for {contract}: {(proc.stdout + proc.stderr)[-800:]}")
    return [p for p in out.iterdir() if (p / "repoforge-build.json").is_file()][0]


def one(item: dict, baseline: dict, clones: dict) -> dict:
    shipped = ROOT / item["path"]
    tmp = Path(tempfile.mkdtemp(prefix="release-v15-rebuild-"))
    row: dict = {"id": item["id"], "package": item["path"], "repo": item["repo_name"]}
    t0 = time.monotonic()
    try:
        pkg = None
        for attempt in range(2):
            try:
                pkg = build(ROOT / item["contract"], tmp / f"b{attempt}", clones[item["repo_name"]])
                break
            except RuntimeError as exc:
                row.setdefault("build_errors", []).append(str(exc)[-400:])
        if pkg is None:
            row["status"] = "UNVERIFIED: build failed"
            return row
        new_tree, shipped_tree = MF.tree(pkg), MF.tree(shipped)
        fa, fb = BT.files_of(pkg), BT.files_of(shipped)
        sa, sb = BT.stable(pkg / "repoforge-build.json"), BT.stable(shipped / "repoforge-build.json")
        row.update({"baseline_sha256": baseline.get(item["id"]), "shipped_sha256": shipped_tree, "rebuilt_sha256": new_tree,
                    "identical_to_baseline": (new_tree == baseline[item["id"]]) if item["id"] in baseline else None,
                    "identical_to_shipped": new_tree == shipped_tree,
                    "files_differ": sorted(k for k in set(fa) | set(fb) if fa.get(k) != fb.get(k)),
                    "build_json_fields_differ": sorted(k for k in set(sa) | set(sb) if sa.get(k) != sb.get(k))})
        row["status"] = "identical" if row["identical_to_shipped"] and not row["build_json_fields_differ"] else "differs"
    finally:
        row["seconds"] = round(time.monotonic() - t0, 1)
        shutil.rmtree(tmp, ignore_errors=True)
    return row


def main() -> None:
    args = sys.argv[1:]
    zod = Path(args[args.index("--zod-clone") + 1])
    rest = [a for i, a in enumerate(args) if a != "--zod-clone" and (i == 0 or args[i - 1] != "--zod-clone")]
    base = json.loads(Path(rest[0]).read_text(encoding="utf-8"))
    baseline = {t["id"]: t["package_sha256"] for t in base["tasks"]}
    out, only = Path(rest[1]), set(rest[2:])
    clones = {"click": BT.CLONE, "zod": zod}
    items = json.loads((ROOT / "tasks" / "MANIFEST.json").read_text(encoding="utf-8"))["tasks"]
    done = json.loads(out.read_text(encoding="utf-8")) if out.is_file() else {}
    for item in items:
        if (only and item["id"] not in only) or (not only and item["id"] in done):
            continue
        row = one(item, baseline, clones)
        done[item["id"]] = row
        out.write_text(json.dumps(done, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        print(item["id"], row["status"], row["seconds"], "s", row.get("files_differ", ""), flush=True)


if __name__ == "__main__":
    main()
