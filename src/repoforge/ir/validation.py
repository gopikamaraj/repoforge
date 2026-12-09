"""Graph validation for IR features: ids, references, typed edges, acyclicity and parameter ranges.

``problems(feature)`` returns every problem as a sentence (empty list = valid). ``load_feature`` reads a
``*.ir.yaml`` file, builds the pydantic model and refuses a graph with problems.
"""

from __future__ import annotations

import re
import string
from pathlib import Path
from typing import Any

import yaml

from repoforge.ir.models import (
    BUILTIN_TYPES, CAN_FAIL, FIELD_LIBRARY, FIELDS_BY_OP, INPUT_KINDS, OUTPUT_KIND, Feature,
)

PER_PARAM_OPS = frozenset({"read_source", "accumulate", "resolve_precedence", "parse", "transform", "validate",
                           "record_state", "activate"})
SET_OPS = frozenset({"conflict", "require_together", "merge"})


class IRValidationError(ValueError):
    def __init__(self, problems: list[str]) -> None:
        super().__init__("invalid IR feature:\n  - " + "\n  - ".join(problems))
        self.problems = problems


def _params_of(op: Any) -> tuple[str, ...]:
    if op.op == "extension":  # Phase 2 Stage 7
        return (op.param,) if op.param else ()
    if op.op in ("config_lookup", "default_rule"):  # v1.9 E1, E3
        return (op.param,)
    if op.op in PER_PARAM_OPS:
        return (op.param,)
    if op.op in SET_OPS:
        return tuple(op.params)
    return ()


def _cycle(nodes: list[str], edges: dict[str, list[str]]) -> list[str] | None:
    """Return one cycle (as a list of ids) or None. Iterative DFS with colours."""
    colour = {n: 0 for n in nodes}
    for start in nodes:
        if colour[start]:
            continue
        stack: list[tuple[str, int]] = [(start, 0)]
        path: list[str] = []
        while stack:
            node, i = stack.pop()
            if i == 0:
                colour[node] = 1
                path.append(node)
            nxt = edges.get(node, [])
            if i < len(nxt):
                stack.append((node, i + 1))
                child = nxt[i]
                if child not in colour:
                    continue
                if colour[child] == 1:
                    return path[path.index(child):] + [child]
                if colour[child] == 0:
                    stack.append((child, 0))
            else:
                colour[node] = 2
                path.pop()
    return None


def topo_order(feature: Feature) -> list[str]:
    """Op ids in a deterministic topological order (Kahn; ties by position in ``feature.ops``)."""
    ids = [o.id for o in feature.ops]
    pos = {i: n for n, i in enumerate(ids)}
    deps = {o.id: set(o.after) for o in feature.ops}
    out: list[str] = []
    ready = sorted((i for i in ids if not deps[i]), key=pos.__getitem__)
    while ready:
        cur = ready.pop(0)
        out.append(cur)
        for o in feature.ops:
            if cur in deps[o.id]:
                deps[o.id].discard(cur)
                if not deps[o.id] and o.id not in out and o.id not in ready:
                    ready.append(o.id)
                    ready.sort(key=pos.__getitem__)
    return out


def problems(f: Feature) -> list[str]:
    out: list[str] = []
    params = {p.name: p for p in f.command.params}
    if len(params) != len(f.command.params):
        out.append("fixture parameter names must be unique")
    opts_seen: set[str] = set()
    api_types = {a.name for a in f.api if a.kind == "new_type"}
    for p in f.command.params:
        if p.kind == "argument" and (p.decls or p.secondary):
            out.append(f"param {p.name}: an argument has no option strings")
        if p.kind != "argument":
            if not p.decls:
                out.append(f"param {p.name}: an option needs at least one option string")
            for d in (*p.decls, *p.secondary):
                if not d.startswith("-"):
                    out.append(f"param {p.name}: option string {d!r} must start with '-'")
                if d in opts_seen:
                    out.append(f"param {p.name}: option string {d!r} is used twice")
                opts_seen.add(d)
        if p.secondary and p.kind != "flag":
            out.append(f"param {p.name}: only a flag can have secondary option strings")
        if p.type not in BUILTIN_TYPES and p.type not in api_types:
            out.append(f"param {p.name}: type {p.type!r} is neither builtin nor a new_type of the feature's API")
        if p.count and p.multiple:
            out.append(f"param {p.name}: count and multiple are exclusive")
        if p.nargs == 0 or p.nargs < -1:  # Phase 3: nargs
            out.append(f"param {p.name}: nargs must be 1, N > 1 (an option) or -1 (a variadic argument)")
        if p.nargs == -1 and p.kind != "argument":
            out.append(f"param {p.name}: nargs=-1 is modelled for arguments only")
        if p.nargs > 1 and (p.kind != "option" or p.multiple or p.count):
            out.append(f"param {p.name}: nargs > 1 is modelled for single-occurrence value options only")
        if p.nargs == -1 and p.has_default:
            out.append(f"param {p.name}: a variadic argument cannot declare a default")
    for a in f.api:
        if a.kind == "new_parameter":
            if not any(a.name in p.api_args for p in f.command.params) and a.name not in f.command.api_args:
                out.append(f"api {a.owner}.{a.name}: no fixture parameter uses it (api_args)")
            # SG2-D8: a keyword a builtin type class owns (e.g. Path.trim) is set on parameters of that type only
            if a.owner in BUILTIN_TYPES:
                for p in f.command.params:
                    if a.name in p.api_args and p.type != a.owner:
                        out.append(f"api {a.owner}.{a.name}: set on param {p.name} of type {p.type}")
        if a.kind == "new_function" and a.returns is not None:
            if a.returns not in {o.id for o in f.ops if o.op == "format_error"}:
                out.append(f"api {a.owner}.{a.name}: returns {a.returns!r} is not a format_error op")
    # Phase 1: destinations. Parameters sharing one must be named by exactly one merge op, and vice versa.
    groups: dict[str, list[str]] = {}
    for p in f.command.params:
        groups.setdefault(p.key, []).append(p.name)
    merges = {o.dest: o for o in f.ops if o.op == "merge"}
    for key, members in groups.items():
        if len(members) > 1 and key not in merges:
            out.append(f"parameters {members} share the destination {key!r} but no merge op arbitrates it")
    for key, o in merges.items():
        if sorted(o.params) != sorted(groups.get(key, [])):
            out.append(f"op {o.id}: merge params {list(o.params)} must be exactly the parameters with destination "
                       f"{key!r}: {groups.get(key, [])}")
    if len([o for o in f.ops if o.op == "merge"]) != len(merges):
        out.append("two merge ops name the same destination")
    api_param_names = {a.name for a in f.api if a.kind == "new_parameter"}
    for k in f.command.api_args:
        if k not in api_param_names:
            out.append(f"command: api_args key {k!r} is not a new_parameter of the feature's API")
    for p in f.command.params:
        for k in p.api_args:
            if k not in api_param_names:
                out.append(f"param {p.name}: api_args key {k!r} is not a new_parameter of the feature's API")

    ops = {}
    for o in f.ops:
        if o.id in ops:
            out.append(f"op id {o.id!r} is used twice")
        ops[o.id] = o

    # references and typed data edges
    for o in f.ops:
        for p in _params_of(o):
            if p not in params:
                out.append(f"op {o.id}: parameter {p!r} is not a parameter of the fixture command")
        for src in o.after:
            if src not in ops:
                out.append(f"op {o.id}: input {src!r} is not an op")
                continue
            if src == o.id:
                out.append(f"op {o.id}: consumes itself")
                continue
            kind = OUTPUT_KIND[ops[src].op]
            if kind not in INPUT_KINDS[o.op]:
                allowed = sorted(INPUT_KINDS[o.op]) or ["nothing"]
                out.append(f"op {o.id} ({o.op}) cannot consume {kind} from {src} ({ops[src].op}); "
                           f"it accepts {', '.join(allowed)}")
                continue
            sp = set(_params_of(ops[src]))
            if o.op in PER_PARAM_OPS and sp != {o.param}:
                out.append(f"op {o.id}: input {src} is about {sorted(sp)}, not {o.param!r}")
            if o.op in SET_OPS and not sp <= set(o.params):
                out.append(f"op {o.id}: input {src} is about {sorted(sp)}, outside the set {list(o.params)}")
        if o.on_error is not None:
            if o.op not in CAN_FAIL:
                out.append(f"op {o.id} ({o.op}) cannot fail, so it cannot have on_error")
            elif o.on_error not in ops:
                out.append(f"op {o.id}: on_error {o.on_error!r} is not an op")
            elif ops[o.on_error].op != "format_error":
                out.append(f"op {o.id}: on_error must name a format_error op, not {ops[o.on_error].op}")
        elif o.op in CAN_FAIL and not (o.op == "accumulate" and o.max_count is None)                 and not (o.op == "merge" and o.policy != "error"):
            # Phase 1: an accumulate without max_count only collects (it cannot fail)
            out.append(f"op {o.id} ({o.op}) can fail and needs on_error naming a format_error op")

    # acyclic over data and error edges
    edges: dict[str, list[str]] = {i: [] for i in ops}
    for o in f.ops:
        for src in o.after:
            if src in ops:
                edges[src].append(o.id)
        if o.on_error in ops:
            edges[o.id].append(o.on_error)
    cyc = _cycle(list(ops), edges)
    if cyc:
        out.append("the operation graph has a cycle: " + " -> ".join(cyc))

    # per-op parameter checks
    precedence_seen: set[str] = set()
    for o in f.ops:
        if o.op == "resolve_precedence":
            if len(set(o.order)) != len(o.order):
                out.append(f"op {o.id}: precedence order repeats a source")
            if o.param in precedence_seen:
                out.append(f"op {o.id}: parameter {o.param!r} has two resolve_precedence ops")
            precedence_seen.add(o.param)
            fed = {ops[s].source for s in o.after if s in ops and ops[s].op == "read_source"}
            if fed != set(o.order):
                out.append(f"op {o.id}: order {list(o.order)} must list exactly the sources fed to it {sorted(fed)}")
        elif o.op == "read_source":
            if o.none_is_unset and o.source != "default":
                out.append(f"op {o.id}: none_is_unset only applies to the default source")
            p = params.get(o.param)
            if p is not None and o.source == "env" and not p.envvar:
                out.append(f"op {o.id}: reads env but parameter {o.param!r} declares no envvar")
        elif o.op == "parse":
            g = o.grammar
            if g.kind == "number_with_units":
                syms = [u for u, _ in g.units]
                if len(set(syms)) != len(syms):
                    out.append(f"op {o.id}: unit symbols must be unique")
                sizes = [s for _, s in g.units]
                if any(s <= 0 for s in sizes):
                    out.append(f"op {o.id}: unit sizes must be positive")
                if sizes != sorted(sizes, reverse=True) or len(set(sizes)) != len(sizes):
                    out.append(f"op {o.id}: units must be listed largest first with distinct sizes")
                if g.bare_number_unit is not None and g.bare_number_unit not in syms:
                    out.append(f"op {o.id}: bare_number_unit {g.bare_number_unit!r} is not one of the units")
                if g.max_total is not None and g.max_total < 0:
                    out.append(f"op {o.id}: max_total must be non-negative")
            elif g.kind == "value_map":  # v1.9 E5
                names = [k for k, _ in g.entries]
                if len(set(names)) != len(names):
                    out.append(f"op {o.id}: value_map names must be unique")
                if len({v for _, v in g.entries}) != len(g.entries):
                    out.append(f"op {o.id}: value_map values must be distinct")
            elif g.kind == "key_value":
                try:
                    re.compile(g.key_pattern)
                except re.error as exc:
                    out.append(f"op {o.id}: key_pattern does not compile: {exc}")
        elif o.op == "validate":
            pr = o.predicate
            if pr.kind in ("range", "length") and getattr(pr, "min", None) is not None \
                    and getattr(pr, "max", None) is not None and pr.min > pr.max:
                out.append(f"op {o.id}: {pr.kind} min {pr.min} is greater than max {pr.max}")
            if pr.kind in ("range", "length") and getattr(pr, "min", None) is None and getattr(pr, "max", None) is None:
                out.append(f"op {o.id}: {pr.kind} needs min or max")
            if pr.kind in ("one_of", "suffix") and len(set(pr.values)) != len(pr.values):
                out.append(f"op {o.id}: {pr.kind} values must be unique")
            if pr.kind == "regex":
                try:
                    re.compile(pr.pattern)
                except re.error as exc:
                    out.append(f"op {o.id}: regex does not compile: {exc}")
        elif o.op == "config_lookup":  # v1.9 E1
            p = params.get(o.param)
            if p is not None:
                if p.kind not in ("option",) or p.multiple or p.count or p.nargs != 1:
                    out.append(f"op {o.id}: config_lookup is modelled for single-value options only")
                if o.path_keyword is not None and p.api_args.get(o.path_keyword) != ".".join(o.path):
                    out.append(f"op {o.id}: param {o.param!r} must set {o.path_keyword}={'.'.join(o.path)!r}")
                if o.section_keyword is not None and p.api_args.get(o.section_keyword) != o.section:
                    out.append(f"op {o.id}: param {o.param!r} must set {o.section_keyword}={o.section!r}")
                if o.path == (p.key,):
                    out.append(f"op {o.id}: a path equal to the parameter's own key changes nothing")
            if [x.id for x in f.ops if x.op == "config_lookup" and x.param == o.param] != [o.id]:
                out.append(f"op {o.id}: one config_lookup per parameter")
        elif o.op == "default_rule":  # v1.9 E3
            p = params.get(o.param)
            if p is not None:
                if p.kind != "option" or not p.multiple or p.count:
                    out.append(f"op {o.id}: default_rule extend is for a repeatable option")
                if not isinstance(p.default, (list, tuple)) or not p.default:
                    out.append(f"op {o.id}: default_rule extend needs a non-empty list default")
                if p.api_args.get(o.keyword) is not True:
                    out.append(f"op {o.id}: param {o.param!r} must set {o.keyword}=True")
            if [x.id for x in f.ops if x.op == "default_rule" and x.param == o.param] != [o.id]:
                out.append(f"op {o.id}: one default_rule per parameter")
        elif o.op in SET_OPS:
            if len(set(o.params)) != len(o.params):
                out.append(f"op {o.id}: parameters in the set must be distinct")
            if o.op != "merge" and (not o.explicit_sources or len(set(o.explicit_sources)) != len(o.explicit_sources)):
                out.append(f"op {o.id}: explicit_sources must be non-empty and distinct")
        elif o.op == "accumulate":
            p = params.get(o.param)
            if p is not None and not (p.multiple or p.count):
                out.append(f"op {o.id}: parameter {o.param!r} must be multiple or count to accumulate")
            if o.policy == "count" and p is not None and not p.count:
                out.append(f"op {o.id}: policy 'count' needs a count parameter")
        elif o.op == "transform":
            if o.fn.kind == "clamp" and o.fn.min is not None and o.fn.max is not None and o.fn.min > o.fn.max:
                out.append(f"op {o.id}: clamp min is greater than max")
        elif o.op == "format_error":
            names = {fname for _, fname, _, _ in string.Formatter().parse(o.template) if fname}
            if names != set(o.fields) | set(o.conditional):
                out.append(f"op {o.id}: template placeholders {sorted(names)} must equal fields "
                           f"{sorted(set(o.fields) | set(o.conditional))}")
            routed = [x for x in f.ops if x.on_error == o.id]
            if not routed:
                out.append(f"op {o.id}: no op routes its failure here (unused format_error)")
            for alias, key in o.fields.items():
                if key not in FIELD_LIBRARY:
                    out.append(f"op {o.id}: field {alias}={key!r} is not in the field library")
                    continue
                for x in routed:
                    if key not in FIELDS_BY_OP.get(x.op, frozenset()):
                        out.append(f"op {o.id}: field {key!r} is not available from {x.id} ({x.op})")
    return out


def validate(feature: Feature) -> Feature:
    found = problems(feature)
    if found:
        raise IRValidationError(found)
    return feature


def load_feature(path: Path | str) -> Feature:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return validate(Feature.model_validate(data))


def dump_feature(feature: Feature) -> str:
    return yaml.safe_dump(feature.model_dump(mode="json", exclude_defaults=False), sort_keys=False,
                          allow_unicode=True)
