"""One field-rendering table per value type (Phase 1, Stage 2.3; Phase 0 surprise 5).

The interpreter and the repository bindings must render a value the same way, or a template that uses a field
like ``value.str`` cannot be satisfied by any binding. Phase 0 rendered ``value.str`` of a duration as the
``str()`` of the interpreter's own ``Seconds`` value, while the type binding rendered ``str(timedelta)``.

This module is the single table. For each value type it gives:
  * ``text(v)``   -- the interpreter side: the string a field shows for ``v``;
  * ``expr(t, e)`` -- the binding side: Python source that renders the expression ``e`` (whose runtime type is
    the library-side counterpart of IR type ``t``) the same way.

| IR value                | text (error fields, ``*.str``)       | help default (Stage 5)            |
|-------------------------|--------------------------------------|-----------------------------------|
| ``Seconds(n)``          | ``str(timedelta(seconds=n))``         | same                              |
| ``int`` / ``float``     | ``str(v)``                           | same                              |
| ``str``                 | the string itself                    | ``""`` for the empty string       |
| ``tuple``               | ``str(tuple)``                       | items joined by ``", "``          |
| ``None``                | ``"None"``                           | not shown                         |
| ``UNSET``               | ``""`` (never reaches a message)      | not shown                         |
| Enum member             | ``str(member)``                      | the member's ``.value``           |

It is pure Python and imports only the standard library (the interpreter may use it).
"""

from __future__ import annotations

import enum
from datetime import timedelta
from typing import Any

from repoforge.ir.models import UNSET


def _seconds_cls() -> Any:
    from repoforge.ir.interpreter import Seconds  # late import: interpreter imports this module

    return Seconds


def text(v: Any) -> str:
    """How an error-message field renders ``v`` (``value.str``, ``bound``, ``raw.str``...)."""
    if isinstance(v, _seconds_cls()):
        return str(timedelta(seconds=v.seconds))
    if isinstance(v, str) and v == UNSET:
        return ""
    if isinstance(v, enum.Enum):
        return str(v)
    if isinstance(v, tuple):
        return str(tuple(_py(x) for x in v))
    return str(v)


def bound_text(b: int, timedelta_valued: bool) -> str:
    """How a numeric bound renders: as a ``timedelta`` when the grammar's result is a duration."""
    return str(timedelta(seconds=b)) if timedelta_valued else str(b)


def help_default(v: Any) -> str | None:
    """How a default renders inside a help fragment (Stage 5). None: not shown."""
    if v is None or (isinstance(v, str) and v == UNSET):
        return None
    if isinstance(v, enum.Enum):
        return str(v.value)
    if isinstance(v, str):
        return '""' if v == "" else v
    if isinstance(v, (tuple, list)):
        return ", ".join(help_default(x) or "" for x in v) if v else None
    if isinstance(v, _seconds_cls()):
        return str(timedelta(seconds=v.seconds))
    return str(v)


def _py(v: Any) -> Any:
    if isinstance(v, _seconds_cls()):
        return timedelta(seconds=v.seconds)
    return v


def expr(ir_type: str, e: str) -> str:
    """Binding side: Python source that renders expression ``e`` like ``text`` renders its IR value.

    ``ir_type`` is 'timedelta' for a duration-valued grammar's result, else anything (plain ``str()``).
    The library counterparts already render like the table: ``str(timedelta)`` for ``Seconds``.
    """
    return f"str({e})"
