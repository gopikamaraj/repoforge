"""Stage 7: select up to 50 click commits before the pin that add or change option/argument/parameter behaviour.

Query (recorded verbatim in evidence/07-rq1.md):
  git -C workspace/click-full log --no-merges --format=%H%x09%as%x09%s cf19179 --
      src/click/core.py src/click/parser.py src/click/types.py click/core.py click/parser.py click/types.py
then keep a commit when
  * its subject matches (case-insensitive, whole word) one of: add, adds, added, support, supports, allow, allows,
    new, option, options, envvar, default, defaults, multiple;
  * it changes at least one non-test, non-doc .py file under src/click/ or click/ by more than whitespace,
    excluding commits whose subject marks them docs-only, typing-only or tests-only
    (typing|type hint|annotation|mypy|pyright|docs?|documentation|docstring|test(s)?|changelog|typo|release|
     version|merge|lint|format|style|refactor);
  * the newest 50 survivors (newest first) are taken.
Writes docs/research/phase0/evidence/07/selection.json with the diffstat of each.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLONE = ROOT / "workspace" / "click-full"
PIN = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"
PATHS = ["src/click/core.py", "src/click/parser.py", "src/click/types.py", "click/core.py", "click/parser.py",
         "click/types.py"]
KEEP = re.compile(r"\b(add|adds|added|support|supports|allow|allows|new|option|options|envvar|default|defaults|"
                  r"multiple)\b", re.IGNORECASE)
DROP = re.compile(r"\b(typing|type hints?|annotations?|mypy|pyright|docs?|documentation|docstrings?|tests?|"
                  r"changelog|typo|release|version|merge|lint|format|style|refactor)\b", re.IGNORECASE)


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(CLONE), *args], capture_output=True, text=True, check=True,
                          encoding="utf-8", errors="replace").stdout


def main() -> int:
    log = git("log", "--no-merges", "--format=%H%x09%as%x09%s", PIN, "--", *PATHS)
    picked = []
    scanned = 0
    for line in log.splitlines():
        sha, date, subject = line.split("\t", 2)
        scanned += 1
        if not KEEP.search(subject) or DROP.search(subject):
            continue
        stat = git("show", "--numstat", "-w", "--format=", sha)
        src = []
        for row in stat.splitlines():
            parts = row.split("\t")
            if len(parts) != 3:
                continue
            a, d, path = parts
            if path.endswith(".py") and (path.startswith("src/click/") or path.startswith("click/")) and \
                    a != "-" and int(a) + int(d) > 0:
                src.append({"path": path, "added": int(a), "removed": int(d)})
        if not src:
            continue
        picked.append({"sha": sha, "date": date, "subject": subject, "source_files": src})
        if len(picked) == 50:
            break
    out = ROOT / "docs" / "research" / "phase0" / "evidence" / "07"
    out.mkdir(parents=True, exist_ok=True)
    (out / "selection.json").write_text(json.dumps({"pin": PIN, "scanned": scanned, "picked": picked}, indent=1),
                                        encoding="utf-8", newline="\n")
    for p in picked:
        print(p["sha"][:8], p["date"], p["subject"][:90])
    print("scanned", scanned, "picked", len(picked))
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
