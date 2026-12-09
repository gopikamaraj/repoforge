"""Semantics of ``count_value``: the value domain and the range help item of a count option.

A count option's value is a non-negative int. The command line gives the number of occurrences (the core
tokenizer); every other source gives a value the option's type ``IntRange(min=0)`` converts: an int stays, a text
of digits becomes its int. Values outside the domain (negative, non-numeric) are outside the IR (``Unsupported``):
the library's range error is not modelled by this extension.

Help: the bracketed range item ``x>=0`` is placed where the library puts its range item (after the default item,
before ``required``) when ``shown(p)``.
"""

from __future__ import annotations

from typing import Any

RANGE_TEXT = "x>=0"


def shown(p: Any, a: Any) -> bool:
    if a.range_help == "shown":
        return True
    return bool(a.keyword and a.keyword_effect == "show" and p.api_args.get(a.keyword))


def convert(p: Any, value: Any) -> Any:
    from repoforge.ir.interpreter import Unsupported

    if not p.count or value is None:
        return value
    if isinstance(value, bool):
        raise Unsupported("a bool for a count option")
    if isinstance(value, str):
        s = value.strip()
        if not s.isdigit():
            raise Unsupported(f"count value {value!r} (the range error is outside the extension)")
        value = int(s)
    if not isinstance(value, int) or value < 0:
        raise Unsupported(f"count value {value!r} outside x>=0")
    return value


def help_items(p: Any, a: Any) -> list[tuple[str, str]]:
    return [("range", RANGE_TEXT)] if p.count and shown(p, a) else []
