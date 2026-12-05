"""Phase 2 Stage 1.1/1.2: a fresh pool of click commits never examined in Phase 0 or 1.

Query (recorded verbatim in evidence/01-pool.md):
  git -C workspace/click-full log --no-merges --format=%H%x09%as%x09%s cf19179 --
      src/click/core.py src/click/parser.py src/click/types.py src/click/decorators.py
      click/core.py click/parser.py click/types.py click/decorators.py
then keep a commit when
  * it is not one of Phase 0's 50 selected commits (every commit Phase 0 or 1 examined is among them);
  * it changes at least one non-test, non-doc .py file under src/click/ or click/ by more than whitespace;
  * its subject does not mark it docs-, typing-, tests- or release-only (Phase 0's DROP regex);
  * filter A (first): its subject matches Phase 0's KEEP keyword regex. If A yields fewer than 24 commits with a
    parent at click >= 8.0, filter A is dropped (filter B: the other filters only). Which one applied is printed.
The click version at the parent is read from its packaging metadata: pyproject.toml ``version = ``, else
``__version__`` in (src/)click/__init__.py, else setup.cfg / setup.py. The CHANGES.rst/CHANGES.md version heading
nearest above the first ``Unreleased`` heading at the parent is recorded as a cross-check.

Writes docs/research/phase2/evidence/pool.json: every survivor with its parent version and era (>= 8.0 or < 8.0).
Scope (in or out) is decided afterwards from the message and CHANGES entry only (p2_read.py, 01-pool.md).
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLONE = ROOT / "workspace" / "click-full"
PIN = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"
FILES = ("core.py", "parser.py", "types.py", "decorators.py")
PATHS = [f"src/click/{f}" for f in FILES] + [f"click/{f}" for f in FILES]
KEEP = re.compile(r"\b(add|adds|added|support|supports|allow|allows|new|option|options|envvar|default|defaults|"
                  r"multiple)\b", re.IGNORECASE)
DROP = re.compile(r"\b(typing|type hints?|annotations?|mypy|pyright|docs?|documentation|docstrings?|tests?|"
                  r"changelog|typo|release|version|merge|lint|format|style|refactor)\b", re.IGNORECASE)
MIN_POOL = 24


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(CLONE), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stdout


def show(rev: str, path: str) -> str:
    return git("show", f"{rev}:{path}")


def version_at(rev: str) -> tuple[str | None, str]:
    py = show(rev, "pyproject.toml")
    m = re.search(r'^version\s*=\s*"([^"]+)"', py, re.M)
    if m:
        return m.group(1), "pyproject.toml"
    for init in ("src/click/__init__.py", "click/__init__.py"):
        m = re.search(r'^__version__\s*=\s*["\']([^"\']+)["\']', show(rev, init), re.M)
        if m:
            return m.group(1), init
    for f in ("setup.cfg", "setup.py"):
        m = re.search(r'version\s*=\s*["\']?([0-9][^"\'\s,]*)', show(rev, f))
        if m:
            return m.group(1), f
    return None, "none"


def changes_heading(rev: str) -> str | None:
    text = show(rev, "CHANGES.rst") or show(rev, "CHANGES.md")
    m = re.search(r"^Version\s+([0-9][0-9.a-z]*)", text, re.M)
    return m.group(1) if m else None


def major_minor(v: str | None) -> tuple[int, int]:
    if not v:
        return (0, 0)
    m = re.match(r"(\d+)\.(\d+)", v)
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def src_change(sha: str) -> list[dict]:
    out = []
    for row in git("show", "--numstat", "-w", "--format=", sha).splitlines():
        parts = row.split("\t")
        if len(parts) != 3:
            continue
        a, d, path = parts
        if path.endswith(".py") and (path.startswith("src/click/") or path.startswith("click/")) and a != "-" \
                and int(a) + int(d) > 0:
            out.append({"path": path, "added": int(a), "removed": int(d)})
    return out


def main() -> int:
    p0 = json.loads((ROOT / "docs/research/phase0/evidence/07/selection.json").read_text(encoding="utf-8"))
    examined = {c["sha"] for c in p0["picked"]}
    log = git("log", "--no-merges", "--format=%H%x09%as%x09%s", PIN, "--", *PATHS)
    base = []
    for line in log.splitlines():
        sha, date, subject = line.split("\t", 2)
        if sha in examined or DROP.search(subject):
            continue
        src = src_change(sha)
        if not src:
            continue
        parent = git("rev-parse", f"{sha}^").strip()
        ver, where = version_at(parent)
        base.append({"sha": sha, "date": date, "subject": subject, "source_files": src, "parent": parent,
                     "parent_version": ver, "version_from": where, "changes_heading": changes_heading(parent),
                     "era": ">=8.0" if major_minor(ver) >= (8, 0) else "<8.0", "keyword": bool(KEEP.search(subject))})
    a_modern = [c for c in base if c["keyword"] and c["era"] == ">=8.0"]
    filt = "A (Phase 0 keyword filter, uncapped)" if len(a_modern) >= MIN_POOL else "B (keyword filter dropped)"
    chosen = [c for c in base if c["keyword"]] if filt.startswith("A") else base
    out = ROOT / "docs/research/phase2/evidence/pool.json"
    out.write_text(json.dumps({"pin": PIN, "paths": PATHS, "excluded_phase0_selected": len(examined),
                               "survivors_any_keyword": len(base), "keyword_modern": len(a_modern), "filter": filt,
                               "modern": [c for c in chosen if c["era"] == ">=8.0"],
                               "older": [c for c in chosen if c["era"] == "<8.0"]}, indent=1) + "\n",
                   encoding="utf-8", newline="\n")
    print("survivors (no keyword filter):", len(base), "keyword & >=8.0:", len(a_modern), "->", filt)
    print("modern:", sum(c["era"] == ">=8.0" for c in chosen), "older:", sum(c["era"] == "<8.0" for c in chosen))
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
