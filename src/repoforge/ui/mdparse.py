"""Small readers for the Markdown evidence reports: tables under headings, and plain-text cells."""

from __future__ import annotations

import re
from typing import Any


def plain(cell: str) -> str:
    """A table cell without Markdown emphasis or code ticks."""
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", cell)
    s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\1", s)
    s = s.replace("`", "")
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    return s.strip()


def _cells(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    out, cur, tick = [], "", False
    for ch in s:
        if ch == "`":
            tick = not tick
        if ch == "|" and not tick:
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    out.append(cur.strip())
    return out


def tables(text: str) -> list[dict[str, Any]]:
    """Every pipe table, with the nearest heading above it, its header and rows (raw cells)."""
    out: list[dict[str, Any]] = []
    heading = ""
    lines = (text or "").replace("\r\n", "\n").split("\n")
    i = 0
    while i < len(lines):
        ln = lines[i]
        m = re.match(r"^(#{1,6})\s+(.*)$", ln)
        if m:
            heading = plain(m.group(2))
        if ln.strip().startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|?\s*:?-{2,}", lines[i + 1]):
            header = [plain(c) for c in _cells(ln)]
            rows = []
            i += 2
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(_cells(lines[i]))
                i += 1
            out.append({"heading": heading, "header": header, "rows": rows})
            continue
        i += 1
    return out


def table_under(text: str, heading_re: str) -> dict[str, Any] | None:
    for t in tables(text):
        if re.search(heading_re, t["heading"], re.I):
            return t
    return None


def as_dicts(t: dict[str, Any] | None) -> list[dict[str, str]]:
    if not t:
        return []
    return [{h: (r[i] if i < len(r) else "") for i, h in enumerate(t["header"])} for r in t["rows"]]


def section(text: str, heading_re: str) -> str:
    """The text under the first heading matching ``heading_re``, up to the next heading of the same or higher level."""
    lines = (text or "").replace("\r\n", "\n").split("\n")
    out: list[str] = []
    level = None
    for ln in lines:
        m = re.match(r"^(#{1,6})\s+(.*)$", ln)
        if m:
            if level is not None and len(m.group(1)) <= level:
                break
            if level is None and re.search(heading_re, plain(m.group(2)), re.I):
                level = len(m.group(1))
                continue
        if level is not None:
            out.append(ln)
    return "\n".join(out).strip()


def fraction(s: str) -> tuple[int, int] | None:
    m = re.search(r"(\d[\d,]*)\s*(?:/|\bof\b)\s*(\d[\d,]*)(?!\s*/)", s or "")
    if not m:
        return None
    a, b = int(m.group(1).replace(",", "")), int(m.group(2).replace(",", ""))
    return (a, b) if b else None


def percent(s: str) -> float | None:
    m = re.search(r"(\d+(?:\.\d+)?)\s*%", s or "")
    return float(m.group(1)) if m else None
