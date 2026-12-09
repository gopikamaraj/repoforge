"""Boundary cases of ``count_value``: occurrence counts on the command line and int values from the other
sources."""

from __future__ import annotations

from typing import Any

from repoforge.ir.interpreter import Invocation

SAMPLES = [1, 2, 3]


def cli(p: Any, v: Any) -> tuple[str, ...] | None:
    if not p.count:
        return None
    n = 1 if v is True else int(v)
    return (p.decls[-1],) * n


def derive(d: Any, op: Any, a: Any) -> None:
    p = d.f.param(op.param)
    if not p.count:
        return
    for n in (1, 3):
        d.add(op.id, "count", f"cli-{n}", Invocation(argv=cli(p, n)))
    d.add(op.id, "count", "config-2", Invocation(config={p.key: 2}))
    d.add(op.id, "count", "config-text-2", Invocation(config={p.key: "2"}))
    d.add(op.id, "count", "default-4", Invocation(defaults={p.name: 4}))
    d.add(op.id, "count", "cli-over-config", Invocation(argv=cli(p, 1), config={p.key: 3}))
    if p.envvar:
        d.add(op.id, "count", "env-2", Invocation(env={p.envvar: "2"}))
