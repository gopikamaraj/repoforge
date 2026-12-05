"""Semantics of ``wrap_bulleted_list`` (the model-drafted wrapping rule, PR-D6, implemented as written).

* An empty list gives ``""``.
* Each item is split into words on whitespace. Its first line is ``bullet_prefix`` followed by as many words
  (joined by one space) as fit within ``max_width``; each further line is ``indent_prefix`` followed by as many of
  the remaining words as fit. Width counts every character of the line, prefix included.
* A word is never broken: a word that does not fit even on a fresh line is placed alone on its line (the line is
  then longer than ``max_width``).
* An item with no words gives its first prefix alone.
* Items are joined by ``"\n"``.
"""

from __future__ import annotations

from typing import Any

from repoforge.ir.function import Unsupported


def resolve(v: Any, bound: dict[str, Any]) -> Any:
    if hasattr(v, "arg"):
        if v.arg not in bound:
            raise Unsupported(f"the op refers to {v.arg!r}, which is not an argument of the function")
        return bound[v.arg]
    return v


def text_of(v: Any, bound: dict[str, Any]) -> Any:
    """The value of a text parameter: a literal, an argument, or (F1) a concatenation of those."""
    if hasattr(v, "concat"):
        parts = [resolve(x, bound) for x in v.concat]
        if not all(isinstance(x, str) for x in parts):
            raise Unsupported("a concatenated part is not text")
        return "".join(parts)
    return resolve(v, bound)


def wrap_item(text: str, width: int, first: str, rest: str) -> list[str]:
    words = text.split()
    lines: list[str] = []
    prefix, cur = first, []
    for w in words:
        if cur and len(prefix) + len(" ".join([*cur, w])) > width:
            lines.append(prefix + " ".join(cur))
            prefix, cur = rest, [w]
        else:
            cur.append(w)
    lines.append(prefix + " ".join(cur))
    return lines


def render(items: list[str], width: int, first: str, rest: str) -> str:
    return "\n".join(line for it in items for line in wrap_item(it, width, first, rest))


def evaluate(bound: dict[str, Any], a: Any) -> str:
    items = resolve(a.items, bound)
    width = resolve(a.max_width, bound)
    first = text_of(a.bullet_prefix, bound)
    rest = text_of(a.indent_prefix, bound)
    if not isinstance(width, int) or isinstance(width, bool):
        raise Unsupported(f"max_width {width!r} is not an int")
    if not isinstance(first, str) or not isinstance(rest, str):
        raise Unsupported("prefixes must be text")
    if not isinstance(items, (list, tuple)) or not all(isinstance(x, str) for x in items):
        raise Unsupported("items must be a list of text")
    return render(list(items), width, first, rest)
