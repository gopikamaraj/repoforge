"""The owner-edited content of the product pages: ``src/repoforge/ui/content/``.

* ``factory.md``, ``research.md``: narrative sections. A file starts with front matter (``status: draft``), and a
  section starts at ``## Title {#id}``. Claims carry their source in a comment (``<!-- source: path -->``).
* ``glossary.yaml``, ``submission.yaml``, ``tour.yaml``: structured content.

Numbers are never typed into content. ``{{metric:<id>}}`` is a placeholder that the page resolves from
``metrics.py`` (value, source file, how it was computed).

The YAML here is a small subset parsed with the standard library (the UI stays dependency-free): comments, nested
maps by indentation, ``- `` lists of scalars or maps, inline ``[a, b]`` lists, quoted or plain scalars, and ``>`` /
``|`` block scalars.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

CONTENT = Path(__file__).resolve().parent / "content"
FILES = ("factory.md", "research.md", "glossary.yaml", "submission.yaml", "tour.yaml")
METRIC = re.compile(r"\{\{metric:([a-z0-9_.\-]+)\}\}")


# ---------------------------------------------------------------- YAML subset

def _scalar(s: str) -> Any:
    s = s.strip()
    if s == "" or s in ("null", "~"):
        return None
    if s in ("true", "false"):
        return s == "true"
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'":
        body = s[1:-1]
        return body.replace('\\"', '"').replace("\\n", "\n") if s[0] == '"' else body.replace("''", "'")
    if s.startswith("[") and s.endswith("]"):
        inner = s[1:-1].strip()
        return [_scalar(x) for x in _split_inline(inner)] if inner else []
    if s.startswith("{") and s.endswith("}"):
        out: dict[str, Any] = {}
        for part in _split_inline(s[1:-1].strip()):
            k, _, v = part.partition(":")
            out[str(_scalar(k))] = _scalar(v)
        return out
    if re.fullmatch(r"-?\d+", s):
        return int(s)
    if re.fullmatch(r"-?\d+\.\d+", s):
        return float(s)
    return s


def _split_inline(s: str) -> list[str]:
    out, cur, q, depth = [], "", None, 0
    for ch in s:
        if q:
            cur += ch
            if ch == q:
                q = None
        elif ch in "\"'":
            q = ch
            cur += ch
        elif ch in "[{":
            depth += 1
            cur += ch
        elif ch in "]}":
            depth -= 1
            cur += ch
        elif ch == "," and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur)
    return out


def _strip_comment(line: str) -> str:
    q = None
    for i, ch in enumerate(line):
        if q:
            if ch == q:
                q = None
        elif ch in "\"'":
            q = ch
        elif ch == "#" and (i == 0 or line[i - 1] in " \t"):
            return line[:i].rstrip()
    return line.rstrip()


def parse_yaml(text: str) -> Any:
    lines: list[tuple[int, str]] = []
    raw = text.replace("\r\n", "\n").split("\n")
    for ln in raw:
        if not ln.strip() or ln.lstrip().startswith("#"):
            lines.append((-1, ln))  # kept for block scalars
            continue
        lines.append((len(ln) - len(ln.lstrip(" ")), ln))
    pos = 0

    def next_real(i: int) -> int:
        while i < len(lines) and lines[i][0] < 0:
            i += 1
        return i

    def block(indent_min: int, style: str) -> str:
        nonlocal pos
        body: list[str] = []
        ind = None
        while pos < len(lines):
            n, ln = lines[pos]
            if n >= 0 and n < indent_min:
                break
            if n < 0:
                body.append("")
            else:
                ind = n if ind is None else min(ind, n)
                body.append(ln)
            pos += 1
        while body and not body[-1].strip():
            body.pop()
        ind = ind or 0
        rows = [b[ind:] if b.strip() else "" for b in body]
        if style.startswith("|"):
            return "\n".join(rows) + "\n"
        paras, cur = [], []
        for r in rows:
            if r.strip():
                cur.append(r.strip())
            else:
                paras.append(" ".join(cur))
                cur = []
        paras.append(" ".join(cur))
        return "\n".join(p for p in paras if p) + "\n"

    def value_after(rest: str, indent: int) -> Any:
        nonlocal pos
        rest = _strip_comment(rest).strip()
        if rest in (">", "|", ">-", "|-"):
            return block(indent + 1, rest).rstrip("\n") if rest.endswith("-") else block(indent + 1, rest)
        if rest == "":
            j = next_real(pos)
            if j < len(lines) and lines[j][0] > indent:
                pos = j
                return node(lines[j][0])
            if j < len(lines) and lines[j][0] == indent and lines[j][1].lstrip().startswith("- "):
                pos = j
                return node(indent)
            return None
        return _scalar(rest)

    def node(indent: int) -> Any:
        nonlocal pos
        pos = next_real(pos)
        if pos >= len(lines):
            return None
        first = lines[pos][1].lstrip()
        if first.startswith("- ") or first == "-":
            items: list[Any] = []
            while True:
                pos = next_real(pos)
                if pos >= len(lines) or lines[pos][0] != indent or not lines[pos][1].lstrip().startswith("-"):
                    break
                ln = lines[pos][1]
                body = ln.lstrip()[1:].lstrip()
                inner = indent + (len(ln.lstrip()) - len(body))
                pos += 1
                m = re.match(r"^([A-Za-z0-9_.\-]+):(\s+.*|)$", _strip_comment(body)) if body else None
                if m and not body.startswith(("\"", "'", "[")):
                    item: dict[str, Any] = {m.group(1): None}
                    item[m.group(1)] = value_after(m.group(2), inner)
                    j = next_real(pos)
                    if j < len(lines) and lines[j][0] == inner and not lines[j][1].lstrip().startswith("- "):
                        pos = j
                        rest = node(inner)
                        if isinstance(rest, dict):
                            item.update(rest)
                    items.append(item)
                elif body == "":
                    items.append(node(next_real(pos) < len(lines) and lines[next_real(pos)][0] or inner))
                else:
                    items.append(_scalar(_strip_comment(body)))
            return items
        out: dict[str, Any] = {}
        while True:
            pos = next_real(pos)
            if pos >= len(lines) or lines[pos][0] != indent:
                break
            ln = _strip_comment(lines[pos][1]).strip()
            if ln.startswith("- "):
                break
            m = re.match(r"^(\"[^\"]+\"|'[^']+'|[^:]+?):(\s+.*|)$", ln)
            if not m:
                raise ValueError(f"cannot parse line {pos + 1}: {ln[:60]}")
            key = _scalar(m.group(1))
            pos += 1
            out[str(key)] = value_after(m.group(2), indent)
        return out

    return node(next_real(0) < len(lines) and lines[next_real(0)][0] or 0)


# ---------------------------------------------------------------- Markdown files with sections

def parse_md(text: str) -> dict[str, Any]:
    text = text.replace("\r\n", "\n")
    meta: dict[str, Any] = {}
    if text.startswith("---\n"):
        end = text.find("\n---\n", 4)
        if end > 0:
            meta = parse_yaml(text[4:end]) or {}
            text = text[end + 5:]
    sections: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None
    for ln in text.split("\n"):
        m = re.match(r"^## (.+?)\s*\{#([a-z0-9\-]+)\}\s*$", ln)
        if m:
            cur = {"id": m.group(2), "title": m.group(1).strip(), "body": []}
            sections.append(cur)
        elif cur is not None:
            cur["body"].append(ln)
    for s in sections:
        body = "\n".join(s["body"]).strip("\n")
        s["body"] = body
        s["sources"] = re.findall(r"<!--\s*source:\s*(.+?)\s*-->", body)
        s["metrics"] = sorted(set(METRIC.findall(body)))
        s["status"] = meta.get("status", "draft")
    return {"meta": meta, "sections": sections}


def load(name: str, root: Path | None = None) -> Any:
    if name not in FILES:
        raise ValueError("no such content file")
    f = (root or CONTENT) / name
    text = f.read_text(encoding="utf-8")
    if name.endswith(".md"):
        return parse_md(text)
    return parse_yaml(text)


def load_all(root: Path | None = None) -> dict[str, Any]:
    return {n.split(".")[0]: load(n, root) for n in FILES}


def metric_ids(root: Path | None = None) -> set[str]:
    """Every metric id the content refers to (for the test that each one resolves)."""
    ids: set[str] = set()
    for n in FILES:
        ids |= set(METRIC.findall(((root or CONTENT) / n).read_text(encoding="utf-8")))
    return ids
