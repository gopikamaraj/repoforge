"""Gate A (model-led -> hybrid): calibration on the group's items, then confirmation on the held-out item.

Everything is read from committed files (``promote/groups/<group>.json``); no model, no network, no git.

* ``op_digest``: SHA-256 over the op package's code (its ``.py`` files, sorted paths and bytes) and the function
  surface it runs on; its documents are not part of the operation (PR-D9). The freeze records it; the held-out
  check requires the current digest to equal the frozen one ("no change to the operation").
* Verdict: **pass** when every calibration item agrees on 100% of its cases and the held-out item does too, with
  the operation unchanged since the freeze. **fail** when any of those does not hold. **not run** when the held-out
  item has no spec yet.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from repoforge.promote import paths as P
from repoforge.promote.calibrate import calibrate, load_cases, load_spec

OPS_ROOT = P.ROOT / "src" / "repoforge" / "ir" / "extensions"
SURFACE = P.ROOT / "src" / "repoforge" / "ir" / "function.py"


def group_file(group: str) -> Path:
    return P.DATA / "groups" / (group.replace(":", "-").strip("-") + ".json")


def op_digest(op: str) -> str:
    """Over the op package and the function surface it runs on. Line endings are normalised so a Windows checkout
    and a Linux one agree."""
    h = hashlib.sha256()
    files = sorted((OPS_ROOT / op).rglob("*.py")) + [SURFACE]
    for f in files:
        if "__pycache__" in f.parts:
            continue
        h.update(f.relative_to(P.ROOT).as_posix().encode() + b"\0")
        h.update(f.read_bytes().replace(b"\r\n", b"\n") + b"\0")
    return h.hexdigest()


def run(group: str) -> dict[str, Any]:
    g = json.loads(group_file(group).read_text(encoding="utf-8"))
    digest = op_digest(g["op"])
    out: dict[str, Any] = {"group": g["group"], "op": g["op"], "frozen_commit": g.get("frozen_commit"),
                           "frozen_digest": g.get("frozen_digest"), "current_digest": digest, "items": []}
    for it in g["items"]:
        row: dict[str, Any] = {"id": it["id"], "role": it["role"]}
        if it.get("before"):
            b = json.loads((P.ROOT / it["before"]).read_text(encoding="utf-8"))
            row["before"] = {"agree": b["agree"], "cases": b["cases"]}
        if not it.get("spec"):
            row["status"] = "not run"
            out["items"].append(row)
            continue
        r = calibrate(load_spec(P.ROOT / it["spec"]), load_cases(P.ROOT / it["cases"]))
        row.update({"agree": r["agree"], "cases": r["cases"],
                    "disagreements": [x for x in r["results"] if not x["ok"]]})
        row["status"] = "pass" if r["agree"] == r["cases"] and r["cases"] > 0 else "fail"
        out["items"].append(row)
    cal = [r for r in out["items"] if r["role"] == "calibration"]
    held = [r for r in out["items"] if r["role"] == "held-out"]
    unchanged = bool(g.get("frozen_digest")) and digest == g["frozen_digest"]
    out["op_unchanged_since_freeze"] = unchanged
    out["calibration"] = "pass" if cal and all(r["status"] == "pass" for r in cal) else "fail"
    if not held or any(r["status"] == "not run" for r in held):
        out["held_out"] = "not run"
    else:
        out["held_out"] = "pass" if all(r["status"] == "pass" for r in held) and unchanged else "fail"
    if out["calibration"] == "fail" or out["held_out"] == "fail":
        out["verdict"] = "fail"
    elif out["held_out"] == "not run":
        out["verdict"] = "not run"
    else:
        out["verdict"] = "pass"
    return out
