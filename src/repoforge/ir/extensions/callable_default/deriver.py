"""Boundary cases of ``callable_default``: the callable's value with no other source, and the declared default
replaced by an override."""

from __future__ import annotations

from typing import Any

from repoforge.ir.interpreter import Invocation


def derive(d: Any, op: Any, a: Any) -> None:
    p = d.f.param(op.param)
    d.add(op.id, "callable-default", "called", Invocation())
    d.add(op.id, "callable-default", "override", Invocation(defaults={p.name: "plain"}))
