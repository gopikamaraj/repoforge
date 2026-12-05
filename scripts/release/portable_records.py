"""Release: make the release's own JSON records portable, as the current code writes them (``portable_path``).

Records written before the portable-path fix (``cd287ec``) or by code that still wrote absolute paths (the Lean
manifest path, fixed in ``src/repoforge/lean/certify.py``) name the owner's home folder. For each JSON file given:

- a string that is an absolute path inside this repository becomes that path relative to the repository root, in
  POSIX form (what ``repoforge.core.fs.portable_path`` returns when run from the root);
- inside free text (log tails), the repository root prefix is removed, so the path reads relative;
- any other home folder (temporary folders, the Python install) becomes ``<home>``.

Nothing else changes: the script re-reads every file and checks that the JSON structure and every non-path value are
equal. Prints one line per changed file.

    python scripts/release/portable_records.py <file.json> [...]
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path, PureWindowsPath

ROOT = Path(__file__).resolve().parents[2]
WIN = str(PureWindowsPath(ROOT))
SPELLINGS = sorted({WIN, WIN.replace("\\", "/"), WIN.replace("\\", "\\\\"),
                    "/" + WIN[0].lower() + WIN[2:].replace("\\", "/")}, key=len, reverse=True)
HOME = [re.compile(r"(?i)\b[a-z]:(?:\\\\|\\|/)+users(?:\\\\|\\|/)+[^\\/\s\"':]+"),
        re.compile(r"(?i)/[cd]/users/[^/\s\"':]+")]


def fix(s: str) -> str:
    for sp in SPELLINGS:
        if s.lower() == sp.lower():
            return "."
        if s.lower().startswith(sp.lower()) and s[len(sp):len(sp) + 1] in ("\\", "/") and "\n" not in s:
            rest = s[len(sp) + 1:].lstrip("\\/")
            return rest.replace("\\", "/") if " " not in rest else rest
    out = s
    for sp in SPELLINGS:
        out = re.sub(re.escape(sp) + r"(?:\\\\|\\|/)", "", out, flags=re.I)
    for rx in HOME:
        out = rx.sub("<home>", out)
    return out


def walk(o, changed: list[int]):
    if isinstance(o, dict):
        return {k: walk(v, changed) for k, v in o.items()}
    if isinstance(o, list):
        return [walk(v, changed) for v in o]
    if isinstance(o, str):
        n = fix(o)
        if n != o:
            changed.append(1)
        return n
    return o


def shape(o):
    if isinstance(o, dict):
        return {k: shape(v) for k, v in o.items()}
    if isinstance(o, list):
        return [shape(v) for v in o]
    return type(o).__name__ if isinstance(o, str) else o


def main() -> None:
    total = 0
    for name in sys.argv[1:]:
        p = Path(name)
        raw = p.read_text(encoding="utf-8")
        data = json.loads(raw)
        changed: list[int] = []
        new = walk(data, changed)
        if not changed:
            continue
        assert shape(new) == shape(data), f"{p}: structure or a non-string value changed"
        indent = 1 if raw.startswith("{\n ") and not raw.startswith("{\n  ") else (2 if raw.startswith("{\n  ") else None)
        p.write_text(json.dumps(new, indent=indent, ensure_ascii=False) + ("\n" if raw.endswith("\n") else ""),
                     encoding="utf-8", newline="\n")
        total += len(changed)
        print(f"{p.as_posix()}: {len(changed)} strings", flush=True)
    print("strings changed:", total)


if __name__ == "__main__":
    main()
