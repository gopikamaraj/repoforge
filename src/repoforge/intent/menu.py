"""The rule menu: everything a proposal may choose from, listed by code, and the assembly of a choice into a spec.

A choice is: a fixture target (which kind of parameter, hence which surface gains the keyword), a parameter name, a
type name for a new-type target, and one to three rules with their slot values. Code turns it into the op graph;
``builder.complete`` then inserts what the repository always does. The model never writes a spec.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from repoforge.specgen import enumerate as E

NEW_TYPE = "<new type>"
TARGETS: dict[str, dict[str, Any]] = {
    **{k: dict(v) for k, v in E.TARGETS.items()},
    "type-opt": {"param": {"kind": "option", "type": NEW_TYPE}, "domain": "typed", "owner": "new_type", "env": True},
    "type-arg": {"param": {"kind": "argument", "type": NEW_TYPE}, "domain": "typed", "owner": "new_type", "env": False},
    "type-multi": {"param": {"kind": "option", "type": NEW_TYPE, "multiple": True}, "domain": "typed",
                   "owner": "new_type", "env": True},
    "pair": {"param": {"kind": "option", "type": "str"}, "domain": "group", "owner": "Option", "env": True},
}
TARGET_TEXT = {
    "opt-text": "keyword on Option, applied to a text option", "opt-int": "keyword on Option, integer option",
    "opt-multi": "keyword on Option, repeatable option", "opt-count": "keyword on Option, counting flag (-vvv)",
    "arg-text": "keyword on Argument, one positional value", "arg-var": "keyword on Argument, variadic positional",
    "opt-path": "keyword on the Path type, path option", "arg-path": "keyword on the Path type, path argument",
    "opt-choice": "keyword on the Choice type, choice option", "ctx-text": "context setting, applied to text options",
    "type-opt": "a NEW parameter type, used by an option", "type-arg": "a NEW parameter type, used by an argument",
    "type-multi": "a NEW parameter type, used by a repeatable option",
    "pair": "a rule between two or three options",
}


@dataclass(frozen=True)
class Rule:
    id: str
    meaning: str
    domains: tuple[str, ...]
    slots: tuple[str, ...] = ()  # name | limit | pattern | template | error_class | unit
    names: tuple[str, ...] = ()
    limits: tuple[int, ...] = ()


def _kw(rid: str, domains: tuple[str, ...], meaning: str) -> Rule:
    slots = ["name"]
    if rid in E.LIMITS:
        slots.append("limit")
    if rid == "pattern":
        slots.append("pattern")
    if rid == "help-show":
        slots += ["unit", "template"]
    if rid in E.TEMPLATES:
        slots += ["template", "error_class"]
    return Rule(rid, meaning, domains, tuple(slots), tuple(E.NAME_STEMS.get(rid, ())), tuple(E.LIMITS.get(rid, ())))


RULES: dict[str, Rule] = {r.id: r for r in [
    _kw("range-max", ("number", "count", "typed"), "reject a value above a limit"),
    _kw("range-min", ("number", "count", "typed"), "reject a value below a limit"),
    _kw("length-max", ("text", "items"), "reject a value (or a list of values) longer than a limit"),
    _kw("length-min", ("text", "items"), "reject a value (or a list of values) shorter than a limit"),
    _kw("pattern", ("text", "typed"), "reject a value that does not fully match a pattern"),
    _kw("lower", ("text", "typed"), "lower-case the value before any check"),
    _kw("strip", ("text", "choice", "typed"), "remove surrounding whitespace before any check"),
    _kw("clamp-max", ("number",), "silently lower a too-large value to a limit"),
    _kw("help-show", ("text", "number", "items", "count"), "show an extra item in the help line"),
    Rule("max-uses", "reject more than a number of uses of a repeatable or counting option", ("items", "count"),
         ("name", "limit", "template", "error_class"),
         ("max_repeats", "use_limit", "max_occurrences", "repeat_cap", "max_given"), (2, 3, 5)),
    Rule("env-first", "let the environment variable win over the command line", ("text", "number", "typed"),
         ("name",), ("env_first", "prefer_env", "env_wins", "env_priority", "env_overrides")),
    Rule("report-source", "let the command see which source supplied the value (adds no keyword)",
         ("text", "number", "typed")),
    Rule("units", "parse text with unit suffixes (such as 1h30m) into a number", ("typed",),
         ("template", "unit")),
    Rule("key-value", "parse NAME=VALUE text into a pair", ("typed",), ("template",)),
    Rule("split-env", "split the environment variable's text into several values at a comma", ("typed",),
         ("template",)),
    Rule("one-of", "accept only values from a fixed set", ("typed",), ("template",)),
    Rule("conflicts-with", "options that must not be supplied together", ("group",),
         ("name", "template"), ("excludes", "not_with", "exclusive_of", "incompatible_with", "forbids")),
    Rule("needs-with", "options that must be supplied together or not at all", ("group",),
         ("name", "template"), ("requires", "needs", "depends_on", "paired_with", "goes_with")),
    Rule("group-together", "a command keyword listing groups of options that must be supplied together",
         ("group",), ("name", "template"), ("linked_groups", "joint_groups", "bundled_options", "grouped_options")),
    # v1.9 E1 (docs/v19/DESIGN.md §3): keywords on Option, also on an option of a new type
    Rule("config-key", "read the value from a key path of the configuration file mapping before the option's own "
         "entry", ("text", "number", "typed"), ("name", "key"),
         ("config_key", "config_path", "settings_key", "config_entry", "lookup_key")),
    Rule("config-section", "inherit the value from a parent section of the configuration file mapping",
         ("text", "number", "typed"), ("name", "section"),
         ("config_section", "inherit_section", "parent_section", "shared_section", "base_section")),
    # v1.9 E5 (DESIGN.md §7): a rule of a new type
    Rule("value-map", "map a fixed set of names (such as low, medium, high) to numbers", ("typed",),
         ("template", "table")),
    # v1.9 E3 (DESIGN.md §5): a keyword on Option, for a repeatable option (also of a new type)
    Rule("default-extend", "add values given on the command line, in the environment or in the configuration to "
         "the option's default instead of replacing it", ("items", "typed"), ("name",),
         ("extend_default", "default_first", "accumulate_default", "keep_default", "default_base")),
    # v1.9 E6 (DESIGN.md §8): a rule of a new type
    Rule("extensions", "accept only file names that end with one of a fixed set of extensions", ("typed",),
         ("template", "suffixes")),
]}
#: v1.9: rules whose keyword is on Option even when the target's value type is new (the option, not the type)
OPTION_KEYWORD_RULES = frozenset({"config-key", "config-section", "default-extend"})
V19_RULES = frozenset({"config-key", "config-section", "value-map", "extensions", "default-extend"})
#: v1.9: typed rules with their own combination limits (typed_problems); without them the pre-v1.9 checks apply
TYPED_V19 = frozenset({"value-map", "extensions"})
#: v1.9 E6: the extension sets an extensions rule may state (code lists)
SUFFIX_SETS: dict[str, list[str]] = {"data": [".json", ".yaml"], "text": [".txt", ".md"], "archive": [".zip", ".tar"]}
#: v1.9 E5: the name tables a value-map rule may state (code lists; names lower-case, numbers distinct)
VALUE_MAPS: dict[str, list[list[Any]]] = {"levels": [["low", 1], ["medium", 5], ["high", 10]],
                                          "sizes": [["small", 1], ["large", 3]],
                                          "speeds": [["slow", 1], ["normal", 2], ["fast", 4]]}
#: v1.9 E1: key paths (``{p}`` = the option's own key) and parent sections a configuration rule may state
CONFIG_KEYS: dict[str, tuple[str, ...]] = {"nested": ("settings", "{p}"), "renamed": ("{p}_value",),
                                           "deep": ("app", "settings", "{p}")}
CONFIG_SECTIONS: tuple[str, ...] = ("common", "shared", "base")
TYPE_ONLY = {"units", "key-value", "split-env", "one-of"}
UNIT_SETS = {"duration": [["h", 3600], ["m", 60], ["s", 1]], "bytes": [["g", 1073741824], ["m", 1048576], ["k", 1024],
                                                                      ["b", 1]],
             "count": [["k", 1000], ["u", 1]]}
ONE_OF_SETS = {"c0": ["fast", "slow"], "c1": ["red", "green", "blue"], "c2": ["json", "yaml", "toml"]}
TYPE_NAMES = ("Port", "Slug", "ByteSize", "Percentage", "Hostname", "Identifier", "SemanticVersion", "HexColor",
              "Quantity", "CommaList", "Setting", "Interval", "Ratio", "Label", "Endpoint", "Mapping", "Tag", "Window")
PARAM_NAMES = {"text": ("label", "code", "region"), "number": ("level", "retries", "port"), "items": ("tag", "item"),
               "count": ("verbose", "debug"), "choice": ("mode", "style"), "typed": ("limit", "target", "spec"),
               "group": ("source", "target", "cert")}
TEMPLATES: dict[str, list[tuple[str, str, dict[str, str]]]] = {
    **E.TEMPLATES,
    "max-uses": [("used-too-often", "Option {option} was used {count} times; at most {limit} are allowed.",
                  {"option": "param.opts", "count": "count", "limit": "limit"}),
                 ("too-many-uses", "given {count} times, but at most {limit} are allowed.",
                  {"count": "count", "limit": "limit"})],
    "units": [("bad-amount", "{value} is not a valid amount.", {"value": "raw.repr"})],
    "key-value": [("bad-pair", "{value} is not a valid NAME=VALUE pair.", {"value": "raw.repr"})],
    "split-env": [("bad-list", "{value} is not a valid list.", {"value": "raw.repr"})],
    "one-of": [("not-allowed", "{value} is not an allowed value.", {"value": "raw.repr"})],
    "value-map": [("unknown-name", "{value} is not a known name.", {"value": "raw.repr"})],
    "extensions": [("bad-extension", "{value} does not end with one of {choices}.",
                    {"value": "raw.repr", "choices": "choices"}),
                   ("not-a-file-type", "{value} is not an accepted file type.", {"value": "raw.repr"})],
    "conflicts-with": [("cannot-with", "Option {first} cannot be used together with option {second}.",
                        {"first": "first.opts", "second": "second.opts"}),
                       ("exclusive", "{first} and {second} are mutually exclusive.",
                        {"first": "first.opts", "second": "second.opts"})],
    "needs-with": [("required-with", "Option {missing} is required when option {given} is used.",
                    {"missing": "missing.opts", "given": "given.opts"})],
    "group-together": [("required-with", "Option {missing} is required when option {given} is used.",
                        {"missing": "missing.opts", "given": "given.opts"})],
}


# in a new type a numeric parse yields a number and key-value a pair: text rules cannot follow, ranges need a number
TYPED_EXCLUSIVE = ({"units", "key-value", "one-of"}, {"units", "pattern"}, {"units", "lower"}, {"units", "strip"},
                   {"key-value", "pattern"}, {"key-value", "lower"})
TYPED_REQUIRES = {"range-max": "units", "range-min": "units"}
# v1.9 E5: a value map yields a number, so no text rule may follow it, and a range may follow it as it follows units
TYPED_EXCLUSIVE_V19 = ({"value-map", "units"}, {"value-map", "key-value"}, {"value-map", "one-of"},
                       {"value-map", "pattern"},
                       # v1.9 E6: an extension check is on text, and is the type's only acceptance rule
                       {"extensions", "units"}, {"extensions", "key-value"}, {"extensions", "value-map"},
                       {"extensions", "one-of"}, {"extensions", "pattern"},
                       # v1.9 E3: the environment list is split by a later parse step, after the extension
                       {"default-extend", "split-env"})
TYPED_REQUIRES_ANY = {"range-max": frozenset({"units", "value-map"}), "range-min": frozenset({"units", "value-map"})}


def typed_problems(seen: set[str]) -> list[str]:
    """Typed-rule combinations that cannot be stated (v1.9: with the value-map rule's own exclusions)."""
    out = [" / ".join(sorted(g)) for g in TYPED_EXCLUSIVE + TYPED_EXCLUSIVE_V19 if len(seen & g) > 1]
    out += [f"{r} needs one of {', '.join(sorted(need))}" for r, need in TYPED_REQUIRES_ANY.items()
            if r in seen and not seen & need]
    return out


def extend_default(rules: list[dict[str, Any]], ops: list[dict[str, Any]] | None = None) -> list[str]:
    """v1.9 E3: a declared default (two items) that every other chosen rule accepts."""
    by = {r["rule"]: r for r in rules}
    if "one-of" in by:
        return list(ONE_OF_SETS["c1"][:2])
    if "value-map" in by:
        return [k for k, _ in VALUE_MAPS[by["value-map"].get("table") or "levels"][:2]]
    if "extensions" in by:
        sfx = SUFFIX_SETS[by["extensions"].get("suffixes") or "data"]
        return [f"base{sfx[0]}", f"extra{sfx[-1]}"]
    if "key-value" in by:
        return ["alpha=1", "beta=two"]
    if "length-max" in by:  # within the smallest limit offered
        return ["ab", "cd"]
    units = next((o["grammar"]["units"] for o in ops or [] if o.get("op") == "parse"
                  and o["grammar"].get("kind") == "number_with_units"), None)
    if units:  # the smallest unit of the assembled set (a range may still reject it: gates.default_problems)
        return [f"1{units[-1][0]}", f"2{units[-1][0]}"]
    pattern = (by.get("pattern") or {}).get("pattern")
    return {"[0-9]+": ["1", "2"], "[A-Z]+": ["ALPHA", "BETA"]}.get(pattern, ["alpha", "beta"])


def rules_for(target: str) -> list[str]:
    t = TARGETS[target]
    domain = t["domain"]
    out = [r.id for r in RULES.values() if domain in r.domains]
    if not t["env"]:
        out = [r for r in out if r not in ("env-first", "split-env")]
    if target == "ctx-text":
        out = [r for r in out if r in ("strip", "lower")]
    if t.get("type_owner"):
        out = [r for r in out if r not in ("env-first", "report-source", "help-show", "max-uses")]
        out = [r for r in out if r not in ("length-max", "length-min")] if domain == "choice" else out
    if target != "type-multi":
        out = [r for r in out if r != "split-env"]
    if domain == "items" and target != "opt-multi":
        out = [r for r in out if r != "max-uses"]
    # v1.9 E1: a configuration lookup is for a single-value option (not an argument, not a repeatable option)
    single_option = t["param"].get("kind", "option") == "option" and not t["param"].get("multiple") \
        and not t["param"].get("count")
    if not single_option or target in ("ctx-text", "pair", "opt-path", "opt-choice"):
        out = [r for r in out if r not in ("config-key", "config-section")]
    if target not in ("opt-multi", "type-multi"):  # v1.9 E3: a repeatable option only
        out = [r for r in out if r != "default-extend"]
    return out


def free_names(rule: Rule, novel: Any, extra: tuple[str, ...] = ()) -> list[str]:
    """The names this rule may still use: lexicon stems, then qualified variants, then the world engine's free
    names; only those code finds new."""
    pool = list(rule.names) + [f"{n}_value" for n in rule.names] + [f"{n}_rule" for n in rule.names] + list(extra)
    out = []
    for n in pool:
        if re.fullmatch(r"[a-z][a-z0-9_]{2,30}", n) and n not in out and novel(n):
            out.append(n)
        if len(out) == 4:
            break
    return out


def menu(novel: Any, type_novel: Any, extra: tuple[str, ...] = ()) -> dict[str, Any]:
    """The lists offered, with names already filtered for novelty."""
    names = {r.id: free_names(r, novel, extra) for r in RULES.values() if "name" in r.slots}
    return {"targets": {k: {"text": TARGET_TEXT[k], "rules": [x for x in rules_for(k)
                                                              if "name" not in RULES[x].slots or names[x]],
                            "param_names": list(PARAM_NAMES[v["domain"]])} for k, v in TARGETS.items()},
            "names": names, "type_names": [n for n in TYPE_NAMES if type_novel(n)]}


def choice_problems(choice: dict[str, Any], m: dict[str, Any]) -> list[dict[str, str]]:
    """Choices outside the lists, as machine-readable findings."""
    out = []

    def bad(node: str, expected: Any, found: Any) -> None:
        out.append({"rule": "menu", "node": node, "expected": " | ".join(str(x) for x in expected), "found": str(found)})

    target = choice.get("target")
    if target not in m["targets"]:
        bad("target", m["targets"], target)
        return out
    t = m["targets"][target]
    if choice.get("param_name") not in t["param_names"]:
        bad("param_name", t["param_names"], choice.get("param_name"))
    if TARGETS[target]["domain"] == "typed" and choice.get("type_name") not in m["type_names"]:
        bad("type_name", m["type_names"], choice.get("type_name"))
    rules = choice.get("rules") or []
    if not 1 <= len(rules) <= 3:
        bad("rules", ["1 to 3 rules"], len(rules))
    seen: set[str] = set()
    used: set[str] = set()
    for i, r in enumerate(rules):
        rid = r.get("rule")
        if rid not in t["rules"]:
            bad(f"rules[{i}].rule", t["rules"], rid)
            continue
        if rid in seen:
            bad(f"rules[{i}].rule", ["each rule once"], rid)
        seen.add(rid)
        if "name" in RULES[rid].slots:
            if r.get("name") not in m["names"][rid]:
                bad(f"rules[{i}].name", m["names"][rid], r.get("name"))
            elif r["name"] in used:
                bad(f"rules[{i}].name", ["a different name per rule"], r["name"])
            used.add(r.get("name"))
    if not out and not used and not (TARGETS[target]["domain"] == "typed"):
        bad("rules", ["at least one rule with a keyword name (the feature must add public API)"], sorted(seen))
    if TARGETS[target]["domain"] == "typed" and seen and not seen - {"env-first", "report-source"} \
            - OPTION_KEYWORD_RULES:  # v1.9: Option keywords are not rules of the new type
        bad("rules", ["at least one rule of the new type"], sorted(seen))
    if TARGETS[target]["domain"] == "typed":
        if not seen & (TYPED_V19 | {"default-extend"}):  # the pre-v1.9 checks and wording, unchanged
            for group in TYPED_EXCLUSIVE:
                if len(seen & group) > 1:
                    bad("rules", ["only one of " + " / ".join(sorted(group))], sorted(seen & group))
            for rule, needed in TYPED_REQUIRES.items():
                if rule in seen and needed not in seen:
                    bad("rules", [f"{rule} needs {needed}"], sorted(seen))
        else:
            for why in typed_problems(seen):
                bad("rules", [why], sorted(seen))
    if "env-first" in seen and TARGETS[target]["domain"] == "typed":
        bad("rules", ["env-first is a keyword on Option, not part of a new type"], "env-first")
    return out


def _slot(rule: Rule, r: dict[str, Any], slot: str, filled: list[str]) -> Any:
    """The chosen value, or the first option when the proposal left it out or chose one of another rule."""
    if slot in ("table", "suffixes"):  # v1.9 E5, E6
        value, options = r.get(slot), list(VALUE_MAPS if slot == "table" else SUFFIX_SETS)
        if value not in options:
            filled.append(f"{rule.id}.{slot}={options[0]}")
            value = options[0]
        return value
    if slot == "limit":
        value = int(r["limit"]) if str(r.get("limit", "")).isdigit() else None
        options: list[Any] = list(rule.limits)
    elif slot == "pattern":
        value, options = r.get("pattern"), list(E.PATTERNS)
    elif slot == "unit":
        options = list(UNIT_SETS) if rule.id == "units" else list(E.UNITS)
        value = r.get("unit")
    elif slot == "template":
        pool = E.HELP_TEMPLATES if rule.id == "help-show" else TEMPLATES[rule.id]
        options = [x[0] for x in pool]
        value = r.get("template")
    else:
        value, options = r.get("error_class"), list(E.ERROR_CLASSES)
    if value not in options:
        filled.append(f"{rule.id}.{slot}={options[0]}")
        value = options[0]
    return value


def _template(rule_id: str, tid: str) -> tuple[str, dict[str, str]]:
    t = next(x for x in TEMPLATES[rule_id] if x[0] == tid)
    return t[1], dict(t[2])


def assemble(choice: dict[str, Any], pin: dict[str, str]) -> tuple[dict[str, Any], list[str]]:
    """The spec a (checked) choice states, before ``builder.complete``. Returns (spec, slot defaults filled)."""
    target = choice["target"]
    t = TARGETS[target]
    domain = t["domain"]
    pname = choice["param_name"]
    filled: list[str] = []
    param: dict[str, Any] = {"name": pname, **{k: v for k, v in t["param"].items()}}
    if domain == "choice":
        param["type_args"] = {"choices": ["red", "green", "blue"]}
    if t["env"]:
        param["envvar"] = E._envvar(pname)
    module = E.MODULE
    owner = t["owner"]
    api: list[dict[str, Any]] = []
    api_args: dict[str, Any] = {}
    command_args: dict[str, Any] = {}
    ops: list[dict[str, Any]] = []
    others: list[dict[str, Any]] = []
    prev: list[str] = []
    type_name = choice.get("type_name") if domain == "typed" else None
    if type_name:
        param["type"] = type_name
    help_ops: list[dict[str, Any]] = []
    sentences = []
    order = {"split-env": 0, "units": 1, "key-value": 1, "strip": 2, "lower": 3, "clamp-max": 4, "max-uses": 5,
             "value-map": 5}  # v1.9 E5: after strip / lower, before any range
    rules = sorted(choice["rules"], key=lambda r: order.get(r["rule"], 6))
    typed_value = "int" if any(r["rule"] in ("units", "value-map") for r in rules) else "str"

    def read_cli(name: str) -> None:
        ops.append({"id": f"{name}_cli", "op": "read_source", "param": name, "source": "cli"})

    def keyword(name: str, value_type: str, value: Any, doc: str, binds: str | None = None, who: str = owner) -> None:
        shown = {"Option": f"{module}.Option", "Argument": f"{module}.Argument", "Path": f"{module}.Path",
                 "Choice": f"{module}.Choice", "Context": f"{module}.Context", "Command": f"{module}.Command"}[who]
        empty = "False" if value_type == "bool" else "None"
        item = {"kind": "new_parameter", "owner": who, "name": name, "value_type": value_type,
                "signature": f"{shown}(..., {name}={empty})", "doc": doc}
        if binds:
            item["binds"] = binds
        api.append(item)
        if who == "Command" or t.get("command_owner"):
            command_args[name] = value
        else:
            api_args[name] = value

    if domain == "group":
        names = [pname, f"{pname}_key", f"{pname}_user"][: 3 if any(r["rule"] == "group-together" for r in rules) else 2]
        params = [{"name": n, "kind": "option", "type": "str", "envvar": E._envvar(n),
                   "decls": [f"--{n.replace('_', '-')}"]} for n in names]
        for n in names:
            read_cli(n)
        r = rules[0]
        rid, rule = r["rule"], RULES[r["rule"]]
        kw = r["name"]
        template, fields = _template(rid, _slot(rule, r, "template", filled))
        op = "conflict" if rid == "conflicts-with" else "require_together"
        oid = f"{pname}_{rid.split('-')[0]}"
        ops.append({"id": oid, "op": op, "params": names, "explicit_sources": ["cli", "env"], "on_error": f"{oid}_msg"})
        ops.append({"id": f"{oid}_msg", "op": "format_error", "error_class": "usage", "template": template,
                    "fields": fields})
        if rid == "group-together":
            keyword(kw, "name_groups", [names],
                    "Groups of option names; every option of a group is supplied together or not at all.",
                    "require_together.params", who="Command")
        else:
            verb = "cannot be supplied together with this one" if rid == "conflicts-with" \
                else "must be supplied whenever this one is, and the reverse"
            item_binds = "conflict.params" if rid == "conflicts-with" else "require_together.params"
            keyword(kw, "names", None, f"Names of other options that {verb}.", item_binds)
            api[-1]["info_dict"] = True
            api_args.clear()
            params[0]["api_args"] = {kw: names[1:]}
        sentences.append(rule.meaning)
        spec_params = params + [{"name": "name", "decls": ["--name"]}]
        read_cli("name")
    else:
        read_cli(pname)
        if param.get("kind") == "option":
            param["decls"] = [f"--{pname.replace('_', '-')}"]
        config: dict[str, Any] = {}
        for r in rules:
            rid, rule = r["rule"], RULES[r["rule"]]
            kw = r.get("name") if "name" in rule.slots else None
            oid = f"{pname}_{rid.replace('-', '_')}"
            msg = f"{oid}_msg"
            in_type = domain == "typed"
            doc = f"{rule.meaning.capitalize()}."
            if rid == "default-extend":  # v1.9 E3: emitted after the loop (keyword, default and op)
                sentences.append(rule.meaning)
                continue
            if rid in ("config-key", "config-section"):  # v1.9 E1: one config_lookup op for both keywords
                if rid == "config-key":
                    shape = r.get("key") if r.get("key") in CONFIG_KEYS else next(iter(CONFIG_KEYS))
                    path = [k.replace("{p}", pname) for k in CONFIG_KEYS[shape]]
                    config.update(path=path, path_keyword=kw)
                    keyword(kw, "str", ".".join(path), "A dotted key path into the configuration file mapping; the "
                            "option reads its value there before its own entry.", who="Option")
                else:
                    section = r.get("section") if r.get("section") in CONFIG_SECTIONS else CONFIG_SECTIONS[0]
                    config.update(section=section, section_keyword=kw)
                    keyword(kw, "str", section, "A parent section of the configuration file mapping; the option "
                            "inherits the section's entry for its own name.", who="Option")
                sentences.append(rule.meaning)
                continue
            if rid in ("units", "key-value", "split-env", "one-of", "report-source", "env-first", "value-map",
                       "extensions"):
                if rid == "extensions":  # v1.9 E6
                    suffixes = _slot(rule, r, "suffixes", filled)
                    template, fields = _template(rid, _slot(rule, r, "template", filled))
                    ops.append({"id": oid, "op": "validate", "param": pname, "after": prev[-1:], "on_error": msg,
                                "predicate": {"kind": "suffix", "values": SUFFIX_SETS[suffixes]}})
                elif rid == "value-map":  # v1.9 E5
                    table = _slot(rule, r, "table", filled)
                    template, fields = _template(rid, _slot(rule, r, "template", filled))
                    ops.append({"id": oid, "op": "parse", "param": pname, "after": prev[-1:], "on_error": msg,
                                "grammar": {"kind": "value_map", "entries": VALUE_MAPS[table]}})
                elif rid == "units":
                    unit = _slot(rule, r, "unit", filled)
                    template, fields = _template(rid, _slot(rule, r, "template", filled))
                    ops.append({"id": oid, "op": "parse", "param": pname, "after": prev[-1:], "on_error": msg,
                                "grammar": {"kind": "number_with_units", "units": UNIT_SETS[unit],
                                            "bare_number_unit": UNIT_SETS[unit][-1][0]}})
                elif rid == "key-value":
                    template, fields = _template(rid, _slot(rule, r, "template", filled))
                    ops.append({"id": oid, "op": "parse", "param": pname, "after": prev[-1:], "on_error": msg,
                                "grammar": {"kind": "key_value", "separator": "="}})
                elif rid == "split-env":
                    template, fields = _template(rid, _slot(rule, r, "template", filled))
                    ops.append({"id": oid, "op": "parse", "param": pname, "after": prev[-1:], "on_error": msg,
                                "grammar": {"kind": "list_with_separator", "separator": ",", "sources": ["env"]}})
                elif rid == "one-of":
                    template, fields = _template(rid, _slot(rule, r, "template", filled))
                    ops.append({"id": oid, "op": "validate", "param": pname, "after": prev[-1:], "on_error": msg,
                                "predicate": {"kind": "one_of", "values": ONE_OF_SETS["c1"]}})
                elif rid == "report-source":
                    ops.append({"id": oid, "op": "record_state", "param": pname, "after": prev[-1:]})
                    sentences.append(rule.meaning)
                    continue
                else:  # env-first: a keyword that flips the precedence of this parameter
                    order_now = ["env", "cli", "config", "default"]
                    ops.append({"id": f"{pname}_src", "op": "resolve_precedence", "param": pname, "order": order_now,
                                "after": [f"{pname}_cli"]})
                    keyword(kw, "bool", True, "When set, the environment variable wins over the command line.")
                    sentences.append(rule.meaning)
                    continue
                ops.append({"id": msg, "op": "format_error", "error_class": "bad_parameter", "template": template,
                            "fields": fields})
                prev.append(oid)
                sentences.append(rule.meaning)
                continue
            limit = _slot(rule, r, "limit", filled) if "limit" in rule.slots else None
            value: Any = True
            if limit is not None:
                value = limit
            elif rid == "pattern":
                value = _slot(rule, r, "pattern", filled)
            elif rid == "help-show":
                value = _slot(rule, r, "unit", filled)
            value_type = {"pattern": "str", "help-show": "str", "lower": "bool", "strip": "bool"}.get(rid, "int")
            binds = {"length-min": "length.min", "length-max": "length.max", "max-uses": "accumulate.max_count"}.get(rid)
            if not in_type:
                keyword(kw, value_type, value, doc, binds)
            if rid in ("lower", "strip", "clamp-max"):
                fn = {"kind": "clamp", "max": value} if rid == "clamp-max" else {"kind": rid}
                ops.append({"id": oid, "op": "transform", "param": pname, "after": prev[-1:], "fn": fn})
                prev.append(oid)
            elif rid == "max-uses":
                template, fields = _template(rid, _slot(rule, r, "template", filled))
                ops.append({"id": oid, "op": "accumulate", "param": pname, "after": prev[-1:], "on_error": msg,
                            "policy": "count" if param.get("count") else "append", "max_count": value,
                            "count_sources": ["cli"]})
                ops.append({"id": msg, "op": "format_error", "error_class": _slot(rule, r, "error_class", filled),
                            "template": template, "fields": fields})
                prev.append(oid)
            elif rid == "help-show":
                param.setdefault("attrs", {})["help"] = f"The {pname.replace('_', ' ')}."
                template = next(x for x in E.HELP_TEMPLATES if x[0] == _slot(rule, r, "template", filled))[1]
                help_ops = [{"id": "help_names", "op": "help_fragment", "slot": "names"},
                            {"id": "help_text", "op": "help_fragment", "slot": "help"},
                            {"id": f"help_{kw}"[:40], "op": "help_fragment", "slot": "extra", "key": "attr",
                             "attr": kw, "template": template}]
            else:
                template, fields = _template(rid, _slot(rule, r, "template", filled))
                if rid.startswith("range"):
                    side = rid.split("-")[1]
                    pred: dict[str, Any] = {"kind": "range", side: value, f"{side}_inclusive": True}
                elif rid.startswith("length"):
                    side = rid.split("-")[1]
                    pred = {"kind": "length", side: value, f"{side}_inclusive": True,
                            "applies_to": "items" if domain == "items" else "value"}
                else:
                    pred = {"kind": "regex", "pattern": value}
                ops.append({"id": oid, "op": "validate", "param": pname, "after": prev[-1:], "on_error": msg,
                            "predicate": pred})
                ops.append({"id": msg, "op": "format_error", "error_class": _slot(rule, r, "error_class", filled),
                            "template": template, "fields": fields})
                prev.append(oid)
            sentences.append(rule.meaning)
        if config:
            ops.append({"id": f"{pname}_config", "op": "config_lookup", "param": pname, **config})
        extend = next((r for r in rules if r["rule"] == "default-extend"), None)
        if extend is not None:  # v1.9 E3: the keyword, a declared list default, and the default_rule op
            kw = extend["name"]
            keyword(kw, "bool", True, "When true, values given on the command line, in the environment or in the "
                    "configuration are added after the items of the default instead of replacing them.", who="Option")
            param["default"] = extend_default(rules, ops)
            ops.append({"id": f"{pname}_default_extend", "op": "default_rule", "param": pname, "mode": "extend",
                        "keyword": kw})
        if domain == "choice":
            ops.append({"id": f"{pname}_choice", "op": "validate", "param": pname, "after": prev[-1:],
                        "on_error": f"{pname}_choice_msg",
                        "predicate": {"kind": "one_of", "values": param["type_args"]["choices"]}})
            ops.append({"id": f"{pname}_choice_msg", "op": "format_error", "error_class": "bad_parameter",
                        "template": E.CHOICE_TEMPLATE[0], "fields": dict(E.CHOICE_TEMPLATE[1])})
        if api_args:
            param["api_args"] = api_args
        if type_name:
            api.insert(0, {"kind": "new_type", "owner": module, "name": type_name,
                           "signature": f"{module}.{type_name}()", "metavar": type_name.upper(),
                           "value_type": "int" if typed_value == "int" else type_name.lower(),
                           "doc": f"A new parameter type named {type_name}."})
        spec_params = [param]
        if not (param.get("kind") == "argument" and param.get("nargs") == -1):
            comp = dict(t.get("companion") or {"name": "name", "decls": ["--name"]})
            spec_params.append(comp)
            read_cli(comp["name"])
    ops += help_ops
    for o in ops:
        o["id"] = o["id"][:40]
        if o.get("on_error"):
            o["on_error"] = o["on_error"][:40]
    new = [a["name"] for a in api]
    ident = "-".join(x.replace("_", "-").lower() for x in new)[:60].strip("-") or "feature"
    scenario_free = "; ".join(sentences) or "a new parameter type"
    type_rules = "; ".join(x for x in sentences if x not in (RULES["config-key"].meaning,
                                                             RULES["config-section"].meaning)) or scenario_free
    for a in api:
        if a["kind"] == "new_type":  # v1.9: an Option keyword (configuration) is not the type's behaviour
            a["doc"] = f"A parameter type that does the following: {type_rules}."
    spec = {"schema_version": "repoforge-ir/1", "id": ident, "kind": "feature",
            "title": f"{', '.join(new)}: new {'parameter type' if type_name else 'keyword'}",
            "summary": f"New API {', '.join(new)} ({TARGET_TEXT[target]}): {scenario_free}.",
            "provenance": "search", "repo": dict(pin), "api": api,
            "command": {"name": "cli", "params": spec_params,
                        **({"api_args": command_args} if command_args else {})},
            "ops": ops, "unexpressed": []}
    return spec, filled
