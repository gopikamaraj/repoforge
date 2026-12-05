"""Round 2's pre-registered duplicate measure (``docs/research/specgen2/PREREG.md``).

Three components for a pair of tasks:

- ``S_site``: round 1's code-site measure, unchanged: max(function-level D7 Jaccard, changed-line Jaccard). The strict
  gate calls a pair a duplicate when ``S_site >= 0.5``.
- ``S_struct``: IR structure. The rule graph of a spec: its rule nodes (every op except ``read_source`` and a
  ``resolve_precedence`` in the library's standard order, which every parameter has), the ``format_error`` nodes they
  word their failures with, and the parameters they act on. Node labels carry op types and kinds only (no names, no
  values, no messages). Edges are typed: ``acts`` (rule to parameter), ``error`` (rule to its format_error) and
  ``data`` (rule to a rule it consumes). Weisfeiler-Lehman relabelling to depth 2; ``S_struct`` is the multiset
  Jaccard of the labels of depths 0, 1 and 2.
- ``S_behav``: behaviour. Each rule node gets a signature: its rule kind, trigger class, outcome class and the sources
  involved. ``S_behav`` is the multiset Jaccard of the signature tokens of all rule nodes.

The rule: a pair is a duplicate when ``S_site >= SITE_T and max(S_struct, S_behav) >= tau``. A pair with a task that
has no IR spec has no ``S_struct`` / ``S_behav``; it falls back to the strict gate (``S_site >= SITE_T``).

Nothing here depends on a repository: it reads IR features only.
"""

from __future__ import annotations

import hashlib
from collections import Counter
from dataclasses import dataclass
from typing import Any

SITE_T = 0.5
STANDARD_ORDER = ("cli", "env", "config", "default")
WL_DEPTH = 2

KIND = {"validate": "check", "parse": "parse", "transform": "transform", "conflict": "conflict",
        "require_together": "require", "accumulate": "count", "resolve_precedence": "precedence",
        "help_fragment": "help", "help_option": "help", "activate": "activation", "merge": "merge",
        "declare_check": "declaration", "record_state": "state", "extension": "extension", "prompt": "prompt"}
DEFAULT_ERROR = {"conflict": "usage", "require_together": "usage", "merge": "usage"}  # else bad_parameter


def mjaccard(a: Counter, b: Counter) -> float:
    """Multiset Jaccard: sum of minimum counts over sum of maximum counts (1.0 when both are empty)."""
    keys = set(a) | set(b)
    if not keys:
        return 1.0
    return sum(min(a[k], b[k]) for k in keys) / sum(max(a[k], b[k]) for k in keys)


def _standard(o: Any) -> bool:
    return o.op == "resolve_precedence" and tuple(o.order) == tuple(x for x in STANDARD_ORDER if x in o.order)


def rule_nodes(f: Any) -> list[Any]:
    return [o for o in f.ops if o.op not in ("read_source", "format_error") and not _standard(o)]


def label(o: Any) -> str:
    """An op's type and kind, with no names or values."""
    if o.op == "validate":
        k = o.predicate.kind
        return f"validate:{k}:items" if k == "length" and getattr(o.predicate, "applies_to", "value") == "items" \
            else f"validate:{k}"
    if o.op == "transform":
        return f"transform:{o.fn.kind}"
    if o.op == "parse":
        return f"parse:{o.grammar.kind}"
    if o.op == "help_fragment":
        return f"help:{o.slot}:{o.key}"
    if o.op == "accumulate":
        return f"accumulate:{o.policy}:{'capped' if o.max_count else 'open'}"
    if o.op == "resolve_precedence":
        return "precedence:reordered"
    if o.op == "format_error":
        return f"format_error:{o.error_class}:{o.exit_code}"
    if o.op == "merge":
        return f"merge:{o.policy}{':by-source' if o.by_source else ''}"
    if o.op == "extension":
        return f"extension:{o.ext}"
    return o.op


def _params_of(o: Any) -> list[str]:
    ps = list(getattr(o, "params", ()) or ())
    if getattr(o, "param", None):
        ps.append(o.param)
    return ps


def new_types(f: Any) -> set[str]:
    return {a.name for a in getattr(f, "api", None) or [] if a.kind == "new_type" and a.name}


def param_label(p: Any, own_types: set[str] = frozenset()) -> str:
    """A parameter's kind and value domain. A type the spec itself declares is a name, so it is labelled
    ``new-type`` (renaming the type must not change the structure)."""
    t = "new-type" if p.type in own_types else p.type
    dom = "items" if (p.multiple or p.nargs == -1) else ("count" if p.count else t)
    return f"param:{p.kind}:{dom}"


# --- S_struct: Weisfeiler-Lehman over the rule graph -------------------------------------------------------------


def rule_graph(f: Any) -> tuple[dict[str, str], list[tuple[str, str, str]]]:
    """(node -> base label, [(src, edge type, dst)])."""
    ops = {o.id: o for o in f.ops}
    params = {p.name: p for p in f.command.params}
    nodes: dict[str, str] = {}
    edges: list[tuple[str, str, str]] = []
    rules = rule_nodes(f)
    own = new_types(f)
    ids = {o.id for o in rules}
    for o in rules:
        nodes[f"o:{o.id}"] = label(o)
        for pn in _params_of(o):
            if pn in params:
                nodes[f"p:{pn}"] = param_label(params[pn], own)
                edges.append((f"o:{o.id}", "acts", f"p:{pn}"))
        err = getattr(o, "on_error", None)
        if err and err in ops:
            nodes[f"o:{err}"] = label(ops[err])
            edges.append((f"o:{o.id}", "error", f"o:{err}"))
        for a in getattr(o, "after", ()) or ():
            if a in ids:
                edges.append((f"o:{o.id}", "data", f"o:{a}"))
    return nodes, edges


def _h(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()[:12]


def wl_labels(f: Any, depth: int = WL_DEPTH) -> Counter:
    nodes, edges = rule_graph(f)
    nbrs: dict[str, list[tuple[str, str]]] = {n: [] for n in nodes}
    for s, t, d in edges:
        nbrs[s].append((f"{t}>", d))
        nbrs[d].append((f"{t}<", s))
    cur = dict(nodes)
    out: Counter = Counter(f"0:{v}" for v in cur.values())
    for i in range(1, depth + 1):
        nxt = {n: _h(cur[n] + "|" + ",".join(sorted(f"{t}{cur[m]}" for t, m in nbrs[n]))) for n in nodes}
        out.update(f"{i}:{v}" for v in nxt.values())
        cur = nxt
    return out


def s_struct(fa: Any, fb: Any) -> float:
    return mjaccard(wl_labels(fa), wl_labels(fb))


# --- S_behav: rule signatures ------------------------------------------------------------------------------------


def trigger(o: Any) -> str:
    if o.op == "validate":
        k = o.predicate.kind
        if k == "range":
            return "value-range"
        if k == "length":
            return "count" if getattr(o.predicate, "applies_to", "value") == "items" else "value-range"
        if k in ("regex", "one_of"):
            return "pattern"
        return "presence"  # required
    return {"parse": "pattern", "accumulate": "count", "conflict": "combination", "require_together": "combination",
            "merge": "combination", "resolve_precedence": "source", "record_state": "source",
            "activate": "presence", "transform": "presence", "prompt": "presence", "help_fragment": "help-request",
            "help_option": "help-request", "declare_check": "declaration"}.get(o.op, o.op)


def outcome(o: Any, ops: dict[str, Any]) -> str:
    err = ops.get(getattr(o, "on_error", None) or "")
    fails = o.op in ("validate", "parse", "conflict", "require_together") or (
        o.op == "accumulate" and o.max_count) or (o.op == "merge" and o.policy == "error")
    if fails or err is not None:
        cls = err.error_class if err is not None else DEFAULT_ERROR.get(o.op, "bad_parameter")
        code = err.exit_code if err is not None else 2
        return f"error:{cls}:{code}"
    return {"transform": "value-transform", "accumulate": "value-transform", "resolve_precedence": "value-selection",
            "activate": "value-selection", "help_fragment": "help-change", "help_option": "help-change",
            "record_state": "state-exposed", "declare_check": "definition-error", "prompt": "prompt"}.get(o.op, o.op)


def sources(o: Any) -> tuple[str, ...]:
    for attr in ("explicit_sources", "count_sources", "order"):
        v = getattr(o, attr, None)
        if v:
            return tuple(sorted(v))
    return ()


def signature(o: Any, ops: dict[str, Any]) -> list[str]:
    return [f"kind:{label(o)}", f"trigger:{trigger(o)}", f"outcome:{outcome(o, ops)}"] + \
        [f"source:{s}" for s in sources(o)]


def behav_tokens(f: Any) -> Counter:
    ops = {o.id: o for o in f.ops}
    out: Counter = Counter()
    for o in rule_nodes(f):
        out.update(signature(o, ops))
    return out


def s_behav(fa: Any, fb: Any) -> float:
    return mjaccard(behav_tokens(fa), behav_tokens(fb))


# --- the rule ----------------------------------------------------------------------------------------------------


@dataclass
class Score:
    s_site: float
    s_struct: float | None
    s_behav: float | None

    def strict(self) -> bool:
        return self.s_site >= SITE_T

    def prereg(self, tau: float) -> bool:
        if self.s_struct is None or self.s_behav is None:
            return self.strict()  # no IR spec on one side: the strict gate decides
        return self.s_site >= SITE_T and max(self.s_struct, self.s_behav) >= tau


def score(s_site: float, fa: Any | None, fb: Any | None) -> Score:
    if fa is None or fb is None:
        return Score(s_site, None, None)
    return Score(s_site, s_struct(fa, fb), s_behav(fa, fb))
