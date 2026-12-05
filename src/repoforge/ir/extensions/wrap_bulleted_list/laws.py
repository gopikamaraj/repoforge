"""Hypothesis laws of ``wrap_bulleted_list`` (run by tests/research/test_promote_wrap.py).

L1 determinism: the same arguments give the same text, from one spec object or a fresh copy.
L2 order (blocks): items render independently; rendering ``xs + ys`` is rendering ``xs``, a newline, rendering ``ys``
   (both non-empty), so permuting items permutes their blocks.
L3 width: every line fits ``max_width``, except a line with at most one word (a word, or an empty item's bare prefix,
   that does not fit after its prefix).
L4 words: removing each line's prefix and splitting gives back each item's words, in order (nothing lost or added).
L5 boundary: an item of at least two words whose first line would be exactly ``max_width`` long stays on one line;
   with ``max_width`` one less it takes at least two lines.
L6 empty: an empty list gives the empty text.
"""

from __future__ import annotations

from hypothesis import strategies as st

from repoforge.ir.extensions.wrap_bulleted_list.semantics import render, wrap_item

words = st.text(alphabet="abcdefghijklmnopqrstuvwxyz", min_size=1, max_size=12)
items = st.lists(words, min_size=0, max_size=8).map(" ".join)
item_lists = st.lists(items, min_size=0, max_size=5)
widths = st.integers(min_value=1, max_value=60)
prefixes = st.sampled_from(["- ", "* ", "+ ", "  ", "", ">> ", "-  "])


def strip_prefixes(lines: list[str], first: str, rest: str) -> list[str]:
    out = []
    for i, ln in enumerate(lines):
        p = first if i == 0 else rest
        assert ln.startswith(p), (ln, p)
        out.extend(ln[len(p):].split())
    return out


def width_ok(lines: list[str], width: int, first: str, rest: str) -> bool:
    for i, ln in enumerate(lines):
        p = first if i == 0 else rest
        if len(ln) > width and len(ln[len(p):].split()) > 1:
            return False
    return True


__all__ = ["item_lists", "items", "prefixes", "render", "strip_prefixes", "width_ok", "widths", "words", "wrap_item"]
