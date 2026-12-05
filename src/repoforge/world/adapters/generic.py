"""A lexical adapter for languages without a parser here (TypeScript, JavaScript, Go, Rust, Java, C/C++, ...).

It reads exported or public declarations line by line: functions, classes, interfaces/structs/traits, methods and
fields inside them, and exported constants, with their parameter names. For TypeScript this approximates what
``tsc --declaration`` would list; it is a minimal study, not a type checker.
"""

from __future__ import annotations

import re
from pathlib import Path

from repoforge.world.adapters import Study, Symbol, git_show, is_doc, is_source

EXTS = {"typescript": (".ts", ".tsx", ".mts"), "javascript": (".js", ".mjs", ".cjs"), "go": (".go",),
        "rust": (".rs",), "java": (".java",), "kotlin": (".kt",), "c++": (".h", ".hpp", ".hh", ".cpp", ".cc"),
        "c": (".h", ".c"), "c#": (".cs",), "ruby": (".rb",), "php": (".php",), "swift": (".swift",),
        "elixir": (".ex",)}

_TOP = [
    ("function", re.compile(r"^\s*export\s+(?:default\s+)?(?:async\s+)?function\*?\s+([A-Za-z_$][\w$]*)\s*(?:<[^(]*>)?\s*\(([^)]*)")),
    ("class", re.compile(r"^\s*export\s+(?:default\s+)?(?:abstract\s+)?(?:class|interface)\s+([A-Za-z_$][\w$]*)")),
    ("constant", re.compile(r"^\s*export\s+(?:const|let|var|type|enum)\s+([A-Za-z_$][\w$]*)")),
    ("function", re.compile(r"^func\s+([A-Z]\w*)\s*(?:\[[^\]]*\])?\(([^)]*)")),  # go
    ("method", re.compile(r"^func\s+\([^)]*\*?\s*(\w+)(?:\[[^\]]*\])?\)\s+([A-Z]\w*)\s*\(([^)]*)")),  # go method
    ("class", re.compile(r"^type\s+([A-Z]\w*)\s+(?:struct|interface)")),  # go
    ("function", re.compile(r"^\s*pub(?:\([^)]*\))?\s+(?:const\s+)?(?:async\s+)?(?:unsafe\s+)?fn\s+(\w+)\s*(?:<[^(]*>)?\(([^)]*)")),  # rust
    ("class", re.compile(r"^\s*pub(?:\([^)]*\))?\s+(?:struct|enum|trait)\s+(\w+)")),  # rust
    ("class", re.compile(r"^\s*(?:public\s+)?(?:final\s+|abstract\s+)?(?:class|interface|struct)\s+([A-Z]\w*)")),  # java/c++/c#
    ("method", re.compile(r"^\s*public\s+(?:static\s+)?(?:final\s+)?[\w<>\[\], ?]+\s+(\w+)\s*\(([^)]*)")),  # java/c#
    ("function", re.compile(r"^\s*def\s+(\w+[?!]?)\s*(?:\(([^)]*))?")),  # ruby/elixir
    ("function", re.compile(r"^\s*(?:module\.)?exports\.(\w+)\s*=")),  # commonjs
]
# members inside an exported class / interface (TypeScript, JavaScript)
_MEMBER = re.compile(r"^\s+(?:public\s+|static\s+|readonly\s+|async\s+|get\s+|set\s+)*([A-Za-z_$][\w$]*)\??\s*(?:<[^(]*>)?\(([^)]*)")
_FIELD = re.compile(r"^\s+(?:readonly\s+)?([A-Za-z_$][\w$]*)\??\s*:\s*[^=;]")
_RESERVED = {"if", "for", "while", "switch", "return", "catch", "function", "constructor", "super", "new", "typeof"}


def _params(s: str) -> list[str]:
    out = []
    for p in s.split(","):
        p = p.strip().lstrip(".").strip()
        m = re.match(r"([A-Za-z_$][\w$]*)", p.split(":")[0].split("=")[0].strip().split(" ")[-1] if p else "")
        if m:
            out.append(m.group(1))
    return out


def scan(text: str, path: str) -> list[Symbol]:
    syms: list[Symbol] = []
    owner: str | None = None
    depth = 0
    owner_depth = 0
    doc: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith(("///", "//!", "/**", "*", "//", "#")):
            doc.append(stripped.lstrip("/!*# ").strip())
            doc = doc[-4:]
            continue
        hit = False
        if owner is None or depth <= owner_depth:
            owner = None
            for kind, rx in _TOP:
                m = rx.match(line)
                if not m:
                    continue
                g = m.groups()
                if kind == "method" and len(g) == 3:  # go method: receiver type, name, params
                    q = f"{g[0]}.{g[1]}"
                    syms.append(Symbol(f"{path}::{q}", path, q, "method", _params(g[2]), " ".join(doc)[:200]))
                else:
                    name = g[0]
                    params = _params(g[1]) if len(g) > 1 and g[1] is not None else []
                    syms.append(Symbol(f"{path}::{name}", path, name, kind, params, " ".join(doc)[:200]))
                    if kind == "class" and "{" in line:
                        owner, owner_depth = name, depth
                hit = True
                break
        elif depth == owner_depth + 1:
            m = _MEMBER.match(line)
            if m and m.group(1) not in _RESERVED:
                q = f"{owner}.{m.group(1)}"
                syms.append(Symbol(f"{path}::{q}", path, q, "method", _params(m.group(2)), " ".join(doc)[:200]))
                hit = True
            else:
                f = _FIELD.match(line)
                if f and f.group(1) not in _RESERVED:
                    q = f"{owner}.{f.group(1)}"
                    syms.append(Symbol(f"{path}::{q}", path, q, "field", [], " ".join(doc)[:200]))
                    hit = True
        depth += line.count("{") - line.count("}")
        if owner is not None and depth <= owner_depth and not hit:
            owner = None
        doc = []
    seen: set[str] = set()
    out = []
    for s in syms:
        if s.id not in seen:
            seen.add(s.id)
            out.append(s)
    return out


def study(repo: Path, pin: str, language: str, name: str, files: list[str]) -> Study:
    exts = EXTS.get(language, (".ts", ".js", ".go", ".rs", ".java", ".h", ".cpp"))
    src = [f for f in files if is_source(f, exts)]
    syms: list[Symbol] = []
    for f in src:
        text = git_show(repo, pin, f)
        if text is not None and len(text) < 1_500_000:
            syms.extend(scan(text, f))
    docs = [f for f in files if is_doc(f)]
    return Study(name, pin, language, syms, src, docs)
