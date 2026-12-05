"""Phase 2 (Stage 7): the click side of each extension package (``repoforge.ir.extensions.<name>``).

Each module ``<name>.py`` may define:

* ``PREAMBLE``: helper source the generated test module needs (e.g. callable-default factories);
* ``default_literal(feature, p, args) -> str | None``: the declared-default expression of a parameter the
  extension owns;
* ``units(feature, pristine, checkout, op, args, Unit, Hole) -> list[Unit]``: the binding templates.
"""

from __future__ import annotations

import importlib
from types import ModuleType
from typing import Any

from repoforge.ir import extensions as ir_ext


def get(name: str) -> ModuleType:
    ir_ext.get(name)  # unknown names fail here
    return importlib.import_module(f"{__name__}.{name}")


def preambles(feature: Any) -> list[str]:
    out = []
    for name in dict.fromkeys(o.ext for o in feature.ops if o.op == "extension"):
        pre = getattr(get(name), "PREAMBLE", "")
        if pre:
            out.append(pre.rstrip("\n"))
    return out


def default_literal(feature: Any, p: Any) -> str | None:
    for ext, o, a in ir_ext.ops_of(feature, p):
        fn = getattr(get(o.ext), "default_literal", None)
        r = fn(feature, p, a) if fn is not None else None
        if r is not None:
            return r
    return None
