"""Spec mutants: wrong solutions made by changing one IR node and compiling the result through the same
bindings. Kinds (Stage 5 §5) plus one grammar kind:

  flip-precedence   swap the two highest sources of a resolve_precedence op
  one-way-conflict  make the conflict relation one-way (all conflict ops bound to one API keyword, since the
                    binding cannot make one declaration symmetric and another not)
  shift-boundary    move one bound by one: flip the inclusivity of a range / length bound or of accumulate's max
  drop-validate     remove one validate op (its consumers take its input instead)
  alter-error-field change one field of a format_error template to another field the failing ops provide
  narrow-sources /  remove a source from / add 'config' to the explicit-source set of a conflict or
  widen-sources     require_together relation
  drop-transform    remove a transform op (Phase 5)
  alter-transform   apply the other string function to the value: lower <-> strip (Phase 5)
  alter-grammar     flip one boolean parameter of a parse grammar (descending, each_once, case_sensitive,
                    strip, strip_items, drop_empty) or replace the key pattern

A mutant is kept only if it compiles (every hole filled) and the original feature's generated tests catch
it (at least one fails); the caller checks the second part in Docker.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any

from repoforge.ir.models import FIELD_LIBRARY, FIELDS_BY_OP, Feature
from repoforge.ir.validation import problems

# Phase 3: the fields each validate predicate kind provides to its format_error (interpreter._validate_one)
PREDICATE_FIELDS = {
    "range": frozenset({"param.opts", "raw.repr", "raw.str", "value.str", "value.compact", "bound", "bound.compact",
                        "limit"}),
    "length": frozenset({"param.opts", "raw.repr", "raw.str", "value.str", "count", "limit", "bound"}),
    "one_of": frozenset({"param.opts", "raw.repr", "raw.str", "value.str", "choices", "choices.repr"}),
    "regex": frozenset({"param.opts", "raw.repr", "raw.str", "value.str"}),
    "suffix": frozenset({"param.opts", "raw.repr", "raw.str", "value.str", "choices", "choices.repr"}),  # v1.9 E6
    "required": frozenset({"param.opts", "envvar"}),
}

ALT_FIELD = {
    "first.opts": "second.opts", "second.opts": "first.opts", "given.opts": "missing.opts",
    "missing.opts": "given.opts", "raw.repr": "raw.str", "raw.str": "raw.repr", "value.compact": "value.str",
    "bound.compact": "bound", "count": "limit", "limit": "count", "param.opts": "count",
}


@dataclass
class Mutant:
    id: str
    kind: str
    node: str
    breaks: str
    feature: Feature


def _feature(data: dict[str, Any]) -> Feature | None:
    try:
        f = Feature.model_validate(data)
    except Exception:  # noqa: BLE001 - an invalid mutant is simply not produced
        return None
    return None if problems(f) else f


def mutants(f: Feature) -> list[Mutant]:
    base = f.model_dump(mode="json")
    out: list[Mutant] = []

    def emit(kind: str, node: str, breaks: str, data: dict[str, Any]) -> None:
        mf = _feature(data)
        if mf is not None:
            out.append(Mutant(id=f"m{len(out) + 1}-{kind}-{node}".replace("_", "-")[:60].rstrip("-"),
                              kind=kind, node=node, breaks=breaks, feature=mf))

    ops = base["ops"]
    for i, o in enumerate(ops):
        if o["op"] == "resolve_precedence" and len(o["order"]) >= 2:
            d = copy.deepcopy(base)
            order = d["ops"][i]["order"]
            order[0], order[1] = order[1], order[0]
            emit("flip-precedence", o["id"], f"Prefers {order[0]} over {order[1]} for {o['param']}", d)

    conflict_idx = [i for i, o in enumerate(ops) if o["op"] == "conflict"]
    if conflict_idx:
        d = copy.deepcopy(base)
        for i in conflict_idx:
            d["ops"][i]["symmetric"] = False
        emit("one-way-conflict", ops[conflict_idx[0]]["id"],
             "Checks a conflict only from the declaring option, so it is missed when the other option is processed "
             "after it", d)

    for i, o in enumerate(ops):
        if o["op"] == "validate" and o["predicate"]["kind"] in ("range", "length"):
            for side in ("min", "max"):
                if o["predicate"].get(side) is not None:
                    d = copy.deepcopy(base)
                    key = f"{side}_inclusive"
                    d["ops"][i]["predicate"][key] = not o["predicate"].get(key, True)
                    emit("shift-boundary", f"{o['id']}-{side}",
                         f"Off by one at the {side} bound of {o['param']} ({o['predicate']['kind']} "
                         f"{side}={o['predicate'][side]} treated as {'exclusive' if o['predicate'].get(key, True) else 'inclusive'})",
                         d)
        if o["op"] == "accumulate" and o.get("max_count") is not None:
            d = copy.deepcopy(base)
            d["ops"][i]["inclusive"] = not o.get("inclusive", True)
            emit("shift-boundary", o["id"], f"Off by one at max_count={o['max_count']} for {o['param']}", d)

    for i, o in enumerate(ops):
        if o["op"] in ("conflict", "require_together"):
            same = [j for j, x in enumerate(ops) if x["op"] == o["op"]]
            if i != same[0]:
                continue  # one binding per relation: change every op of this kind together
            srcs = list(o["explicit_sources"])
            for drop in srcs if len(srcs) > 1 else []:
                d = copy.deepcopy(base)
                for j in same:
                    d["ops"][j]["explicit_sources"] = [s for s in srcs if s != drop]
                emit("narrow-sources", f"{o['id']}-{drop}", f"Does not count values from {drop} as explicit", d)
            if "config" not in srcs:
                d = copy.deepcopy(base)
                for j in same:
                    d["ops"][j]["explicit_sources"] = srcs + ["config"]
                emit("widen-sources", f"{o['id']}-config", "Also counts default-map values as explicit", d)

    for i, o in enumerate(ops):
        if o["op"] == "validate":
            d = copy.deepcopy(base)
            removed = d["ops"].pop(i)
            for x in d["ops"]:
                if removed["id"] in x.get("after", []):
                    x["after"] = [a for a in x["after"] if a != removed["id"]] + list(removed.get("after", []))
            fe = removed.get("on_error")
            if fe and not any(x.get("on_error") == fe for x in d["ops"]):
                d["ops"] = [x for x in d["ops"] if x["id"] != fe]
            emit("drop-validate", o["id"], f"Does not check {o['predicate']['kind']} on {o['param']} at all", d)

    # Phase 5 (P5-D13): transform ops (no spec before Phase 5 has one): drop it, or apply another function
    for i, o in enumerate(ops):
        if o["op"] != "transform":
            continue
        d = copy.deepcopy(base)
        removed = d["ops"].pop(i)
        for x in d["ops"]:
            if removed["id"] in x.get("after", []):
                x["after"] = [a for a in x["after"] if a != removed["id"]] + list(removed.get("after", []))
        emit("drop-transform", o["id"], f"Does not apply {o['fn']['kind']} to {o['param']}", d)
        alt = {"lower": {"kind": "strip"}, "strip": {"kind": "lower"}}.get(o["fn"]["kind"])
        if alt is not None:
            d = copy.deepcopy(base)
            d["ops"][i]["fn"] = alt
            emit("alter-transform", o["id"], f"Applies {alt['kind']} instead of {o['fn']['kind']} to {o['param']}", d)

    for i, o in enumerate(ops):
        if o["op"] != "format_error" or not o.get("fields"):
            continue
        routed = [x for x in ops if x.get("on_error") == o["id"]]
        for alias, key in o["fields"].items():
            alt = ALT_FIELD.get(key)
            if alt is None or alt not in FIELD_LIBRARY:
                continue
            if not all(alt in FIELDS_BY_OP.get(x["op"], frozenset()) for x in routed):
                continue
            # Phase 3: a validate op provides only its predicate kind's fields (a range check has no `count`)
            if not all(alt in PREDICATE_FIELDS.get(x["predicate"]["kind"], frozenset())
                       for x in routed if x["op"] == "validate"):
                continue
            d = copy.deepcopy(base)
            d["ops"][i]["fields"][alias] = alt
            emit("alter-error-field", f"{o['id']}-{alias}", f"Error message uses {alt} instead of {key} for {{{alias}}}", d)

    # Phase 1 kinds: drop a declaration check, drop a help extra, turn env presence activation off
    for i, o in enumerate(ops):
        if o["op"] == "declare_check":
            d = copy.deepcopy(base)
            d["ops"].pop(i)
            emit("drop-declare-check", o["id"], f"Does not reject declarations where {o['template']!r} applies", d)
        elif o["op"] == "help_fragment" and o.get("slot") == "extra":
            d = copy.deepcopy(base)
            d["ops"].pop(i)
            emit("drop-help-fragment", o["id"], f"Help record omits the {o.get('key')} {o.get('attr', '')} item", d)
            d = copy.deepcopy(base)
            d["ops"][i]["template"] = o["template"].replace(": {value}", " {value}").replace("{value}", "({value})", 1) \
                if "{value}" in o["template"] else o["template"] + "!"
            emit("alter-help-template", o["id"], f"Help item worded {d['ops'][i]['template']!r}", d)
        elif o["op"] == "activate" and o.get("env") == "flag_value_if_set":
            d = copy.deepcopy(base)
            d["ops"][i]["env"] = "bool"
            emit("flip-activate-env", o["id"], f"Envvar of {o['param']} read as a boolean word, not by presence", d)
    # Stage 7: when several presence-activated flags share one API keyword, a per-flag flip cannot be told
    # apart in code (one keyword, one rule); the realistic wrong patch ignores the keyword's effect entirely.
    presence = [i for i, o in enumerate(ops) if o["op"] == "activate" and o.get("env") == "flag_value_if_set"]
    if len(presence) >= 2:
        d = copy.deepcopy(base)
        for i in presence:
            d["ops"][i]["env"] = "bool"
        emit("flip-activate-env", "all", "Every flag's envvar read as a boolean word: presence never activates", d)

    # Phase 2 Stage 7: each extension's own mutation operators (IR mutants of its args). An arg the extension
    # declares a library rule (LIBRARY_RULES) is one rule of the library, so it changes on every op of that
    # extension at once (and the mutant is emitted once, for the first op).
    for i, o in enumerate(ops):
        if o["op"] != "extension":
            continue
        from repoforge.ir import extensions

        ext = extensions.get(o["ext"])
        same = [j for j, x in enumerate(ops) if x["op"] == "extension" and x["ext"] == o["ext"]]
        for kind, breaks, new_args in ext.mutations(o):
            changed = {k for k in set(new_args) | set(o["args"]) if new_args.get(k) != o["args"].get(k)}
            shared = changed & set(ext.LIBRARY_RULES)
            if shared and i != same[0]:
                continue
            d = copy.deepcopy(base)
            d["ops"][i]["args"] = new_args
            for j in same if shared else []:
                d["ops"][j]["args"] = {**d["ops"][j]["args"], **{k: new_args.get(k) for k in shared}}
            emit(kind, o["id"], breaks, d)

    for i, o in enumerate(ops):
        if o["op"] != "parse":
            continue
        g = o["grammar"]
        for flag in ("descending", "each_once", "case_sensitive", "strip", "strip_items", "drop_empty"):
            if flag in g:
                d = copy.deepcopy(base)
                d["ops"][i]["grammar"][flag] = not g[flag]
                emit("alter-grammar", f"{o['id']}-{flag}", f"Grammar of {o['param']} with {flag}={not g[flag]}", d)
        if g["kind"] == "value_map":  # v1.9 E5: a name dropped, the numbers shifted, a miss mapped to the first value
            entries = [list(e) for e in g["entries"]]
            if len(entries) > 2:
                d = copy.deepcopy(base)
                d["ops"][i]["grammar"]["entries"] = entries[:-1]
                emit("drop-map-entry", f"{o['id']}-{entries[-1][0]}", f"Does not know the name {entries[-1][0]!r}", d)
            d = copy.deepcopy(base)
            d["ops"][i]["grammar"]["entries"] = [[k, entries[(j + 1) % len(entries)][1]]
                                                 for j, (k, _) in enumerate(entries)]
            emit("shift-map-values", o["id"], f"Maps each name of {o['param']} to the next name's number", d)
            d = copy.deepcopy(base)
            d["ops"][i]["grammar"]["on_miss"] = "first"
            emit("map-miss-to-first", o["id"], f"Maps an unknown name of {o['param']} to the first number", d)
        if g["kind"] == "key_value":
            d = copy.deepcopy(base)
            d["ops"][i]["grammar"]["key_pattern"] = r"[A-Za-z0-9_]+"
            emit("alter-grammar", f"{o['id']}-key-pattern", f"Accepts keys starting with a digit for {o['param']}", d)

    # v1.9 E6 (DESIGN.md §8): suffix. Case-sensitive instead of folded, one suffix dropped, the suffix found
    # anywhere instead of at the end, a value without a dot accepted.
    for i, o in enumerate(ops):
        if o["op"] != "validate" or o["predicate"]["kind"] != "suffix":
            continue
        pr = o["predicate"]
        d = copy.deepcopy(base)
        d["ops"][i]["predicate"]["case_sensitive"] = not pr.get("case_sensitive", False)
        emit("suffix-case", o["id"], f"Compares the extension of {o['param']} "
             + ("case-insensitively" if pr.get("case_sensitive") else "with exact case"), d)
        if len(pr["values"]) > 1:
            d = copy.deepcopy(base)
            d["ops"][i]["predicate"]["values"] = list(pr["values"][:-1])
            emit("drop-suffix", f"{o['id']}-{pr['values'][-1].lstrip('.')}",
                 f"Does not accept the extension {pr['values'][-1]!r}", d)
        d = copy.deepcopy(base)
        d["ops"][i]["predicate"]["anywhere"] = True
        emit("suffix-anywhere", o["id"], f"Accepts {o['param']} when an extension occurs anywhere in it", d)
        d = copy.deepcopy(base)
        d["ops"][i]["predicate"]["dotless_ok"] = True
        emit("suffix-dotless", o["id"], f"Accepts a value of {o['param']} without any dot", d)

    # v1.9 E3 (DESIGN.md §5): default_rule extend. The default after the given values, only the given values (the op
    # removed), or the default extended by itself when nothing was given.
    for i, o in enumerate(ops):
        if o["op"] != "default_rule":
            continue
        d = copy.deepcopy(base)
        d["ops"][i]["position"] = "last"
        emit("default-last", o["id"], f"Puts the default of {o['param']} after the given values", d)
        d = copy.deepcopy(base)
        d["ops"].pop(i)
        emit("default-replaced", o["id"], f"Lets given values of {o['param']} replace the default", d)
        d = copy.deepcopy(base)
        d["ops"][i]["from_default"] = True
        emit("default-twice", o["id"], f"Extends the default of {o['param']} by itself when nothing is given", d)

    # v1.9 E1 (DESIGN.md §3): config_lookup. Each breaks one rule: the key path is not read, the parent section is
    # not read, the two are tried in the other order, the own entry is read first, or the dotted path is one flat
    # key. (A lookup with nothing left is the op removed.)
    for i, o in enumerate(ops):
        if o["op"] != "config_lookup":
            continue
        for part, keyword, what in (("path", "path_keyword", "key path"), ("section", "section_keyword", "section")):
            if not o.get(part):
                continue
            d = copy.deepcopy(base)
            other = "section" if part == "path" else "path"
            if o.get(other):
                d["ops"][i][part] = [] if part == "path" else None
                d["ops"][i][keyword] = None
            else:
                d["ops"].pop(i)
            shown = ".".join(o["path"]) if part == "path" else o["section"]
            emit(f"drop-config-{part}", o["id"],
                 f"Accepts the {what} keyword ({shown!r}) for {o['param']} but never reads the configuration there", d)
        if o.get("path") and o.get("section"):
            d = copy.deepcopy(base)
            d["ops"][i]["order"] = "section-first" if o.get("order", "path-first") == "path-first" else "path-first"
            emit("swap-config-order", o["id"], f"Reads {o['param']}'s parent section and key path in the other order",
                 d)
        d = copy.deepcopy(base)
        d["ops"][i]["own_entry"] = "first"
        emit("own-entry-first", o["id"], f"Reads {o['param']}'s own configuration entry before the lookups", d)
        if len(o.get("path") or ()) > 1:
            d = copy.deepcopy(base)
            d["ops"][i]["split_path"] = False
            emit("flat-config-path", o["id"], f"Reads {o['param']}'s dotted key path as one flat key", d)
    return out


def equivalent(f: Feature, mf: Feature, *, random_rows: int = 500, seed: int = 20261126) -> dict[str, Any]:
    """Phase 1 Stage 2.6: is the mutant observably equal to the original under the interpreter?

    Both features are run on every boundary case derived from either of them, plus ``random_rows`` seeded
    random invocations drawn from the original's alphabet (and as many from the mutant's). If every outcome
    is equal the mutant is ``equivalent``: no test the generator can write tells it apart, so it is dropped
    before compiling. A mutant the interpreter can distinguish is kept even if the tests later miss it.
    """
    from repoforge.ir.interpreter import Interpreter, Unsupported
    from repoforge.synth import cases as derivers
    from repoforge.synth.cases import differential_rows, plain_feature

    a, b = Interpreter(f), Interpreter(mf)
    inv_cases = derivers.deriver("invocation")(f) + derivers.deriver("invocation")(mf)
    invs = [(c.inv, False) for c in inv_cases if not c.plain]
    invs += [(r.inv, False) for r in differential_rows(f, seed=seed, count=random_rows)]
    invs += [(r.inv, False) for r in differential_rows(mf, seed=seed + 1, count=random_rows)]
    # Phase 2 Stage 2.4: guard cases are rendered as tests too (run against the fixture without the new API), so
    # they are compared too, each on the plain feature of the original and of the mutant.
    invs += [(c.inv, True) for c in inv_cases if c.plain]
    pa, pb = None, None
    by_kind = {"invocation": 0, "guard": 0, "declaration": 0, "help": 0}
    compared = 0
    for inv, plain in invs:
        if plain and pa is None:
            pa, pb = Interpreter(plain_feature(f)), Interpreter(plain_feature(mf))
        try:
            oa, ob = (pa.run(inv), pb.run(inv)) if plain else (a.run(inv), b.run(inv))
        except Unsupported:
            continue
        compared += 1
        by_kind["guard" if plain else "invocation"] += 1
        sa = (oa.values, None if oa.error is None else (oa.error.error_class, oa.error.message, oa.error.exit_code),
              oa.exit, oa.prompts)
        sb = (ob.values, None if ob.error is None else (ob.error.error_class, ob.error.message, ob.error.exit_code),
              ob.exit, ob.prompts)
        if sa != sb:
            return {"equivalent": False, "compared": compared, "by_kind": by_kind,
                    "first_difference": {"argv": list(inv.argv), "env": dict(inv.env), "guard": plain}}
    # Phase 1 Stage 7: the declaration phase and the help records are observable too (the generator writes
    # declaration and help tests), so a mutant that only changes them is not equivalent.
    from repoforge.ir.help import HelpContext, help_record
    from repoforge.ir.interpreter import declare
    for c in derivers.deriver("declaration")(f) + derivers.deriver("declaration")(mf):
        da, db = declare(f, c.decls, c.attrs), declare(mf, c.decls, c.attrs)
        compared += 1
        by_kind["declaration"] += 1
        if (da.error_class, da.message) != (db.error_class, db.message):
            return {"equivalent": False, "compared": compared, "by_kind": by_kind,
                    "first_difference": {"declaration": c.attrs}}
    for c in derivers.deriver("help")(f) + derivers.deriver("help")(mf):
        if c.param not in {p.name for p in mf.command.params} | {"__help__"}:  # Phase 2: the implicit help option
            continue
        ctx = HelpContext(show_default=c.show_default, default_map=c.default_map)
        compared += 1
        by_kind["help"] += 1
        if help_record(f, c.param, ctx) != help_record(mf, c.param, ctx):
            return {"equivalent": False, "compared": compared, "by_kind": by_kind,
                    "first_difference": {"help": c.param, "context": c.label}}
    return {"equivalent": True, "compared": compared, "by_kind": by_kind}
