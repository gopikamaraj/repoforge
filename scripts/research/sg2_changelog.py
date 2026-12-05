"""Round 2, Stage 3: select click's new-feature changelog entries for 8.0.0-8.5.1 (rules: specgen2/range/RULES.md).

    python scripts/research/sg2_changelog.py select   -> range/entries.json (selection by code)
    python scripts/research/sg2_changelog.py score    -> range/summary.json (needs range/labels.json)
"""

from __future__ import annotations

import collections
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "research" / "specgen2" / "range"
PIN = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"
START = re.compile(r"^(?:add|adds|added|adding|allow|allows|allowed|support|supports|supported|new|introduce|"
                   r"introduces|introduced|expose|exposes|exposed)\b", re.I)
CONTAINS = re.compile(r"\bnew (?:parameter|option|argument|keyword)s?\b", re.I)


def entries() -> list[dict]:
    text = subprocess.run(["git", "-C", str(ROOT / "workspace" / "click-pin"), "show", f"{PIN}:CHANGES.md"],
                          capture_output=True, text=True, encoding="utf-8", check=True).stdout
    out, version, cur = [], None, None
    for ln in text.splitlines():
        m = re.match(r"^## Version (\S+)", ln)
        if m:
            version = m.group(1)
            cur = None
            continue
        if version is None:
            continue
        major = version.split(".")[0]
        if major != "8":
            break
        if ln.startswith("- "):
            cur = {"version": version, "text": ln[2:].strip()}
            out.append(cur)
        elif cur is not None and ln.startswith("  ") and ln.strip():
            cur["text"] += " " + ln.strip()
        elif not ln.strip():
            cur = None
    return out


def select() -> None:
    allv = entries()
    sel = []
    for e in allv:
        t = re.sub(r"^[`*_\s]+", "", e["text"])
        if START.match(t) or CONTAINS.search(t):
            sel.append({"id": f"e{len(sel) + 1:03d}", **e})
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "entries.json").write_text(json.dumps({"all_entries_8x": len(allv), "selected": sel}, indent=1) + "\n",
                                      encoding="utf-8", newline="\n")
    print(len(allv), "entries in 8.x;", len(sel), "selected")


def score() -> None:
    sel = json.loads((OUT / "entries.json").read_text(encoding="utf-8"))["selected"]
    labels = json.loads((OUT / "labels.json").read_text(encoding="utf-8"))
    missing = [e["id"] for e in sel if e["id"] not in labels]
    if missing:
        raise SystemExit(f"unlabelled: {missing}")
    v = collections.Counter(labels[e["id"]]["verdict"] for e in sel)
    surf = collections.Counter(labels[e["id"]]["surface"] for e in sel)
    reasons = collections.Counter(labels[e["id"]].get("reason", "") for e in sel
                                  if labels[e["id"]]["verdict"] != "in range")
    res = {"selected": len(sel), "verdicts": dict(v), "share_in_range": round(v["in range"] / len(sel), 3),
           "surfaces": dict(surf.most_common()), "reasons_outside": dict(reasons.most_common()),
           "in_range": [{"id": e["id"], "version": e["version"], "text": e["text"][:200]} for e in sel
                        if labels[e["id"]]["verdict"] == "in range"]}
    (OUT / "summary.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: res[k] for k in ("selected", "verdicts", "share_in_range", "surfaces")}, indent=1))


if __name__ == "__main__":
    {"select": select, "score": score}[sys.argv[1]]()
