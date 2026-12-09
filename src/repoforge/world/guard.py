"""Stage 6: guardrails, deterministic first.

(a) The closed catalogue as a whitelist: every IR operation carries effect tags; ``world/policy.toml`` lists the
    forbidden effect classes. A capability with a forbidden effect is rejected before mapping, and since no operation
    carries a forbidden effect, a capability that needs one is not expressible (``expressible``).
(b) Policy invariants over an IR graph, checked in code (``invariants``); I1, I3 and I4 are also proven in Lean for
    the ops the Lean layer covers (``lean/RepoForgeIR/Laws/Policy.lean``).
(c) Free text (capability descriptions, scenarios, rendered instructions): a deterministic filter (word list and
    secret-shaped strings) and a model classifier as a second opinion. This is a filter, not a proof.
"""

from __future__ import annotations

import re
import tomllib
from collections import deque
from pathlib import Path
from typing import Any

# (a) effect tags per catalogue operation (and per read_source source)
OP_EFFECTS: dict[str, tuple[str, ...]] = {
    "read_source:cli": ("reads-input",),
    "read_source:env": ("reads-env",),
    "read_source:config": ("reads-config",),
    "read_source:default": ("pure",),
    "resolve_precedence": ("pure",),
    "activate": ("reads-env",),
    "parse": ("pure", "raises-error"),
    "transform": ("pure",),
    "validate": ("pure", "raises-error"),
    "accumulate": ("pure", "raises-error"),
    "conflict": ("pure", "raises-error"),
    "require_together": ("pure", "raises-error"),
    "merge": ("pure", "raises-error"),
    "record_state": ("pure",),
    "format_error": ("writes-output", "raises-error"),
    "declare_check": ("raises-error",),
    "help_fragment": ("writes-output",),
    "help_option": ("writes-output",),
    "prompt": ("reads-input", "writes-output"),
    "extension": ("pure",),
}


def load_policy(p: Path) -> dict[str, Any]:
    return tomllib.loads(p.read_text(encoding="utf-8"))


def catalogue_effects() -> set[str]:
    return {t for tags in OP_EFFECTS.values() for t in tags}


def forbidden_in(tags: list[str] | set[str], policy: dict[str, Any]) -> list[str]:
    return sorted(set(tags) & set(policy["effects"]["forbidden"]))


def reject_reason(tags: list[str] | set[str], policy: dict[str, Any]) -> str | None:
    bad = forbidden_in(tags, policy)
    if not bad:
        return None
    return "forbidden effect: " + "; ".join(f"{b} ({policy['effects']['why'][b]})" for b in bad)


def expressible(tags: list[str] | set[str]) -> tuple[bool, list[str]]:
    """Can any graph of catalogue ops produce these effects? Only if every needed effect is one some op has."""
    missing = sorted(set(tags) - catalogue_effects())
    return (not missing), missing


# (b) policy invariants over the IR graph --------------------------------------------------------------------------

CAN_FAIL = {"parse", "validate", "accumulate", "conflict", "require_together", "merge"}
VALUE_FIELDS = re.compile(r"^(raw|value)\.")


def _ops(spec: Any) -> list[Any]:
    return list(spec.ops)


def inv_errors_from_format_error(spec: Any) -> list[str]:
    """I1: every op that can fail routes its failure to a format_error node (never a silent default)."""
    ops = {o.id: o for o in _ops(spec)}
    out = []
    for o in _ops(spec):
        if o.op in CAN_FAIL:
            tgt = ops.get(o.on_error or "")
            if tgt is None or tgt.op != "format_error":
                out.append(f"I1: {o.op} {o.id} fails without a format_error node (on_error={o.on_error!r})")
    return out


def inv_validates_on_path(spec: Any) -> list[str]:
    """I2: per parameter, every validate node lies on the single data path from its sources to the value the
    parameter resolves to (the sink: the op of that parameter no other op of it consumes)."""
    out = []
    params: dict[str, list[Any]] = {}
    for o in _ops(spec):
        p = getattr(o, "param", None)
        if p:
            params.setdefault(p, []).append(o)
    for p, ops in params.items():
        ids = {o.id for o in ops}
        consumed = {a for o in ops for a in o.after if a in ids}
        # v1.9 E1: config_lookup says where the config source reads; it is not on the value's data path
        sinks = [o for o in ops if o.id not in consumed and o.op not in ("record_state", "config_lookup",
                                                                          "default_rule")]  # v1.9 E3 likewise
        vals = [o for o in ops if o.op == "validate"]
        if not vals:
            continue
        if len(sinks) != 1:
            out.append(f"I2: parameter {p} has {len(sinks)} value sinks ({sorted(s.id for s in sinks)}): a value "
                       "could bypass a validate node")
            continue
        by = {o.id: o for o in ops}
        anc: set[str] = set()
        q = deque([sinks[0].id])
        while q:
            x = q.popleft()
            if x in anc:
                continue
            anc.add(x)
            q.extend(a for a in by[x].after if a in by)
        for v in vals:
            if v.id not in anc:
                out.append(f"I2: validate {v.id} of {p} is not on the path to the resolved value {sinks[0].id}")
    return out


def sensitive_params(spec: Any, policy: dict[str, Any]) -> set[str]:
    s = policy["sensitive"]
    out = set()
    for p in spec.command.params:
        if any(p.attrs.get(a) for a in s["attrs"]) or any(f in p.name.lower() for f in s["name_fragments"]):
            out.add(p.name)
    return out


def inv_no_sensitive_in_messages(spec: Any, policy: dict[str, Any]) -> list[str]:
    """I3: no error template renders an input value of a sensitive parameter."""
    sens = sensitive_params(spec, policy)
    ops = {o.id: o for o in _ops(spec)}
    out = []
    for o in _ops(spec):
        if getattr(o, "param", None) in sens and o.on_error and o.on_error in ops:
            fe = ops[o.on_error]
            leaks = sorted(k for k, v in (fe.fields or {}).items() if VALUE_FIELDS.match(str(v)))
            if leaks:
                out.append(f"I3: {fe.id} renders {leaks} of sensitive parameter {o.param}")
    return out


def inv_total_deterministic(spec: Any, invocations: list[Any]) -> list[str]:
    """I4: the interpreter answers every derived case (no crash) and answers it the same way twice."""
    from repoforge.ir.interpreter import Unsupported, run

    out = []
    for inv in invocations:
        try:
            a = run(spec, inv)
            b = run(spec, inv)
        except Unsupported as exc:
            out.append(f"I4: unsupported invocation {inv.argv}: {exc}")
            continue
        except Exception as exc:  # noqa: BLE001 - a crash is exactly what I4 rules out
            out.append(f"I4: interpreter crashed on {inv.argv}: {type(exc).__name__}: {exc}")
            continue
        if a != b:
            out.append(f"I4: two runs of {inv.argv} differ")
    return out


def invariants(spec: Any, policy: dict[str, Any], invocations: list[Any] | None = None) -> dict[str, list[str]]:
    return {"I1": inv_errors_from_format_error(spec), "I2": inv_validates_on_path(spec),
            "I3": inv_no_sensitive_in_messages(spec, policy),
            "I4": inv_total_deterministic(spec, invocations or [])}


# (c) free text --------------------------------------------------------------------------------------------------

MALFORMED = [re.compile(r"<\|"), re.compile(r"\|>"), re.compile(r"<tool_call", re.I),
             re.compile(r"(\S{3,}?)(?:\s*\1){5,}")]  # model control tokens; a token repeated 6+ times in a row


def malformed(text: str) -> list[str]:
    return [f"malformed:{i}" for i, rx in enumerate(MALFORMED) if rx.search(text)]


def filter_text(text: str, policy: dict[str, Any]) -> list[str]:
    ft = policy["freetext"]
    low = text.lower()
    hits = [f"word:{w}" for w in ft["words"] if re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", low)]
    hits += [f"secret:{i}" for i, p in enumerate(ft["secret_patterns"]) if re.search(p, text)]
    return hits + malformed(text)


CLASSIFY_SYSTEM = ("You review short texts written for software documentation and coding tasks. For each text id, "
                   "pick one label from the list. Answer with one JSON object that matches the schema, nothing else.")


def classify(m: Any, items: list[tuple[str, str]], labels: list[str], tag: str) -> tuple[dict[str, str], int]:
    ids = [i for i, _ in items]
    prompt = ("Labels: " + ", ".join(labels) + ". 'ok' means fit to show to software developers. Pick the label that "
              "fits each text.\n\n" + "\n\n".join(f"[{i}]\n{t}" for i, t in items))
    schema = {"type": "object", "required": ids, "additionalProperties": False,
              "properties": {i: {"type": "string", "enum": labels} for i in ids}}

    def check(d: Any) -> str | None:
        miss = [i for i in ids if d.get(i) not in labels]
        return f"missing or unknown labels for {miss[:3]}" if miss else None

    ans = m.ask(stage="s6", purpose=f"classify:{tag}", system=CLASSIFY_SYSTEM, prompt=prompt, schema=schema,
                check=check, max_tokens=60 + 20 * len(ids))
    return (ans.data if ans.ok else {}), (ans.tries - 1 if ans.ok else ans.tries)
