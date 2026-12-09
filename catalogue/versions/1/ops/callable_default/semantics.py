"""Semantics of ``callable_default``.

* Value: when the declared default is used (no other source, no default override), the library calls the
  callable. It passes the context iff ``passes_ctx`` (the ``pass_ctx`` rule over ``form`` and ``params``). The value
  is ``returns_ctx`` when the context is passed, else ``returns``. A default override (``Invocation.defaults``)
  replaces the callable, as a re-declared default would.
* Help: a shown default is not called (the library reads it with ``call=False``). A function renders as
  ``(dynamic)``; an object renders as ``(dynamic)`` under ``help_object: dynamic``, else as its ``__str__``.
"""

from __future__ import annotations

from typing import Any

DYNAMIC = "(dynamic)"


def pass_rule(a: Any) -> str:
    return a.pass_ctx or "never"


def help_rule(a: Any) -> str:
    return a.help_object or "str"


def passes_ctx(a: Any) -> bool:
    rule = pass_rule(a)
    if rule == "one-param":
        return a.params == 1
    if rule == "one-param-functions":
        return a.params == 1 and a.form == "function"
    if rule == "any-param":
        return a.params >= 1
    return False


def value(a: Any) -> Any:
    return a.returns_ctx if passes_ctx(a) else a.returns


def raw(p: Any, source: str, inv: Any, a: Any) -> tuple[bool, Any] | None:
    if source != "default" or p.name in inv.defaults:
        return None
    return True, value(a)


def default_text(a: Any) -> str:
    if a.form == "object" and help_rule(a) == "str":
        return a.text
    return DYNAMIC
