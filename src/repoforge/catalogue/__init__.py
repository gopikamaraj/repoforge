"""v2.0 Stage 1c: the spec language's operations as versioned plug-ins (``catalogue/versions/<n>/``).

Version 1 is the existing catalogue. Its extension packages (``count_value``, ``callable_default``,
``wrap_bulleted_list``) are copied byte for byte into ``catalogue/versions/1/ops/<op>/`` with a ``plugin.json`` that
names each file's role (the layout's ``cases.py`` is the package's ``deriver.py``) and the in-tree module it is
identical to. These packages import themselves by absolute module path, so the loader serves version-1 ops from the
in-tree package **after** checking that every catalogue file is byte-identical to it: same bytes, same derived tests,
same Lean results, same packages (V20-D14). The core operations (``strip``, ``split``, ``choice``, ...) stay in the IR
and are listed in the manifest by reference with the SHA-256 of the modules that define them.

New operations (drafted by ``repoforge ops draft``) are self-contained plug-ins: they are loaded from their catalogue
folder, run only inside the sandbox during their checks, and are never written under ``src/``.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
CATALOGUE = ROOT / "catalogue"
SRC_EXT = ROOT / "src" / "repoforge" / "ir" / "extensions"
SRC_BIND = ROOT / "src" / "repoforge" / "adapters" / "click_bindings" / "extensions"
CORE_MODULES = ("src/repoforge/ir/models.py", "src/repoforge/ir/interpreter.py", "src/repoforge/ir/function.py")
PORTED = {"count_value": "extension", "callable_default": "extension", "wrap_bulleted_list": "function-op"}
ROLES = {"schema.py": "schema", "semantics.py": "semantics", "laws.py": "laws", "deriver.py": "cases",
         "mutants.py": "mutants", "__init__.py": "entry", "PROPOSAL.md": "proposal"}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def active() -> int:
    p = CATALOGUE / "ACTIVE"
    return int(p.read_text(encoding="utf-8").strip()) if p.is_file() else 1


def manifest(n: int, root: Path = CATALOGUE) -> dict[str, Any]:
    return json.loads((root / "versions" / str(n) / "manifest.json").read_text(encoding="utf-8"))


def versions(root: Path = CATALOGUE) -> list[int]:
    v = root / "versions"
    return sorted(int(p.name) for p in v.iterdir() if p.is_dir() and p.name.isdigit()) if v.is_dir() else []


def check_port(root: Path = CATALOGUE) -> dict[str, Any]:
    """Every version-1 file is byte-identical to its in-tree source (the port's proof at file level)."""
    out: dict[str, Any] = {"ok": True, "ops": {}}
    for op in PORTED:
        pj = json.loads((root / "versions" / "1" / "ops" / op / "plugin.json").read_text(encoding="utf-8"))
        bad = []
        for f in pj["files"]:
            a = root / "versions" / "1" / "ops" / op / f["path"]
            b = ROOT / f["identical_to"]
            if not b.is_file() or a.read_bytes() != b.read_bytes():
                bad.append(f["path"])
        out["ops"][op] = {"files": len(pj["files"]), "different": bad}
        out["ok"] = out["ok"] and not bad
    m = manifest(1, root)
    core_bad = [c["path"] for c in m["core"] if sha(ROOT / c["path"]) != c["sha256"]]
    out["core_changed"] = core_bad
    return out
