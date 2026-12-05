"""Stage 7: from a gap to an IR shape (LLM-Modulo), and the catalogue gaps.

The model sees the capability (rule and examples) and two code-made lists: the generator's surfaces (where a new
keyword can live) and its catalogue rules (each a small graph of IR ops: a validate with its format_error, or a
transform). It answers with ids only: a surface, an ordered list of 1-3 rule ids (the order is the data edge chain),
and, per example of the capability, a probe: the literal input value, the literal setting of each rule, and whether
the library must accept (with the literal result) or reject. If no surface and rules can express the capability it
answers ``none`` and picks the missing behaviour from a fixed list (a catalogue gap).

Code then checks the probes against the examples (each literal must occur in the example it came from), translates
them into the target's API names by filling the generator's spec (parameter, option string, keyword names), runs
the IR interpreter on each probe, and accepts the mapping only if the interpreter reproduces every probe. Nothing the
model says is taken as correct; the interpreter decides.

Repository knowledge comes from the generator (``specgen.enumerate``), never from this module.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any

from repoforge.world.llm import WorldModel

MISSING = ["validate:multiple-of", "validate:format(email/url/uuid/date)", "validate:prefix-suffix-contains",
           "validate:enum-of-values", "validate:custom-predicate", "transform:upper-case", "transform:custom-function",
           "transform:default-if-empty", "parse:split-on-delimiter", "parse:structured-value", "coerce:type-conversion",
           "cross-param:conditional-required", "cross-param:implies-value", "cross-param:exactly-one-of",
           "collection:unique-items", "collection:item-checks", "default:conditional-or-computed",
           "source:file-or-config", "help:documentation-output", "structure:nested-or-subcommand",
           "error:message-customisation", "other"]

SYSTEM = ("You map a library behaviour onto a code generator's catalogue. Answer with one JSON object that matches "
          "the schema, nothing else. Use only ids from the lists. Copy literal values exactly from the examples.")


@dataclass
class Mapping:
    capability: str
    target: str | None
    rules: list[str]
    probes: list[dict[str, Any]]
    missing: str | None
    accepted: bool = False
    reasons: list[str] = field(default_factory=list)
    results: list[dict[str, Any]] = field(default_factory=list)


def surfaces(E: Any) -> list[dict[str, str]]:
    out = []
    for tid, t in sorted(E.TARGETS.items()):
        from repoforge.specgen.enumerate import Shape  # the generator's own description of a target

        desc = E.describe(Shape(tid, t["owner"], ()), {}).split(":")[0]
        rules = sorted(r for r, rule in E.RULES.items() if t["domain"] in rule.domains
                       and not (t.get("type_owner") and rule.kind == "help")
                       and not (t.get("command_owner") and rule.kind != "transform"))
        out.append({"id": tid, "text": f"{desc} (value domain: {t['domain']}; rules: {', '.join(rules)})",
                    "rules": rules})
    return out


def question(cap: Any, E: Any) -> tuple[str, dict[str, Any]]:
    sl = surfaces(E)
    rules = [{"id": r, "text": E.RULES[r].meaning.format(kw="<setting>", param="the value")} for r in sorted(E.RULES)]
    exs = "\n".join(f"  example {i + 1}: {x.input} -> {x.outcome}" for i, x in enumerate(cap.examples))
    prompt = (f"Behaviour: {cap.name}\n  given {cap.rule.given}; when {cap.rule.when}; then {cap.rule.then}\n{exs}\n\n"
              "Surfaces (where a new keyword can live):\n" + "\n".join(f"  {s['id']}: {s['text']}" for s in sl) +
              "\n\nCatalogue rules (each applies to the value; <setting> is the keyword's value):\n" +
              "\n".join(f"  {r['id']}: {r['text']}" for r in rules) +
              "\n\nChoose the surface and 1-3 rules, in the order they apply, that express this behaviour. Then, for "
              "each example, give a probe: the input value (a literal copied from the example), the setting of each "
              "rule in order (a literal copied from the example, or null for a rule without a setting), and whether "
              "the value is accepted (with the resulting value) or rejected. If the behaviour cannot be expressed, "
              "answer target 'none' and pick the missing behaviour.")
    schema = {"type": "object", "required": ["target", "rules", "probes", "missing"], "additionalProperties": False,
              "properties": {
                  "target": {"type": "string", "enum": [s["id"] for s in sl] + ["none"]},
                  "rules": {"type": "array", "maxItems": 3, "items": {"type": "string", "enum": sorted(E.RULES)}},
                  "probes": {"type": "array", "maxItems": 4, "items": {
                      "type": "object", "required": ["example", "value", "settings", "expect", "result"],
                      "additionalProperties": False, "properties": {
                          "example": {"type": "integer", "minimum": 1, "maximum": len(cap.examples)},
                          "value": {"type": "string", "maxLength": 80},
                          "settings": {"type": "array", "maxItems": 3, "items": {"type": ["string", "null"]}},
                          "expect": {"type": "string", "enum": ["accept", "reject"]},
                          "result": {"type": ["string", "null"]}}}},
                  "missing": {"type": "string", "enum": MISSING + ["-"]}}}
    return prompt, schema


def shape_check(sl_rules: dict[str, list[str]]):  # noqa: ANN201
    def check(d: Any) -> str | None:
        if d["target"] == "none":
            return None if d["missing"] != "-" else "target 'none' needs a missing behaviour"
        if not d["rules"]:
            return "a mapping needs at least one rule"
        bad = [r for r in d["rules"] if r not in sl_rules[d["target"]]]
        if bad:
            return f"rules {bad} do not apply to surface {d['target']}"
        if len(set(d["rules"])) != len(d["rules"]):
            return "a rule is listed twice"
        return None

    return check


def _lit(s: str) -> str:
    """A literal as written in an example: surrounding quotes removed (whitespace inside them kept)."""
    t = s.strip()
    if len(t) >= 2 and t[0] == t[-1] and t[0] in "'\"`":
        return t[1:-1]
    return t


def grounded(cap: Any, probes: list[dict[str, Any]], rules: list[str], E: Any) -> list[str]:
    """Every literal of a probe must occur in the example it names (the translation is code's, the values are the
    examples')."""
    errs = []
    for i, p in enumerate(probes):
        ex = cap.examples[p["example"] - 1]
        if _lit(p["value"]) not in ex.input:
            errs.append(f"probe {i + 1}: value {p['value']!r} is not in example {p['example']}'s input")
        sets = list(p["settings"]) + [None] * (len(rules) - len(p["settings"]))
        for r, s in zip(rules, sets):
            needs = r in E.LIMITS or r == "pattern" or r == "clamp-max"
            if needs and (s is None or _lit(s) not in ex.input):
                errs.append(f"probe {i + 1}: setting {s!r} of {r} is not in example {p['example']}'s input")
        if p["expect"] == "accept" and p["result"] is not None and _lit(p["result"]) not in ex.outcome + ex.input:
            errs.append(f"probe {i + 1}: result {p['result']!r} is not in example {p['example']}'s outcome")
    if not probes:
        errs.append("no probe")
    return errs


def build_spec(E: Any, shape: Any, probe: dict[str, Any]) -> dict[str, Any]:
    """The generator's spec for the shape (default slot choices), with the probe's settings in place of the slot
    values: the translation of an example into the target's API names."""
    cand = E.Candidate(shape, E.slots_for(shape))
    spec = copy.deepcopy(E.fill(cand, E.default_choices(cand)))
    sets = list(probe["settings"]) + [None] * len(shape.rules)
    pname = spec["command"]["params"][0]["name"]
    tp = spec["command"]["params"][0].get("type_args") or {}
    if "choices" in tp and probe["expect"] == "accept" and probe.get("result"):  # the example's value is a choice
        want = _lit(probe["result"])
        if want not in tp["choices"]:
            tp["choices"] = list(tp["choices"]) + [want]
            for o in spec["ops"]:
                if o.get("op") == "validate" and o["predicate"].get("kind") == "one_of":
                    o["predicate"]["values"] = list(tp["choices"])
    for i, r in enumerate(shape.rules):
        s = sets[i]
        if s is None:
            continue
        lit = _lit(s)
        oid = f"{pname}_{r.replace('-', '_')}"
        op = next((o for o in spec["ops"] if o["id"] == oid), None)
        if op is None:
            continue
        if r in E.LIMITS:
            v = int(float(lit))
            if op["op"] == "transform":
                op["fn"]["max"] = v
            else:
                side = r.split("-")[1]
                op["predicate"][side] = v
            for args in (spec["command"].get("api_args"), spec["command"]["params"][0].get("api_args")):
                if args:
                    kw = [a["name"] for a in spec["api"]][i]
                    if kw in args:
                        args[kw] = v
        elif r == "pattern":
            op["predicate"]["pattern"] = lit
            for args in (spec["command"].get("api_args"), spec["command"]["params"][0].get("api_args")):
                if args:
                    kw = [a["name"] for a in spec["api"]][i]
                    if kw in args:
                        args[kw] = lit
    return spec


def run_probe(E: Any, shape: Any, probe: dict[str, Any]) -> dict[str, Any]:
    from repoforge.ir.interpreter import Invocation, Unsupported, run
    from repoforge.ir.models import Feature

    try:
        spec = build_spec(E, shape, probe)
        f = Feature.model_validate(spec)
    except Exception as exc:  # noqa: BLE001 - a probe the spec cannot carry is a failed probe
        return {"ok": False, "why": f"spec: {type(exc).__name__}: {str(exc)[:160]}"}
    p = f.command.params[0]
    val = _lit(probe["value"])
    argv = (p.decls[0], val) if p.kind == "option" else (val,)
    try:
        out = run(f, Invocation(argv=argv))
    except Unsupported as exc:
        return {"ok": False, "why": f"interpreter: unsupported ({str(exc)[:120]})", "argv": list(argv)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "why": f"interpreter: {type(exc).__name__}: {str(exc)[:120]}", "argv": list(argv)}
    got = "accept" if out.ok else "reject"
    res = {"argv": list(argv), "got": got, "value": None if not out.ok else repr(out.values.get(p.name)),
           "error": None if out.ok else out.error.message[:160]}
    if got != probe["expect"]:
        return {**res, "ok": False, "why": f"expected {probe['expect']}, interpreter says {got}"}
    if got == "accept" and probe["result"] is not None:
        want = _lit(probe["result"])
        have = out.values.get(p.name)
        if str(have) != want:
            return {**res, "ok": False, "why": f"expected value {want!r}, interpreter gives {have!r}"}
    return {**res, "ok": True}


def map_capability(m: WorldModel, cap: Any, E: Any, tag: str) -> tuple[Mapping, int]:
    prompt, schema = question(cap, E)
    sl = {s["id"]: s["rules"] for s in surfaces(E)}
    ans = m.ask(stage="s7", purpose=f"map:{tag}:{cap.id}", system=SYSTEM, prompt=prompt, schema=schema,
                check=shape_check(sl), max_tokens=900)
    bad = (ans.tries - 1) if ans.ok else ans.tries
    if not ans.ok:
        return Mapping(cap.id, None, [], [], "other", reasons=["invalid answer: " + "; ".join(ans.reasons)[:200]]), bad
    d = ans.data
    if d["target"] == "none":
        return Mapping(cap.id, None, [], [], d["missing"], reasons=["the model found no surface and rules"]), bad
    rules = list(d["rules"])
    vals = [r for r in rules if E.RULES[r].kind == "validate"]  # independent checks commute: canonical order
    it = iter(sorted(vals))
    rules = [next(it) if E.RULES[r].kind == "validate" else r for r in rules]
    perm = [list(d["rules"]).index(r) for r in rules]
    probes = [{**p, "settings": [(list(p["settings"]) + [None] * len(rules))[i] for i in perm]} for p in d["probes"]]
    mp = Mapping(cap.id, d["target"], rules, probes, None)
    errs = grounded(cap, mp.probes, mp.rules, E)
    if errs:
        mp.reasons = errs
        mp.missing = d["missing"] if d["missing"] != "-" else "other"
        return mp, bad
    t = E.TARGETS[mp.target]
    owners = [t["owner"]] if t.get("type_owner") or t.get("command_owner") else sorted({t["owner"], "Parameter"})
    shape = E.Shape(mp.target, owners[0], tuple(mp.rules))
    if not E._valid_order(shape.rules):
        mp.reasons = [f"rule order {list(shape.rules)} is not one the generator can build"]
        mp.missing = d["missing"] if d["missing"] != "-" else "other"
        return mp, bad
    mp.results = [run_probe(E, shape, p) for p in mp.probes]
    mp.accepted = all(r["ok"] for r in mp.results)
    if not mp.accepted:
        mp.reasons = [r["why"] for r in mp.results if not r["ok"]]
        mp.missing = d["missing"] if d["missing"] != "-" else "other"
    return mp, bad
