"""Mutation operators of ``wrap_bulleted_list`` (IR mutants of its args)."""

from __future__ import annotations

from typing import Any


def mutations(op: dict[str, Any]) -> list[tuple[str, str, dict[str, Any]]]:
    a = dict(op["args"])
    out = []
    if a["indent_prefix"] != a["bullet_prefix"]:
        out.append(("same-prefix", "continuation lines start with the bullet prefix instead of the indent prefix",
                    {**a, "indent_prefix": a["bullet_prefix"]}))
    if a["indent_prefix"] != "":
        out.append(("no-continuation-indent", "continuation lines start at the margin", {**a, "indent_prefix": ""}))
    if isinstance(a["max_width"], dict):
        out.append(("ignore-width", "the width argument is ignored (a fixed width of 78 is used)",
                    {**a, "max_width": 78}))
    return out
