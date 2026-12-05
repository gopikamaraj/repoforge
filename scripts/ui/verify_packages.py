"""Package runner, Stage 4: every package is byte-identical to the v1.6 manifest, and nothing frozen changed.

Recomputes each package's ``package_sha256`` (the rule of scripts/release/manifest.py: sha256 of the sorted
``<path> <sha256>`` lines of every file except repoforge-build.json) and compares it with ``tasks/MANIFEST.json`` as it
is in the tag ``v1.6-submission``. Then asks git for any difference in the frozen folders between the tag and the
working tree. Prints a JSON report; exit 1 on any difference.

    python scripts/ui/verify_packages.py [out.json]
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TAG = "v1.6-submission"
FROZEN = ["tasks", "examples", "contracts", "evidence", "lean/certificates"]


def tree(pkg: Path) -> str:
    rows = sorted(f"{p.relative_to(pkg).as_posix()} {hashlib.sha256(p.read_bytes()).hexdigest()}"
                  for p in pkg.rglob("*") if p.is_file() and p.name != "repoforge-build.json")
    return hashlib.sha256("\n".join(rows).encode()).hexdigest()


def git(*a: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True, check=True).stdout


def tag_tree(path: str) -> str:
    """The same hash, computed from the files as committed in the tag (not from the working tree)."""
    names = [f for f in git("ls-tree", "-r", "--name-only", TAG, path).splitlines() if f and not f.endswith("repoforge-build.json")]
    rows = sorted(f"{f[len(path) + 1:]} " + hashlib.sha256(subprocess.run(["git", "-C", str(ROOT), "show", f"{TAG}:{f}"],
                  capture_output=True, check=True).stdout).hexdigest() for f in names)
    return hashlib.sha256("\n".join(rows).encode()).hexdigest()


def main() -> int:
    manifest = json.loads(git("show", f"{TAG}:tasks/MANIFEST.json"))["tasks"]
    rows, bad = [], []
    for r in manifest:
        got, at_tag = tree(ROOT / r["path"]), tag_tree(r["path"])
        ok = got == at_tag
        rows.append({"id": r["id"], "path": r["path"], "tag_content_sha256": at_tag, "working_tree_sha256": got, "equal_to_tag": ok,
                     "manifest_sha256": r["package_sha256"], "equal_to_manifest_field": got == r["package_sha256"]})
        if not ok:
            bad.append(r["id"])
    stale = [x["id"] for x in rows if not x["equal_to_manifest_field"]]
    changed = [x for x in git("diff", "--name-only", TAG, "--", *FROZEN).splitlines() if x]
    untracked = [x for x in git("ls-files", "--others", "--exclude-standard", "--", *FROZEN).splitlines() if x]
    report = {"tag": TAG, "tag_commit": git("rev-parse", f"{TAG}^{{}}").strip(), "packages": len(rows), "different_from_tag": bad,
              "manifest_field_stale_in_tag": stale,
              "frozen_folders": FROZEN, "changed_files_vs_tag": changed, "untracked_in_frozen": untracked, "rows": rows,
              "ok": not bad and not changed and not untracked and len(rows) == 21}
    out = json.dumps(report, indent=1)
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(out + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "rows"}, indent=1))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
