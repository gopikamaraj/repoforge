"""Platform-invariant lint for click (Phase 1, Stage 2.5; Phase 0 surprise 1).

Click resolves every option from the command line, its envvar (when one is declared), the context's
``default_map`` and the declared default. A spec whose parameter reads *some* sources but omits one that
click always reads describes a platform click is not, and its oracle silently disagrees with click on
every invocation that uses the omitted source. Such a spec is rejected before compiling or replaying.

A parameter with no ``read_source`` op at all uses the interpreter's implicit standard order and is fine.
"""

from __future__ import annotations

from repoforge.ir.models import Feature


def platform_sources(f: Feature, name: str) -> list[str]:
    p = f.param(name)
    if p.kind == "argument":
        out = ["cli"]
    else:
        out = ["cli"]
    if p.envvar:
        out.append("env")
    out += ["config", "default"]
    return out


def lint(f: Feature) -> list[str]:
    out: list[str] = []
    for p in f.command.params:
        reads = [o.source for o in f.ops if o.op == "read_source" and o.param == p.name]
        if not reads:
            continue
        missing = [s for s in platform_sources(f, p.name) if s not in reads]
        if missing:
            out.append(f"param {p.name}: click always reads {', '.join(platform_sources(f, p.name))} for this "
                       f"parameter, but the spec does not read {', '.join(missing)}. Add read_source op(s) for "
                       f"{', '.join(missing)} and list them in its resolve_precedence order.")
    return out
