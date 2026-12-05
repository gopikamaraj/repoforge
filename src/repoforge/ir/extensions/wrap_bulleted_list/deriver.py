"""Boundary cases of ``wrap_bulleted_list`` for a function spec that uses it.

Each case is ``(id, kwargs)`` for the spec's function; the expected value comes from the interpreter. The cases
probe: an empty list, a fitting item, an item that fills the width exactly and one character over, a multi-line
item, a word longer than the width, several items, collapsed whitespace, an item with no words, and the smallest
width. Arguments the op does not read keep their defaults.
"""

from __future__ import annotations

from typing import Any

from repoforge.ir.extensions.wrap_bulleted_list.semantics import resolve, text_of


def _arg(v: Any) -> str | None:
    return v.arg if hasattr(v, "arg") else None


def derive(spec: Any) -> list[tuple[str, dict[str, Any]]]:
    from repoforge.ir.extensions import get_function_op
    from repoforge.ir.function import bind

    o = spec.op(spec.returns)
    a = get_function_op(o.ext).parse_args(o.args)
    items_arg, width_arg = _arg(a.items), _arg(a.max_width)
    if items_arg is None:
        return []
    def kw(items: list[str], width: int | None = None) -> dict[str, Any]:
        k = {items_arg: items}
        if width is not None and width_arg is not None:
            k[width_arg] = width
        return k

    bound = bind(spec, (), kw(["x"]))
    first = text_of(a.bullet_prefix, bound)
    w0 = resolve(a.max_width, bound)
    text = "alpha beta gamma"
    exact = len(first) + len(text)
    out: list[tuple[str, dict[str, Any]]] = [
        ("empty-list", kw([])),
        ("one-short-item", kw(["short"])),
        ("several-items", kw(["one", "two", "three"])),
        ("collapsed-whitespace", kw(["a  b\tc"])),
        ("no-words", kw(["   "])),
    ]
    if width_arg is not None:
        out += [
            ("exact-fit", kw([text], exact)),
            ("one-over", kw([text], exact - 1)),
            ("multi-line", kw(["one two three four five six"], len(first) + 9)),
            ("long-word", kw(["a supercalifragilistic b"], len(first) + 5)),
            ("smallest-width", kw(["a b"], 1)),
            ("mixed-items", kw(["fits", "this one wraps around"], len(first) + 10)),
        ]
    elif isinstance(w0, int):
        out.append(("long-item-at-fixed-width", kw([" ".join(["word"] * (w0 // 4 + 2))])))
    return out
