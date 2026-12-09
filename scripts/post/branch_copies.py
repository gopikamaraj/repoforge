"""Copy, byte for byte, the files the UI pages read from research branches into ``docs/branch-copies/<ref>/<path>``.

A public clone has no research branches; ``ui/sources.py`` reads these copies when a branch is absent. The sources
are found in the UI code and content (every ``<ref>:<path>`` string), so the list is never typed by hand.
``MANIFEST.json`` records each file's branch, the branch head it was copied from and its sha256.

    python scripts/post/branch_copies.py
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
UI = ROOT / "src" / "repoforge" / "ui"
OUT = ROOT / "docs" / "branch-copies"
SRC = re.compile(r"\b((?:research|release|ui|demo|tools)/[A-Za-z0-9._-]+):([A-Za-z0-9_./-]+\.[A-Za-z0-9]+)")


def git(*args: str) -> bytes:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, check=True).stdout


def main() -> int:
    found: set[tuple[str, str]] = set()
    for f in sorted(UI.rglob("*")):
        if f.suffix in (".py", ".js", ".yaml", ".md") and "__pycache__" not in f.parts:
            found |= set(SRC.findall(f.read_text(encoding="utf-8")))
    rows = []
    for ref, path in sorted(found):
        data = git("show", f"{ref}:{path}")
        head = git("rev-parse", f"{ref}^{{commit}}").decode().strip()
        dst = OUT / ref / path
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
        rows.append({"source": f"{ref}:{path}", "branch_head": head, "sha256": hashlib.sha256(data).hexdigest(),
                     "bytes": len(data)})
    (OUT / "MANIFEST.json").write_text(json.dumps({"what": "byte-for-byte copies of the research-branch files the UI "
                                                           "pages read; used only when the branch is not in the clone",
                                                   "files": rows}, indent=1) + "\n", encoding="utf-8")
    for r in rows:
        print(r["source"], r["bytes"], r["branch_head"][:8])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
