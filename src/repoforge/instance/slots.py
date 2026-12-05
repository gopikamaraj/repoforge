"""A fresh instance of a spec: the same op graph, with its slots re-filled (names, numeric limits, message templates).

Pure and deterministic: the same parent spec and seed give the same instance spec. No model is called. The options of
every slot come from the specgen lexicon, boundary sets and template library (``repoforge.specgen.enumerate``), under
the secret-echo policy (``repoforge.ir.policy``). Code filters them (novel, not the parent's value, meaningful for the
value domain); the seed picks among what is left. A keyword whose rule the lexicon does not cover keeps its name.
"""

from __future__ import annotations

import copy
import itertools
import random
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from repoforge.core.hashing import sha256_bytes
from repoforge.ir import policy
from repoforge.specgen import enumerate as E

BINDS_RULE = {"accumulate.max_count": "length-max", "length.min": "length-min", "length.max": "length-max"}
# a stem that talks about characters is meaningless for a repeated parameter, and the reverse for text
DOMAIN_UNFIT = {"items": "_chars", "text": "_entries"}


class NoSlot(ValueError):
    """The spec offers nothing the lexicon can re-fill."""


def has_word(text: str, name: str) -> bool:
    return bool(re.search(r"(?<![A-Za-z0-9_])" + re.escape(name) + r"(?![A-Za-z0-9_])", text))


def corpus(paths: list[Path]) -> str:
    return "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in sorted(paths))


def repo_corpus(pin: Path) -> str:
    return corpus([p for p in pin.rglob("*") if p.is_file() and ".git" not in p.parts
                   and p.suffix in (".py", ".rst", ".md", ".txt", ".toml")])


def shipped_corpus(root: Path) -> str:
    return corpus([*root.glob("tasks/*/*/instruction.md"), *root.glob("tasks/*/*/tests/*.py")])


def names_in_use(name: str, texts: list[str]) -> bool:
    """The name as an identifier or as a long option."""
    opt = "--" + name.replace("_", "-")
    return any(has_word(t, name) or re.search(re.escape(opt) + r"(?![A-Za-z0-9-])", t) for t in texts)


@dataclass
class Refill:
    spec: dict[str, Any]
    changes: list[dict[str, Any]] = field(default_factory=list)  # {slot, rule, from, to, options}
    unchanged: list[dict[str, str]] = field(default_factory=list)  # {slot, why}
    new_names: list[str] = field(default_factory=list)


def _domain(param: dict[str, Any]) -> str:
    if param.get("count"):
        return "count"
    if param.get("multiple") or param.get("nargs") == -1:
        return "items"
    return "number" if param.get("type") == "int" else "text"


def _rule_of(api: dict[str, Any]) -> str | None:
    if api.get("binds") in BINDS_RULE:
        return BINDS_RULE[api["binds"]]
    return next((r for r, stems in E.NAME_STEMS.items() if api["name"] in stems), None)


def _limit_site(spec: dict[str, Any], rule: str) -> tuple[dict[str, Any], str] | None:
    side = rule.split("-")[-1]  # max | min
    for op in spec["ops"]:
        if rule == "length-max" and op["op"] == "accumulate" and "max_count" in op:
            return op, "max_count"
        pred = op.get("predicate") or {}
        if op["op"] == "validate" and pred.get("kind") == rule.split("-")[0] and side in pred:
            return pred, side
    return None


def _message_of(spec: dict[str, Any], rule: str) -> dict[str, Any] | None:
    side = rule.split("-")[-1]
    for op in spec["ops"]:
        pred = op.get("predicate") or {}
        hit = ((rule == "length-max" and op["op"] == "accumulate")
               or (op["op"] == "validate" and pred.get("kind") == rule.split("-")[0]
                   and (side in pred or rule == "pattern")))
        if hit and op.get("on_error"):
            return next(o for o in spec["ops"] if o["id"] == op["on_error"])
    return None


def _walk(value: Any, fn) -> Any:  # noqa: ANN001
    if isinstance(value, str):
        return fn(value)
    if isinstance(value, list):
        return [_walk(v, fn) for v in value]
    if isinstance(value, dict):
        return {fn(k) if isinstance(k, str) else k: _walk(v, fn) for k, v in value.items()}
    return value


def _rename_param(spec: dict[str, Any], old: str, new: str) -> None:
    def ref(i: str) -> str:
        return new + i[len(old):] if i.startswith(old + "_") else i

    for p in spec["command"]["params"]:
        if p["name"] == old:
            p["name"] = new
            if p.get("kind", "option") != "argument" and p.get("decls"):
                short = [d for d in p["decls"] if not d.startswith("--")]
                p["decls"] = ([f"-{new[0]}"] if short else []) + [f"--{new.replace('_', '-')}"]
            if p.get("envvar"):
                p["envvar"] = "APP_" + new.upper()
    for op in spec["ops"]:
        op["id"] = ref(op["id"])
        if op.get("param") == old:
            op["param"] = new
        for key in ("after", "params"):
            if isinstance(op.get(key), list):
                op[key] = [new if x == old else ref(x) for x in op[key]]
        if op.get("on_error"):
            op["on_error"] = ref(op["on_error"])
    cmd_args = spec["command"].get("api_args")
    if cmd_args:
        spec["command"]["api_args"] = _walk(cmd_args, lambda s: new if s == old else s)


def _rename_keyword(spec: dict[str, Any], old: str, new: str) -> None:
    def sub(s: str) -> str:
        return re.sub(r"(?<![A-Za-z0-9_])" + re.escape(old) + r"(?![A-Za-z0-9_])", new, s)

    for key in ("title", "summary", "api", "unexpressed"):
        if key in spec:
            spec[key] = _walk(spec[key], sub)
    for p in spec["command"]["params"]:
        if p.get("api_args"):
            p["api_args"] = {new if k == old else k: v for k, v in p["api_args"].items()}
    if spec["command"].get("api_args"):
        spec["command"]["api_args"] = {new if k == old else k: v for k, v in spec["command"]["api_args"].items()}
    for op in spec["ops"]:
        for key in ("template", "keyword", "attr"):
            if isinstance(op.get(key), str):
                op[key] = sub(op[key])
        if op.get("args"):
            op["args"] = _walk(op["args"], sub)
        for cond in op.get("when") or []:
            if cond.get("attr") == old:
                cond["attr"] = new


def refill(parent: dict[str, Any], seed: int, texts: list[str], instance_id: str) -> Refill:
    """``texts``: what a new name must be absent from (the repository at the pin; shipped instructions and tests)."""
    spec = copy.deepcopy(parent)
    rng = random.Random(f"{parent['id']}:{seed}")
    out = Refill(spec)
    params = spec["command"]["params"]
    target_domain = _domain(params[0])
    secret_before = any(policy.secret_name(p["name"]) for p in params)

    # 1. limits (before names: the parent's ids are still in place); a min must stay below a max
    sites = {}
    for api in spec["api"]:
        rule = _rule_of(api)
        site = _limit_site(spec, rule) if rule in E.LIMITS else None
        if site:
            sites[rule] = (api["name"], site)
    if sites:
        rules = sorted(sites)
        old = {r: sites[r][1][0][sites[r][1][1]] for r in rules}
        combos = [c for c in itertools.product(*[E.LIMITS[r] for r in rules])
                  if all(v != old[r] for r, v in zip(rules, c, strict=True))]
        side = {r: r.split("-")[-1] for r in rules}
        combos = [c for c in combos
                  if all(c[i] < c[j] for i, r in enumerate(rules) for j, s in enumerate(rules)
                         if side[r] == "min" and side[s] == "max")]
        if combos:
            pick = rng.choice(sorted(combos))
            for r, value in zip(rules, pick, strict=True):
                kw, (obj, key) = sites[r]
                obj[key] = value
                for p in params:
                    if kw in (p.get("api_args") or {}):
                        p["api_args"][kw] = value
                out.changes.append({"slot": f"limit:{kw}", "rule": r, "from": old[r], "to": value,
                                    "options": E.LIMITS[r]})

    # 2. message templates
    for api in spec["api"]:
        rule = _rule_of(api)
        msg = _message_of(spec, rule) if rule in E.TEMPLATES else None
        if msg is None:
            continue
        options = [{"id": i, "text": t, "value": [t, f]} for i, t, f in E.TEMPLATES[rule]]
        if secret_before:
            options = [o for o in options if not policy.template_echoes(o["value"][1])]
        options = [o for o in options if o["value"][0] != msg["template"]]
        if not options:
            out.unchanged.append({"slot": f"template:{api['name']}", "why": "no other template under the policy"})
            continue
        o = rng.choice(options)
        out.changes.append({"slot": f"template:{api['name']}", "rule": rule, "from": msg["template"],
                            "to": o["value"][0], "options": [x["id"] for x in options]})
        msg["template"], msg["fields"] = o["value"][0], dict(o["value"][1])

    # 3. keyword names
    taken: set[str] = set()
    for old in [a["name"] for a in spec["api"]]:
        api = next(a for a in spec["api"] if a["name"] == old)
        rule = _rule_of(api)
        if rule is None or api["kind"] != "new_parameter":
            out.unchanged.append({"slot": f"keyword:{old}", "why": "the specgen lexicon has no names for this rule"})
            continue
        unfit = DOMAIN_UNFIT.get(target_domain, "\0")
        options = [n for n in E.NAME_STEMS[rule]
                   if n != old and n not in taken and not n.endswith(unfit) and not names_in_use(n, texts)]
        if not options:
            out.unchanged.append({"slot": f"keyword:{old}", "why": "no novel name left in the lexicon"})
            continue
        new = rng.choice(options)
        taken.add(new)
        _rename_keyword(spec, old, new)
        out.changes.append({"slot": f"keyword:{old}", "rule": rule, "from": old, "to": new, "options": options})
        out.new_names.append(new)

    # 4. parameter names (the harness's companion option "name" stays)
    for old in [p["name"] for p in params if p["name"] != "name"]:
        domain = _domain(next(p for p in spec["command"]["params"] if p["name"] == old))
        words = E.PARAM_NAMES.get(domain, E.PARAM_NAMES["text"])
        plain = [w for w in words if not policy.secret_name(w)]
        free = lambda n: n != old and n not in taken and not names_in_use(n, texts)  # noqa: E731, B023
        options = [w for w in plain if free(w)] or [f"{a}_{b}" for a, b in itertools.permutations(plain, 2)
                                                    if free(f"{a}_{b}")]
        if not options:
            out.unchanged.append({"slot": f"param:{old}", "why": "no novel name left in the lexicon"})
            continue
        new = rng.choice(options)
        taken.add(new)
        _rename_param(spec, old, new)
        out.changes.append({"slot": f"param:{old}", "rule": domain, "from": old, "to": new, "options": options})
        out.new_names.append(new)

    if not out.changes:
        raise NoSlot(f"{parent['id']}: no slot can be re-filled")
    spec["id"] = instance_id
    spec["provenance"] = "deterministic"
    return out


def structure(spec: dict[str, Any]) -> dict[str, Any]:
    """The op graph without names, limits or messages: ops (with their rule kinds), edges, parameter and API shapes."""
    index = {o["id"]: i for i, o in enumerate(spec["ops"])}
    pindex = {p["name"]: i for i, p in enumerate(spec["command"]["params"])}
    ops = []
    for o in spec["ops"]:
        pred = o.get("predicate") or {}
        ops.append({"op": o["op"], "param": pindex.get(o.get("param")), "source": o.get("source"),
                    "order": o.get("order"), "policy": o.get("policy"), "count_sources": o.get("count_sources"),
                    "inclusive": o.get("inclusive"), "error_class": o.get("error_class"), "ext": o.get("ext"),
                    "fn": (o.get("fn") or {}).get("kind"), "slot": o.get("slot"),
                    "predicate": {k: pred.get(k) for k in ("kind", "applies_to", "skip_when_default", "min_inclusive",
                                                           "max_inclusive")} | {"sides": sorted({"min", "max"} & set(pred))},
                    "after": [index[a] for a in o.get("after") or []],
                    "on_error": index.get(o.get("on_error"))})
    return {"kind": spec["kind"],
            "api": [{"kind": a["kind"], "owner": a.get("owner"), "value_type": a.get("value_type"),
                     "binds": a.get("binds")} for a in spec["api"]],
            "params": [{"kind": p.get("kind", "option"), "type": p.get("type"), "multiple": p.get("multiple"),
                        "count": p.get("count"), "nargs": p.get("nargs"), "envvar": bool(p.get("envvar")),
                        "keywords": len(p.get("api_args") or {})} for p in spec["command"]["params"]],
            "ops": ops}


def structure_hash(spec: dict[str, Any]) -> str:
    import json

    return sha256_bytes(json.dumps(structure(spec), sort_keys=True).encode())
