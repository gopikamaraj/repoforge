"""v1.9 Stage 8: the repos the live page offers, with their pins and what the page may do with each. Repository
knowledge, so it lives with the adapters; the UI reads ``BUILD_REPO`` and ``registry()`` and names no repository.

click: create, then build and validate. zod and jsoncpp: create a spec only (Stage 7b), and only once the factory has
a spec-only path for them (``SPEC_ONLY``); until then the page shows "not supported yet" and refuses a job.
"""

from __future__ import annotations

import json
from typing import Any

from repoforge.irloop import common as K

#: the hackathon's three repos, in the selector's order
ORDER = ("click", "zod", "jsoncpp")
#: repos with a Stage 7b spec-only factory path (none yet: BLOCKERS B7)
SPEC_ONLY: frozenset[str] = frozenset()
PINNED_TAG = {"zod": "v4.6.7"}
#: the one repository whose page-made specs are built and validated (block 2)
BUILD_REPO = "click"


def registry() -> list[dict[str, Any]]:
    known = json.loads((K.RESEARCH / "repos.json").read_text(encoding="utf-8"))
    out = []
    for name in ORDER:
        conf = known.get(name) or {}
        pin = conf.get("pin")
        tag = conf.get("tag") or PINNED_TAG.get(name) or ""
        if name == BUILD_REPO:
            out.append({"name": name, "pin": pin, "tag": tag, "create": True, "build": True,
                        "status": "create, build and validate"})
        elif name in SPEC_ONLY:
            out.append({"name": name, "pin": pin, "tag": tag, "create": True, "build": False,
                        "status": f"spec only: build and validation run on {BUILD_REPO} only"})
        else:
            out.append({"name": name, "pin": pin, "tag": tag, "create": False, "build": False,
                        "status": "not supported yet"})
    return out
