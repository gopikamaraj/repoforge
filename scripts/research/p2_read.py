"""Phase 2 Stage 1: save exactly what may be read for a blind commit: its full commit message and the lines its own
diff adds to CHANGES.rst / CHANGES.md (its CHANGES entry). Nothing else of the diff, none of its tests, none of its
source. Same reader as Phase 1's p1_heldout_read.py, with an output directory argument.

Usage: python scripts/research/p2_read.py <out-dir> <sha> [<sha> ...]
Writes <out-dir>/<sha8>.txt (the record of what was read).
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLONE = ROOT / "workspace" / "click-full"


def git(*a: str) -> str:
    return subprocess.run(["git", "-C", str(CLONE), *a], capture_output=True, text=True, encoding="utf-8",
                          errors="replace").stdout


def record(sha: str) -> str:
    msg = git("log", "-1", "--format=%H%n%as%n%B", sha)
    changes = git("show", "--format=", sha, "--", "CHANGES.rst", "CHANGES.md", "CHANGES")
    added = [ln[1:] for ln in changes.splitlines() if ln.startswith("+") and not ln.startswith("+++")]
    return (f"# What was read for blind commit {sha}\n\n## Commit message (git log -1 --format=%H%n%as%n%B)\n\n"
            f"{msg.strip()}\n\n## Lines the commit adds to CHANGES.rst / CHANGES.md\n\n"
            + ("\n".join(added) if added else "(none: the commit has no CHANGES entry)") + "\n")


def main(argv: list[str]) -> int:
    out = Path(argv[0])
    out.mkdir(parents=True, exist_ok=True)
    for sha in argv[1:]:
        text = record(sha)
        (out / f"{sha[:8]}.txt").write_text(text, encoding="utf-8", newline="\n")
        print(text)
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
