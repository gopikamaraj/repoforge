"""Mutation operators of ``count_value``."""

from __future__ import annotations

from typing import Any


def mutations(op: dict[str, Any]) -> list[tuple[str, str, dict[str, Any]]]:
    a = dict(op["args"])
    out = []
    flipped = "hidden" if a["range_help"] == "shown" else "shown"
    out.append(("flip-range-help", f"Count options' range item is {flipped} regardless of the rule",
                {**a, "range_help": flipped}))
    if a.get("keyword") and a.get("keyword_effect", "show") == "show":
        out.append(("drop-keyword-effect", f"`{a['keyword']}` is accepted but does not show the range",
                    {**a, "keyword_effect": "none"}))
    return out
