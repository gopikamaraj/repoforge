"""Mutation operators of ``callable_default``."""

from __future__ import annotations

from typing import Any

PASS_ALTERNATIVES = {"one-param": ["one-param-functions", "any-param"], "one-param-functions": ["one-param"],
                     "any-param": ["one-param"], "never": []}


def mutations(op: dict[str, Any]) -> list[tuple[str, str, dict[str, Any]]]:
    a = dict(op["args"])
    out = []
    if a.get("form") == "object":
        flipped = "dynamic" if (a.get("help_object") or "str") == "str" else "str"
        out.append(("flip-help-object", f"An object callable's default is shown as {flipped}",
                    {**a, "help_object": flipped}))
    for alt in PASS_ALTERNATIVES[a.get("pass_ctx") or "never"]:
        out.append(("alter-pass-ctx", f"The context is passed under the rule {alt!r}", {**a, "pass_ctx": alt}))
    return out
