"""Phase 1 Stage 8.2: print and save exactly what may be read for a held-out commit: its full commit message
and the lines its own diff adds to CHANGES.rst / CHANGES.md (the CHANGES entry). Nothing else of the diff,
and none of its tests. Saves docs/research/phase1/evidence/08/read/<sha8>.txt (the record of what was read)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLONE = ROOT / "workspace" / "click-full"
OUT = ROOT / "docs" / "research" / "phase1" / "evidence" / "08" / "read"


def git(*a: str) -> str:
    return subprocess.run(["git", "-C", str(CLONE), *a], capture_output=True, text=True, encoding="utf-8").stdout


def main(argv: list[str]) -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for sha in argv:
        msg = git("log", "-1", "--format=%H%n%as%n%B", sha)
        changes = git("show", "--format=", sha, "--", "CHANGES.rst", "CHANGES.md")
        added = [ln[1:] for ln in changes.splitlines() if ln.startswith("+") and not ln.startswith("+++")]
        text = (f"# What was read for held-out commit {sha} (Stage 8.2)\n\n## Commit message (git log -1 --format=%H%n%as%n%B)\n\n"
                f"{msg.strip()}\n\n## Lines the commit adds to CHANGES.rst / CHANGES.md\n\n"
                + ("\n".join(added) if added else "(none: the commit has no CHANGES entry)") + "\n")
        (OUT / f"{sha[:8]}.txt").write_text(text, encoding="utf-8", newline="\n")
        print(text)
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
