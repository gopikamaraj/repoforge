"""v1.6 Stage 1.1: for all 11 variety packages, rebuild with the merged code (as ``rebuild_compare_v15.py`` does) and
record the unified diff of ``task.toml`` (shipped vs rebuilt), the list of differing files and the rebuilt snapshot id.

    python scripts/release/v16_snapshot_diff.py <out.json> --zod-clone <path>
"""

from __future__ import annotations

import difflib
import importlib.util
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sp = importlib.util.spec_from_file_location("rc15", ROOT / "scripts" / "release" / "rebuild_compare_v15.py")
RC = importlib.util.module_from_spec(sp)
sp.loader.exec_module(RC)  # type: ignore[union-attr]

out = Path(sys.argv[1])
zod = Path(sys.argv[sys.argv.index("--zod-clone") + 1])
clones = {"click": RC.BT.CLONE, "zod": zod}
items = [t for t in json.loads((ROOT / "tasks" / "MANIFEST.json").read_text(encoding="utf-8"))["tasks"] if t["set"] == "variety"]
done = json.loads(out.read_text(encoding="utf-8")) if out.is_file() else {}
for it in items:
    if it["id"] in done:
        continue
    tmp = Path(tempfile.mkdtemp(prefix="release-v16-snap-"))
    try:
        pkg = RC.build(ROOT / it["contract"], tmp / "b", clones[it["repo_name"]])
        shipped = ROOT / it["path"]
        a = (shipped / "task.toml").read_text(encoding="utf-8").splitlines()
        b = (pkg / "task.toml").read_text(encoding="utf-8").splitlines()
        diff = list(difflib.unified_diff(a, b, "shipped/task.toml", "rebuilt/task.toml", lineterm="", n=0))
        fa, fb = RC.BT.files_of(pkg), RC.BT.files_of(shipped)
        build = json.loads((pkg / "repoforge-build.json").read_text(encoding="utf-8"))
        done[it["id"]] = {"task_toml_diff": diff, "files_differ": sorted(k for k in set(fa) | set(fb) if fa.get(k) != fb.get(k)),
                          "rebuilt_snapshot_id": build.get("snapshot_id"),
                          "shipped_build_snapshot_id": json.loads((shipped / "repoforge-build.json").read_text(encoding="utf-8")).get("snapshot_id")}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    out.write_text(json.dumps(done, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(it["id"], done[it["id"]]["files_differ"], done[it["id"]]["rebuilt_snapshot_id"], flush=True)
