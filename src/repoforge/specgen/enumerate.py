"""Composition enumerator (deterministic, no model): grid cell -> well-typed IR specs with their slots listed.

A **shape** is what a feature does, without names or numbers:
- the parameter the new keyword acts on: an option (text, number, repeated text, count) or an argument (one value, or
  variadic);
- the class that gains the keyword: the parameter's own class, or ``Parameter`` for both options and arguments;
- an ordered list of 1-3 **rules** from the catalogue, each a small op graph with typed edges.

Rule kinds:
- validate (range min/max, length min/max of a text or of the items, regex), each with its ``format_error``;
- transform (lower, strip);
- a help item showing the keyword.

The rules chain after the parameter's sources (read_source x4 -> resolve_precedence): a transform feeds the checks
after it, which is where two rules interact.

Every name, number, pattern, error class and message is a **slot**. Its options are listed here, by code:
- names come from a lexicon of the library's own naming patterns (``study.json``), filtered later for novelty;
- limits from small boundary sets;
- error classes from what the library uses;
- messages from the template ids below.

A slot's first option is the heuristic default. The rankers of ``specgen.choose`` pick among the options, and
``fill`` renders a concrete spec dict from a shape and the chosen option ids.

Output is deterministic: shapes and options are sorted, and nothing depends on time or a random state.
"""

from __future__ import annotations

import hashlib
import itertools
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
STUDY = ROOT / "docs" / "evidence" / "step3" / "study.json"
SEED = 20261201


def _pin() -> dict[str, str]:
    """The pin every generated spec targets: the adapter and commit of ``study.json``, and the tag an existing
    contract records for that commit (no repository is named in this module)."""
    import tomllib

    study = json.loads(STUDY.read_text(encoding="utf-8"))
    tag = ""
    for c in sorted(ROOT.glob("contracts/**/contract.toml")):
        repo = tomllib.loads(c.read_text(encoding="utf-8")).get("repo") or {}
        if repo.get("commit") == study["commit"] and repo.get("tag"):
            tag = repo["tag"]
            break
    return {"adapter": study["adapter"], "commit": study["commit"], "tag": tag}


PIN = _pin()
MODULE = json.loads(STUDY.read_text(encoding="utf-8"))["module"]  # the package name the API lives in

# --- the parameter the keyword acts on ---------------------------------------------------------------------------

TARGETS: dict[str, dict[str, Any]] = {
    # id: fixture parameter (without name/decls), the value domain the rules can use, the natural owner
    "opt-text": {"param": {"kind": "option", "type": "str"}, "domain": "text", "owner": "Option", "env": True},
    "opt-int": {"param": {"kind": "option", "type": "int"}, "domain": "number", "owner": "Option", "env": True},
    "opt-multi": {"param": {"kind": "option", "type": "str", "multiple": True}, "domain": "items", "owner": "Option",
                  "env": True},
    "opt-count": {"param": {"kind": "option", "count": True}, "domain": "count", "owner": "Option", "env": False},
    "arg-text": {"param": {"kind": "argument", "type": "str"}, "domain": "text", "owner": "Argument", "env": False},
    "arg-var": {"param": {"kind": "argument", "type": "str", "nargs": -1}, "domain": "items", "owner": "Argument",
                "env": True},
    # Round 2 (SG2-D10): keywords owned by a builtin parameter *type* class, passed to the type's constructor
    "opt-path": {"param": {"kind": "option", "type": "Path"}, "domain": "text", "owner": "Path", "env": True,
                 "type_owner": True},
    "arg-path": {"param": {"kind": "argument", "type": "Path"}, "domain": "text", "owner": "Path", "env": False,
                 "type_owner": True},
    "opt-choice": {"param": {"kind": "option", "type": "Choice"}, "domain": "choice", "owner": "Choice", "env": True,
                   "type_owner": True},
    # Round 2 (SG2-D15): a context setting (a ``context_settings`` key) that transforms the command's text values. The
    # companion is an integer option, so the target is the command's only text parameter and its one transform op
    # is the whole effect of the setting.
    "ctx-text": {"param": {"kind": "option", "type": "str"}, "domain": "text", "owner": "Context", "env": True,
                 "command_owner": True, "companion": {"name": "count", "decls": ["--count"], "type": "int"}},
}
CHOICE_SETS = [["fast", "slow"], ["red", "green", "blue"], ["json", "yaml", "toml"]]  # a Choice target's values
CHOICE_TEMPLATE = ("{value} is not one of {choices}.", {"value": "raw.repr", "choices": "choices.repr"})  # library's

# --- the rules ---------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Rule:
    id: str
    domains: tuple[str, ...]  # the value domains it applies to
    kind: str  # validate | transform | help
    tags: tuple[str, ...]  # contract rule kinds it covers
    area: str
    value_type: str  # the keyword's type
    meaning: str  # plain English, with {kw} and {param}


RULES: dict[str, Rule] = {r.id: r for r in [
    Rule("range-max", ("number", "count"), "validate", ("boundary", "error-format"), "core-parsing", "int",
         "a value above {kw} is rejected"),
    Rule("range-min", ("number", "count"), "validate", ("boundary", "error-format"), "core-parsing", "int",
         "a value below {kw} is rejected"),
    Rule("length-max", ("text", "items"), "validate", ("boundary", "error-format"), "core-parsing", "int",
         "a value longer than {kw} (characters, or items for a repeated parameter) is rejected"),
    Rule("length-min", ("text", "items"), "validate", ("boundary", "error-format"), "core-parsing", "int",
         "a value shorter than {kw} (characters, or items for a repeated parameter) is rejected"),
    Rule("pattern", ("text",), "validate", ("parsing", "error-format"), "core-parsing", "str",
         "a value that does not fully match the regular expression {kw} is rejected"),
    Rule("lower", ("text",), "transform", ("parsing",), "core-parsing", "bool",
         "when {kw} is set, the value is lower-cased before any check"),
    Rule("strip", ("text", "choice"), "transform", ("parsing",), "core-parsing", "bool",
         "when {kw} is set, surrounding whitespace is removed before any check"),
    Rule("clamp-max", ("number",), "transform", ("boundary", "parsing"), "core-parsing", "int",
         "a value above {kw} is lowered to {kw}"),
    Rule("help-show", ("text", "number", "items", "count"), "help", ("output-format",), "help-formatting", "str",
         "the help line shows {kw} as an extra item"),
]}

# rules that cannot be combined in one spec (one of each validate family; one transform)
EXCLUSIVE = [{"lower", "strip", "clamp-max"}, {"range-max"}, {"range-min"}, {"length-max"}, {"length-min"}, {"pattern"},
             {"help-show"}]

# --- slot options (all listed by code) -----------------------------------------------------------------------------

NAME_STEMS: dict[str, list[str]] = {
    # the keyword's name: the library's naming patterns (max_*/min_*, show_*, *_pattern, verbs) x the rule's meaning
    "range-max": ["max_amount", "upper_bound", "max_number", "value_ceiling", "max_level"],
    "range-min": ["min_amount", "lower_bound", "min_number", "value_floor", "min_level"],
    "length-max": ["max_chars", "max_size", "max_entries", "longest", "size_limit"],
    "length-min": ["min_chars", "min_size", "min_entries", "shortest", "size_floor"],
    "pattern": ["match_pattern", "allowed_pattern", "format_pattern", "value_regex", "accept_pattern"],
    "lower": ["fold_case", "case_fold", "lower_value", "normalize_case", "ignore_case_value"],
    "strip": ["trim_value", "trim", "strip_value", "trim_whitespace", "strip_spaces"],
    "clamp-max": ["clamp_to", "cap_value", "ceiling", "clip_max", "saturate_at"],
    "help-show": ["units_label", "value_unit", "unit_hint", "help_unit", "unit_label"],
}
PARAM_NAMES: dict[str, list[str]] = {
    "text": ["label", "code", "region", "token"], "number": ["level", "retries", "port", "depth"],
    "items": ["tag", "item", "path", "file"], "count": ["verbose", "debug", "quiet", "noise"],
    "choice": ["mode", "style", "flavor", "shape"],
}
LIMITS: dict[str, list[int]] = {"clamp-max": [5, 10, 3], "range-max": [3, 5, 10], "range-min": [1, 2, 3], "length-max": [3, 4, 5],
                                "length-min": [2, 3, 4]}
PATTERNS = ["[a-z]+", "[0-9]+", "[a-z0-9]+", "[A-Z]+"]
UNITS = ["seconds", "bytes", "items", "retries"]
ERROR_CLASSES = ["bad_parameter", "usage"]
TEMPLATES: dict[str, list[tuple[str, str, dict[str, str]]]] = {
    # rule -> (template id, template, fields); bad_parameter messages follow the library's "Invalid value for ..." line
    "range-max": [("above-bound", "{value} is above the maximum of {bound}.", {"value": "raw.repr", "bound": "bound"}),
                  ("at-most", "must be at most {bound}, got {value}.", {"bound": "bound", "value": "raw.repr"}),
                  ("opt-at-most", "Option {option} may be at most {bound}.", {"option": "param.opts", "bound": "bound"})],
    "range-min": [("below-bound", "{value} is below the minimum of {bound}.", {"value": "raw.repr", "bound": "bound"}),
                  ("at-least", "must be at least {bound}, got {value}.", {"bound": "bound", "value": "raw.repr"}),
                  ("opt-at-least", "Option {option} must be at least {bound}.",
                   {"option": "param.opts", "bound": "bound"})],
    "length-max": [("too-long", "got {count} characters or items, but at most {limit} are allowed.",
                    {"count": "count", "limit": "limit"}),
                   ("longer-than", "is longer than {limit} (got {count}).", {"limit": "limit", "count": "count"})],
    "length-min": [("too-short", "got {count} characters or items, but at least {limit} are required.",
                    {"count": "count", "limit": "limit"}),
                   ("shorter-than", "is shorter than {limit} (got {count}).", {"limit": "limit", "count": "count"})],
    "pattern": [("no-match", "{value} does not match the required pattern.", {"value": "raw.repr"}),
                ("bad-format", "{value} is not in the expected format.", {"value": "raw.repr"})],
}
HELP_TEMPLATES = [("unit-colon", "unit: {value}"), ("in-unit", "in {value}"), ("unit-eq", "unit={value}")]


@dataclass(frozen=True)
class Shape:
    target: str
    owner: str  # Option | Argument | Parameter
    rules: tuple[str, ...]

    @property
    def id(self) -> str:
        return f"{self.target}/{self.owner}/" + "+".join(self.rules)

    @property
    def tags(self) -> tuple[str, ...]:
        t = {"source-precedence"}
        for r in self.rules:
            t.update(RULES[r].tags)
        return tuple(sorted(t))

    @property
    def area(self) -> str:
        return "help-formatting" if all(RULES[r].kind == "help" for r in self.rules) else "core-parsing"


@dataclass
class Slot:
    id: str
    kind: str  # name | value | template | error_class
    options: list[dict[str, Any]]  # each {"id": ..., "text": ..., "value": ...}


@dataclass
class Candidate:
    shape: Shape
    slots: list[Slot] = field(default_factory=list)


def _valid_order(rules: tuple[str, ...]) -> bool:
    """A transform comes first, a help item last; each exclusive family at most once."""
    kinds = [RULES[r].kind for r in rules]
    if "transform" in kinds and kinds.index("transform") != 0:
        return False
    if "help" in kinds and kinds.index("help") != len(kinds) - 1:
        return False
    for fam in EXCLUSIVE:
        if sum(r in fam for r in rules) > 1:
            return False
    validates = [r for r in rules if RULES[r].kind == "validate"]
    return validates == sorted(validates)  # one canonical order for independent checks


def shapes_for(cell: Any, max_rules: int = 3) -> list[Shape]:
    """Every shape of the cell: feature / new-parameter only (what the IR's new-keyword path compiles)."""
    if cell.task_type != "feature" or cell.api_surface != "new-parameter":
        return []
    out = []
    for tid, t in sorted(TARGETS.items()):
        usable = sorted(r for r, rule in RULES.items() if t["domain"] in rule.domains
                        and not (t.get("type_owner") and rule.kind == "help")  # SG2-D10: no help gate on a type
                        and not (t.get("command_owner") and rule.kind != "transform"))  # SG2-D15: a setting transforms
        owners = [t["owner"]] if t.get("type_owner") or t.get("command_owner") else sorted({t["owner"], "Parameter"})
        for rules in itertools.permutations(usable, cell.rule_count):
            if cell.rule_count > max_rules or not _valid_order(rules):
                continue
            for owner in owners:
                s = Shape(tid, owner, rules)
                if s.area == cell.area and cell.rule_kind in s.tags:
                    out.append(s)
    return sorted(out, key=lambda s: s.id)


def slots_for(shape: Shape) -> list[Slot]:
    t = TARGETS[shape.target]
    slots = [Slot("param_name", "name", [{"id": n, "text": n} for n in PARAM_NAMES[t["domain"]]])]
    if t["domain"] == "choice":
        slots.append(Slot("choices", "value", [{"id": "c" + str(i), "text": ", ".join(c), "value": c}
                                               for i, c in enumerate(CHOICE_SETS)]))
    for i, r in enumerate(shape.rules):
        slots.append(Slot(f"kw{i}", "name", [{"id": n, "text": n} for n in NAME_STEMS[r]]))
        if r in LIMITS:
            slots.append(Slot(f"limit{i}", "value", [{"id": str(v), "text": str(v), "value": v} for v in LIMITS[r]]))
        if r == "pattern":
            slots.append(Slot(f"pattern{i}", "value", [{"id": f"p{k}", "text": p, "value": p}
                                                       for k, p in enumerate(PATTERNS)]))
        if r == "help-show":
            slots.append(Slot(f"unit{i}", "value", [{"id": u, "text": u, "value": u} for u in UNITS]))
            slots.append(Slot(f"help_template{i}", "template",
                              [{"id": tid, "text": tx, "value": tx} for tid, tx in HELP_TEMPLATES]))
        if r in TEMPLATES:
            slots.append(Slot(f"template{i}", "template", [{"id": tid, "text": tx, "value": [tx, fl]}
                                                           for tid, tx, fl in TEMPLATES[r]]))
            slots.append(Slot(f"error_class{i}", "error_class", [{"id": e, "text": e} for e in ERROR_CLASSES]))
    return slots


def enumerate_cell(cell: Any, max_rules: int = 3) -> list[Candidate]:
    return [Candidate(s, slots_for(s)) for s in shapes_for(cell, max_rules)]


# --- rendering a concrete spec ---------------------------------------------------------------------------------------


def slot_options(slot: Slot, chosen: dict[str, str]) -> list[dict[str, Any]]:
    """The options a slot offers once the earlier slots are chosen (FM-D2, the secret-echo policy): a message
    template slot for a secret-named parameter (``chosen['param_name']``) offers no template that renders the value;
    each such template is replaced by its redacted variant (``repoforge.ir.policy.safe_template_options``). Every
    other slot, and every template slot of an ordinary name, is unchanged, so earlier decision logs still replay."""
    if slot.kind == "template" and slot.id.startswith("template"):
        from repoforge.ir import policy

        return policy.safe_template_options(slot.options, chosen.get("param_name", ""))
    return slot.options


def _opt(slot: Slot, choice: str, chosen: dict[str, str] | None = None) -> dict[str, Any]:
    opts = slot.options if chosen is None else slot_options(slot, chosen)
    return next(o for o in opts if o["id"] == choice)


def default_choices(cand: Candidate) -> dict[str, str]:
    out: dict[str, str] = {}
    for s in cand.slots:  # in slot order: a template slot's options depend on the chosen parameter name
        out[s.id] = slot_options(s, out)[0]["id"]
    return out


def describe(shape: Shape, choices: dict[str, str] | None = None) -> str:
    """Plain English, code-rendered: what the feature does (for the shape question)."""
    t = TARGETS[shape.target]
    what = {"opt-text": "a text option", "opt-int": "an integer option", "opt-multi": "a repeatable option",
            "opt-count": "a counting flag (-vvv)", "arg-text": "a positional argument",
            "arg-var": "a variadic positional argument", "opt-path": "an option of the path type",
            "arg-path": "an argument of the path type", "opt-choice": "an option of the choice type",
            "ctx-text": "the text options of a command"}[shape.target]
    owner = {"Option": f"{MODULE}.Option", "Argument": f"{MODULE}.Argument",
             "Parameter": f"{MODULE}.Option and {MODULE}.Argument", "Path": f"{MODULE}.Path",
             "Choice": f"{MODULE}.Choice", "Context": f"{MODULE}.Context (a context_settings key)"}
    parts = []
    for i, r in enumerate(shape.rules):
        kw = (choices or {}).get(f"kw{i}", f"<keyword {i + 1}>")
        parts.append(RULES[r].meaning.format(kw=kw, param="the parameter"))
    return f"New keyword(s) on {owner[shape.owner]} for {what}: " + "; ".join(parts) + "."


def _envvar(name: str) -> str:
    return "APP_" + re.sub(r"[^A-Z0-9]", "_", name.upper())


def _owner_phrase(owner: str) -> str:
    if owner == "Parameter":
        return "options and arguments"
    if owner in ("Option", "Argument"):
        return owner.lower() + "s"
    if owner == "Context":
        return "the context (context_settings)"
    return f"the {owner} type"


def fill(cand: Candidate, choices: dict[str, str]) -> dict[str, Any]:
    """The spec dict for a shape and one option id per slot (deterministic)."""
    shape, t = cand.shape, TARGETS[cand.shape.target]
    by = {s.id: s for s in cand.slots}
    pick = lambda sid: _opt(by[sid], choices[sid], choices)  # noqa: E731
    pname = pick("param_name")["id"]
    p: dict[str, Any] = {"name": pname, **t["param"]}
    if t["domain"] == "choice":
        p["type_args"] = {"choices": list(pick("choices")["value"])}
    if p["kind"] == "option":
        p["decls"] = [f"--{pname.replace('_', '-')}"]
    if t["env"]:
        p["envvar"] = _envvar(pname)
    api, api_args, ops = [], {}, []
    for src in (["cli", "env", "config", "default"] if t["env"] else ["cli", "config", "default"]):
        ops.append({"id": f"{pname}_{src[:3]}", "op": "read_source", "param": pname, "source": src})
    reads = [o["id"] for o in ops]
    order = ["cli", "env", "config", "default"] if t["env"] else ["cli", "config", "default"]
    ops.append({"id": f"{pname}_src", "op": "resolve_precedence", "param": pname, "order": order, "after": reads})
    prev = f"{pname}_src"
    signature_owner = {"Option": f"{MODULE}.Option", "Argument": f"{MODULE}.Argument",
                       "Parameter": f"{MODULE}.Option", "Path": f"{MODULE}.Path",
                       "Choice": f"{MODULE}.Choice", "Context": f"{MODULE}.Context"}[shape.owner]
    help_ops = []
    for i, r in enumerate(shape.rules):
        rule = RULES[r]
        kw = pick(f"kw{i}")["id"]
        if r in LIMITS:
            value: Any = pick(f"limit{i}")["value"]
        elif r == "pattern":
            value = pick(f"pattern{i}")["value"]
        elif r == "help-show":
            value = pick(f"unit{i}")["value"]
        else:
            value = True
        api_args[kw] = value
        item = {"kind": "new_parameter", "owner": shape.owner, "name": kw, "value_type": rule.value_type,
                "signature": f"{signature_owner}(..., {kw}={'False' if rule.value_type == 'bool' else 'None'})",
                "doc": RULES[r].meaning.format(kw=kw, param="the parameter").capitalize() + "."}
        if r in ("length-min", "length-max"):
            item["binds"] = "length." + r.split("-")[1]
        api.append(item)
        oid = f"{pname}_{r.replace('-', '_')}"
        if rule.kind == "transform":
            fn = {"kind": "clamp", "max": value} if r == "clamp-max" else {"kind": r}
            ops.append({"id": oid, "op": "transform", "param": pname, "after": [prev], "fn": fn})
            prev = oid
        elif rule.kind == "validate":
            tx, fields = pick(f"template{i}")["value"]
            ec = pick(f"error_class{i}")["id"]
            if r.startswith("range"):
                side = r.split("-")[1]
                pred = {"kind": "range", side: value, f"{side}_inclusive": True}
            elif r.startswith("length"):
                side = r.split("-")[1]
                pred = {"kind": "length", side: value, f"{side}_inclusive": True,
                        "applies_to": "items" if t["domain"] == "items" else "value", "skip_when_default": False}
            else:
                pred = {"kind": "regex", "pattern": value}
            msg = f"{oid}_msg"
            ops.append({"id": oid, "op": "validate", "param": pname, "after": [prev], "on_error": msg,
                        "predicate": pred})
            ops.append({"id": msg, "op": "format_error", "error_class": ec, "template": tx, "fields": fields})
            prev = oid
        else:  # help item showing the keyword
            p.setdefault("attrs", {})["help"] = f"The {pname.replace('_', ' ')}."
            help_ops = [{"id": "help_names", "op": "help_fragment", "slot": "names"},
                        {"id": "help_text", "op": "help_fragment", "slot": "help"},
                        {"id": f"help_{kw}", "op": "help_fragment", "slot": "extra", "key": "attr", "attr": kw,
                         "template": pick(f"help_template{i}")["value"]}]
    if t["domain"] == "choice":  # the type's own membership check (the library's behaviour, after any transform)
        ops.append({"id": f"{pname}_choice", "op": "validate", "param": pname, "after": [prev],
                    "on_error": f"{pname}_choice_msg", "predicate": {"kind": "one_of", "values": p["type_args"]["choices"]}})
        ops.append({"id": f"{pname}_choice_msg", "op": "format_error", "error_class": "bad_parameter",
                    "template": CHOICE_TEMPLATE[0], "fields": dict(CHOICE_TEMPLATE[1])})
    command_args: dict[str, Any] = {}
    if t.get("command_owner"):
        command_args = api_args  # SG2-D15: the setting is the command's, passed through context_settings
    else:
        p["api_args"] = api_args
    params = [p]
    if not (t["param"]["kind"] == "argument" and t["param"].get("nargs") == -1):
        comp = dict(t.get("companion") or {"name": "name", "decls": ["--name"]})
        cn = comp["name"]
        params.append(comp)
        ops += [{"id": f"{cn}_cli", "op": "read_source", "param": cn, "source": "cli"},
                {"id": f"{cn}_cfg", "op": "read_source", "param": cn, "source": "config"},
                {"id": f"{cn}_def", "op": "read_source", "param": cn, "source": "default"}]
    ops += help_ops
    kws = [a["name"] for a in api]
    sid = "-".join(k.replace("_", "-") for k in kws)
    return {"schema_version": "repoforge-ir/1", "id": sid,
            "kind": "feature", "title": f"{', '.join(kws)}: new keyword{'s' if len(kws) > 1 else ''} for "
                                        f"{_owner_phrase(shape.owner)}",
            "summary": describe(shape, {f"kw{i}": k for i, k in enumerate(kws)}),
            "provenance": "deterministic", "repo": dict(PIN), "api": api,
            "command": {"name": "cli", "params": params, **({"api_args": command_args} if command_args else {})},
            "ops": ops, "unexpressed": []}


def spec_yaml(spec: dict[str, Any], header: str) -> str:
    import yaml

    body = yaml.safe_dump(spec, sort_keys=False, allow_unicode=True, width=120, default_flow_style=None)
    return "".join(f"# {ln}\n" for ln in header.splitlines()) + body


def digest(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()


def all_cells() -> list[Any]:
    from repoforge.generation.planner import RULE_COUNTS, RULE_KINDS, Cell

    areas = sorted(json.loads(STUDY.read_text(encoding="utf-8"))["areas"])
    return [Cell("feature", a, k, "new-parameter", n) for a in areas for k in RULE_KINDS for n in RULE_COUNTS]
