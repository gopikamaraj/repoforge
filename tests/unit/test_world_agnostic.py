"""The world engine's code is repo- and domain-agnostic: no module under ``src/repoforge/world`` names a target
repository, an inventory application or a domain. Names are searched in string literals, comments and identifiers;
names bound by imports (and attribute access on them) are not names of a library being modelled."""

from __future__ import annotations

import ast
import io
import json
import re
import sys
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORLD_SRC = ROOT / "src" / "repoforge" / "world"
ALWAYS = {"click", "zod", "jsoncpp", "pallets", "colinhacks"}
# application names that are also ordinary English words the code uses in their ordinary sense ("the validator")
PLAIN_WORDS = {"validator", "requests"}  # v2.0: the network module counts HTTP requests


def forbidden() -> tuple[set[str], set[str]]:
    words, phrases = set(ALWAYS), set()
    inv = ROOT / "world" / "inventory.json"
    if inv.is_file():
        d = json.loads(inv.read_text(encoding="utf-8"))
        for a in d["applications"]:
            n = a["name"].lower()
            if len(n) >= 4 and n.replace("-", "_") not in sys.stdlib_module_names and n not in PLAIN_WORDS:
                words.add(n)
        for dom in d["domains"]:
            phrases.add(dom["name"].lower())
    return words, phrases


def texts(path: Path) -> list[tuple[int, str]]:
    src = path.read_text(encoding="utf-8")
    tree = ast.parse(src)
    imported: set[str] = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            imported |= {(a.asname or a.name).split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            imported |= {a.asname or a.name for a in n.names}
    out: list[tuple[int, str]] = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            out.append((n.lineno, n.value))
        elif isinstance(n, ast.Name) and n.id not in imported:
            out.append((n.lineno, n.id))
        elif isinstance(n, (ast.FunctionDef, ast.ClassDef, ast.arg)):
            out.append((n.lineno, getattr(n, "name", None) or n.arg))
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type == tokenize.COMMENT:
            out.append((tok.start[0], tok.string))
    return out


def test_core_modules_name_no_repository_application_or_domain() -> None:
    words, phrases = forbidden()
    hits = []
    for f in sorted(WORLD_SRC.rglob("*.py")):
        for line, t in texts(f):
            low = t.lower()
            for w in words:
                if re.search(r"(?<![a-z0-9])" + re.escape(w) + r"(?![a-z0-9])", low):
                    hits.append(f"{f.relative_to(ROOT)}:{line}: {w!r}")
            for p in phrases:
                if p in low:
                    hits.append(f"{f.relative_to(ROOT)}:{line}: domain {p!r}")
    assert not hits, "\n".join(hits)


def test_the_check_catches_a_planted_name(tmp_path: Path) -> None:
    f = tmp_path / "m.py"
    f.write_text("X = 'use click here'\n", encoding="utf-8")
    words, _ = forbidden()
    assert any("click" in t.lower() for _, t in texts(f)) and "click" in words
