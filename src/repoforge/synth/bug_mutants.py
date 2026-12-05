"""Further spec mutants used only to define bugs: the rules ``repoforge.synth.mutants`` does not alter.

Each mutant changes **one rule on one operation**: an activation rule of a flag, the policy of a shared destination,
the order or naming of the help option, how a prompt shows its default, or one rendering rule of a help fragment. The
value it takes is another legal value of that rule; the baseline value is read from the spec or its era.

These are kept apart from ``mutants()`` so that existing packages, their wrong patches and their certificates are
unchanged.
"""

from __future__ import annotations

import copy
import json
from typing import Any

from repoforge.ir import eras
from repoforge.ir.models import Feature
from repoforge.synth.mutants import Mutant, _feature

ACTIVATE = {"unset_flag_value": eras.UNSET_FLAG_VALUE, "default_true_sentinel": eras.DEFAULT_TRUE_SENTINEL,
            "env": eras.ENV_RULES, "config_true": eras.CONFIG_TRUE, "unset_default": eras.UNSET_DEFAULT}
MERGE_POLICIES = ("last-wins", "first-wins", "explicit-over-default")


def bug_mutants(f: Feature) -> list[Mutant]:
    base = f.model_dump(mode="json", by_alias=True)
    era = eras.baseline(f)
    out: list[Mutant] = []

    def emit(kind: str, node: str, breaks: str, index: int, change: dict[str, Any]) -> None:
        data = copy.deepcopy(base)
        data["ops"][index].update(change)
        mf = _feature(data)
        if mf is not None:
            out.append(Mutant(id=f"b{len(out) + 1}-{kind}-{node}".replace("_", "-")[:60].rstrip("-"), kind=kind,
                              node=node, breaks=breaks, feature=mf))

    for i, o in enumerate(base["ops"]):
        op = o["op"]
        if op == "activate":
            for name, values in ACTIVATE.items():
                current = o.get(name) or getattr(era, name)
                for value in values:
                    if value != current:
                        emit("alter-activation", f"{o['id']}-{name}-{value}",
                             f"Flag {o['param']}: {name} is {value!r} instead of {current!r}", i, {name: value})
        elif op == "merge":
            for policy in MERGE_POLICIES:
                if policy != o.get("policy", "last-wins"):
                    emit("alter-merge-policy", f"{o['id']}-{policy}",
                         f"Shared destination {o['dest']}: policy {policy!r} instead of {o.get('policy')!r}", i,
                         {"policy": policy})
            emit("alter-merge-source", o["id"], f"Shared destination {o['dest']}: by_source is "
                 f"{not o.get('by_source', False)}", i, {"by_source": not o.get("by_source", False)})
        elif op == "help_option":
            current = o.get("eager_order") or era.help_eager_order
            other = "after-eager" if current == "invocation" else "invocation"
            emit("alter-help-order", f"{o['id']}-eager", f"The help option runs {other} instead of {current}", i,
                 {"eager_order": other})
            names = o.get("names_order") or era.help_names_order
            other = "set" if names == "declaration" else "declaration"
            emit("alter-help-names", f"{o['id']}-names", f"Help option names in {other} order instead of {names}", i,
                 {"names_order": other})
        elif op == "prompt":
            current = o.get("show_default") or era.prompt_show_default
            for value in ("always", "bool", "string"):
                if value != current:
                    emit("alter-prompt-default", f"{o['id']}-{value}",
                         f"Prompt of {o['param']}: show_default rule {value!r} instead of {current!r}", i,
                         {"show_default": value})
        elif op == "help_fragment":
            if o.get("slot") == "help":
                emit("alter-help-render", f"{o['id']}-dedent", "Help text is not dedented", i,
                     {"dedent": not o.get("dedent", True)})
                emit("alter-help-render", f"{o['id']}-label",
                     "A different separator between the help text and its label", i,
                     {"label_separator": "  " if o.get("label_separator", " ") == " " else " "})
            if o.get("slot") == "names":
                other = "declaration" if o.get("name_order", "prefix") == "prefix" else "prefix"
                emit("alter-help-render", f"{o['id']}-order", f"Option strings in {other} order", i,
                     {"name_order": other})
            if o.get("key") == "default" and o.get("default_from", "declared") == "default_map":
                emit("alter-help-render", f"{o['id']}-from", "The help default ignores the default map", i,
                     {"default_from": "declared"})
            if o.get("key") == "default":
                order = list(eras.settings_order(f, f.op(o["id"])))
                emit("alter-help-settings", f"{o['id']}-settings",
                     f"show_default settings take precedence in the order {order[::-1]}", i,
                     {"settings_order": order[::-1]})
    return out


def library_rule_mutants(f: Feature) -> list[Mutant]:
    """The same changes made to a rule **wherever the spec states it**.

    A spec states a library rule once per parameter (the precedence of sources, how a prompt shows a default, one help
    item's wording). Code that implements the rule serves every parameter, so a bug in it changes all of them at once:
    that is one rule, altered once. Only mutants that touch two or more operations are returned (a rule stated once is
    already covered by ``mutants`` and ``bug_mutants``).
    """
    base = f.model_dump(mode="json", by_alias=True)
    singles: dict[tuple[str, str], list[tuple[str, str, dict[str, Any] | None]]] = {}
    ops = {o["id"]: o for o in base["ops"]}
    for m in bug_mutants(f):
        after = {o["id"]: o for o in m.feature.model_dump(mode="json", by_alias=True)["ops"]}
        (op_id,) = [i for i in ops if ops[i] != after.get(i)]
        change = {k: v for k, v in after[op_id].items() if ops[op_id].get(k) != v}
        key = (m.kind, f"{ops[op_id]['op']}|{json.dumps(change, sort_keys=True)}")
        singles.setdefault(key, []).append((op_id, m.breaks, change))
    out: list[Mutant] = []

    def emit(kind: str, node: str, breaks: str, data: dict[str, Any]) -> None:
        mf = _feature(data)
        if mf is not None:
            out.append(Mutant(id=f"r{len(out) + 1}-{kind}-{node}".replace("_", "-")[:60].rstrip("-"), kind=kind,
                              node=node, breaks=breaks, feature=mf))

    for (kind, _), group in sorted(singles.items()):
        if len(group) < 2:
            continue
        data = copy.deepcopy(base)
        wanted = {op_id: change for op_id, _, change in group}
        for o in data["ops"]:
            if o["id"] in wanted:
                o.update(wanted[o["id"]])
        emit(kind, f"{group[0][0]}-all", f"{group[0][1]} (the same rule, for every parameter that states it)", data)

    # precedence: one adjacent pair of sources swapped for every parameter that ranks them that way
    for first in range(3):
        hit = [o for o in base["ops"] if o["op"] == "resolve_precedence" and len(o["order"]) > first + 1]
        pairs = {(o["order"][first], o["order"][first + 1]) for o in hit}
        for high, low in sorted(pairs):
            data = copy.deepcopy(base)
            n = 0
            for o in data["ops"]:
                if o["op"] == "resolve_precedence" and o["order"][first:first + 2] == [high, low]:
                    o["order"][first], o["order"][first + 1] = low, high
                    n += 1
            if n >= 2 or (n == 1 and first > 0):
                emit("flip-precedence", f"{high}-{low}-all", f"Prefers {low} over {high} (for every parameter)", data)

    # a predicate, a help item: removed or reworded wherever it appears
    kinds = sorted({o["predicate"]["kind"] for o in base["ops"] if o["op"] == "validate"})
    for pk in kinds:
        gone = [o for o in base["ops"] if o["op"] == "validate" and o["predicate"]["kind"] == pk]
        if len(gone) < 2:
            continue
        data = copy.deepcopy(base)
        for g in gone:
            data["ops"] = [o for o in data["ops"] if o["id"] != g["id"]]
            for o in data["ops"]:
                if g["id"] in o.get("after", []):
                    o["after"] = [a for a in o["after"] if a != g["id"]] + list(g.get("after", []))
        used = {o.get("on_error") for o in data["ops"]}
        data["ops"] = [o for o in data["ops"] if o["op"] != "format_error" or o["id"] in used]
        emit("drop-validate", f"{pk}-all", f"Does not check {pk} at all", data)
    extras: dict[str, list[dict[str, Any]]] = {}
    for o in base["ops"]:
        if o["op"] == "help_fragment" and o.get("slot") == "extra":
            extras.setdefault(f"{o.get('key')}|{o.get('template')}", []).append(o)
    for _, group in sorted(extras.items()):
        if len(group) < 2:
            continue
        ids = {o["id"] for o in group}
        data = copy.deepcopy(base)
        data["ops"] = [o for o in data["ops"] if o["id"] not in ids]
        emit("drop-help-fragment", f"{group[0]['id']}-all", f"Help records omit the {group[0].get('key')} item", data)
        template = group[0].get("template", "{value}")
        reworded = template.replace(": {value}", " {value}").replace("{value}", "({value})", 1) \
            if "{value}" in template else template + "!"
        data = copy.deepcopy(base)
        for o in data["ops"]:
            if o["id"] in ids:
                o["template"] = reworded
        emit("alter-help-template", f"{group[0]['id']}-all", f"Help item worded {reworded!r}", data)
    return out
