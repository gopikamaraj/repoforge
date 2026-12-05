"""Stage 2: the spec builder. It carries the repository's rules so that a proposal does not have to, and it reports
what is wrong as machine-readable findings (rule id, node, expected, found) that can be sent back for a repair.
No model.
"""

from __future__ import annotations

import copy
import re
from typing import Any

from repoforge.intent import model as M

STANDARD = ["cli", "env", "config", "default"]
RULE_OPS = ("parse", "validate", "transform", "accumulate")
SET_OPS = ("conflict", "require_together", "merge")


def _sources(adapter: str, param: dict[str, Any]) -> list[str]:
    h = M.hooks(adapter)
    return list(h.sources_of(param)) if h else []


def complete(spec: dict[str, Any], adapter: str) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """The spec with what the repository always does inserted, op order normalised and obvious slot defaults filled.
    Returns (spec, changes); the input is not modified. Nothing the proposal stated is removed or reworded."""
    s = copy.deepcopy(spec)
    changes: list[dict[str, str]] = []

    def note(rule: str, node: str, what: str) -> None:
        changes.append({"rule": rule, "node": node, "inserted": what})

    params = (s.get("command") or {}).get("params") or []
    ops = s.get("ops") or []
    ids = {o.get("id") for o in ops}

    def fresh(base: str) -> str:
        base = re.sub(r"[^a-z0-9_]", "_", base.lower()).lstrip("_0123456789")[:36] or "op"
        name, n = base, 2
        while name in ids:
            name, n = f"{base}_{n}", n + 1
        ids.add(name)
        return name

    for p in params:
        name = p.get("name") or ""
        if p.get("kind", "option") in ("option", "flag") and not p.get("decls"):
            p["decls"] = [f"--{name.rstrip('_').replace('_', '-')}"]
            note("decls", name, p["decls"][0])
        mine = [o for o in ops if o.get("param") == name]
        in_sets = [o for o in ops if o.get("op") in SET_OPS and name in (o.get("params") or [])]
        reads = {o.get("source"): o for o in mine if o.get("op") == "read_source"}
        if not (reads or in_sets or any(o.get("op") in RULE_OPS for o in mine)):
            continue  # a parameter with no rule and no read uses the interpreter's implicit standard order
        if "env" in reads and not p.get("envvar"):
            p["envvar"] = "APP_" + re.sub(r"[^A-Z0-9]", "_", name.upper().rstrip("_"))
            note("envvar", name, p["envvar"])
        wanted = _sources(adapter, p)
        for src in wanted:
            if src not in reads:
                op = {"id": fresh(f"{name}_{src[:3]}"), "op": "read_source", "param": name, "source": src}
                ops.append(op)
                reads[src] = op
                note("param-sources", name, f"read_source {src}")
        resolve = next((o for o in mine if o.get("op") == "resolve_precedence"), None)
        if resolve is None:
            resolve = {"id": fresh(f"{name}_src"), "op": "resolve_precedence", "param": name, "order": [], "after": []}
            ops.append(resolve)
            note("standard-precedence", name, "resolve_precedence")
        order = [x for x in resolve.get("order") or [] if x in reads]
        for src in STANDARD:  # a missing source takes its standard place among the stated ones
            if src in reads and src not in order:
                rank = STANDARD.index(src)
                at = next((i for i, x in enumerate(order) if STANDARD.index(x) > rank), len(order))
                order.insert(at, src)
        after = [reads[x]["id"] for x in order]
        if resolve.get("order") != order or resolve.get("after") != after:
            resolve["order"], resolve["after"] = order, after
            note("standard-precedence", resolve["id"], ",".join(order))
        # a rule that consumes nothing, or a raw read, consumes the resolved value
        read_ids = {o["id"] for o in reads.values()}
        for o in mine:
            if o.get("op") in RULE_OPS:
                have = [a for a in o.get("after") or [] if a not in read_ids]
                if not have:
                    have = [resolve["id"]]
                if have != list(o.get("after") or []):
                    o["after"] = have
                    note("data-edge", o["id"], f"after {have}")

    first = [o for o in ops if o.get("op") == "read_source"]
    second = [o for o in ops if o.get("op") == "resolve_precedence"]
    last = [o for o in ops if o.get("op") == "format_error"]
    rest = [o for o in ops if o not in first and o not in second and o not in last]
    done = {o.get("id") for o in first + second}
    ordered: list[dict[str, Any]] = []
    while rest:  # data order among the rules, otherwise the stated order
        pick = next((o for o in rest if all(a in done or a not in ids for a in o.get("after") or [])), rest[0])
        rest.remove(pick)
        ordered.append(pick)
        done.add(pick.get("id"))
    if ops:
        s["ops"] = first + second + ordered + last
    return s, changes


def findings(spec: dict[str, Any], adapter: str) -> list[dict[str, str]]:
    """Every static problem, machine-readable. Empty means the spec is well formed and passes the repository lint."""
    from pydantic import ValidationError

    from repoforge.ir import policy
    from repoforge.ir.models import Feature
    from repoforge.ir.validation import problems

    try:
        f = Feature.model_validate(spec)
    except ValidationError as exc:
        return [{"rule": "schema", "node": ".".join(str(x) for x in e["loc"]), "expected": e["msg"],
                 "found": repr(e.get("input"))[:80]} for e in exc.errors()[:6]]
    out = []
    for text in problems(f)[:6]:
        m = re.match(r"(?:op|param|api) ([\w.]+)[ :]", text)
        out.append({"rule": "graph", "node": m.group(1) if m else "-", "expected": text, "found": "-"})
    if out:
        return out
    for text in policy.secret_echo(f):
        out.append({"rule": "secret-echo", "node": "-", "expected": text, "found": "-"})
    for p in f.command.params:
        reads = [o.source for o in f.ops if o.op == "read_source" and o.param == p.name]
        wanted = _sources(adapter, p.model_dump())
        missing = [x for x in wanted if x not in reads]
        if reads and missing:
            out.append({"rule": "param-sources", "node": p.name, "expected": ",".join(wanted),
                        "found": ",".join(reads)})
    return out
