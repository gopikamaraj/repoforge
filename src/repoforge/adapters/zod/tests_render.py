"""Render the interpreter's cases as a vitest module, and the task instruction, for the zod surface of a spec.

Every expected outcome comes from the IR interpreter run on the **unchanged** spec. This module only translates it
(the outcome mapping, ``bindings`` module docstring):

* the input is what the spec's precedence selects from the case's sources; a case in which the rule-bearing
  parameter has no value at all has no schema input and is left out (counted in the report);
* an interpreter error becomes ``[code, message]`` of the single issue zod must report;
* guard cases run the same input through the schema **without** the new API and expect it unchanged.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from repoforge.adapters.zod import bindings as B
from repoforge.ir.interpreter import Interpreter, Invocation, Seconds, Unsupported, opts_text, tokenize
from repoforge.ir.models import UNSET, Feature
from repoforge.synth.cases import Case, derive_cases, differential_rows

IMPORT = 'import * as z from "../v4/classic/index.js";'
_ORDER = ("cli", "env", "config", "default")


@dataclass
class ZodCase:
    name: str
    input: Any
    ok: bool
    expected: Any  # the parsed value, or [code, message]
    plain: bool
    public: bool
    options: dict[str, Any]
    defaults: dict[str, Any]  # object surfaces: schema defaults per field
    kind: str


def _slug(text: str) -> str:
    return "".join(ch if ch.isalnum() else "_" for ch in text.lower()).strip("_")[:60]


def _json_value(v: Any) -> Any:
    if isinstance(v, Seconds):
        return v.seconds
    if isinstance(v, (tuple, list)):
        return [_json_value(x) for x in v]
    return v


def _order(f: Feature, name: str) -> list[str]:
    ranked = [o for o in f.ops if o.op == "resolve_precedence" and o.param == name]
    if ranked:
        order = list(ranked[0].order)
    else:
        reads = [o.source for o in f.ops if o.op == "read_source" and o.param == name]
        order = [s for s in _ORDER if s in reads] if reads else list(_ORDER)
    return order if "default" in order else [*order, "default"]


def _supplied(f: Feature, name: str, inv: Invocation, occurrences: dict) -> tuple[str, Any] | None:
    """(source, raw value) that reaches the schema for one parameter, or None when nothing does."""
    p = f.param(name)
    for source in _order(f, name):
        if source == "cli" and occurrences.get(name):
            got = occurrences[name]
            return "cli", (list(got) if p.multiple else got[-1])
        if source == "env" and p.envvar and inv.env.get(p.envvar):
            return "env", inv.env[p.envvar]
        if source == "config" and p.key in inv.config:
            return "config", inv.config[p.key]
        if source == "default":
            v = inv.defaults.get(name, p.default)
            if v == UNSET or v is None or v == () or v == []:
                return None
            return "default", v
    return None


def options_for(f: Feature, surface: B.Surface) -> dict[str, Any]:
    """The option values the fixture declares, under their zod names."""
    if surface.host == "object-method" or surface.param is None:
        return {}
    p = f.param(surface.param)
    out: dict[str, Any] = {}
    for a in f.api:
        if a.kind == "new_parameter" and a.name in p.api_args:
            out[B._camel(a.name)] = p.api_args[a.name]
        for c in a.ctor:
            kind, attr = c.binds.split(".")
            for o in f.ops:
                if o.op == "validate" and o.predicate.kind == kind and getattr(o.predicate, attr) is not None:
                    out[B._camel(c.name)] = getattr(o.predicate, attr)
    return out


def groups_of(f: Feature) -> list[list[str]]:
    return [list(o.params) for o in f.ops if o.op == "require_together"]


def fields_of(f: Feature) -> list[str]:
    return [p.name for p in f.command.params]


def _issue(f: Feature, error: Any) -> list[str]:
    op = f.op(error.op_id)
    if op.op == "validate":
        kind = op.predicate.kind
        if kind in ("length", "range"):
            fields = dict(error.fields)
            side = "min" if op.predicate.min is not None and (op.predicate.max is None or "at least" in error.message
                                                              or "shorter" in error.message) else "max"
            if op.predicate.min is not None and op.predicate.max is not None:
                raise Unsupported("a predicate with both bounds")
            del fields
            kind = f"{kind}.{side}"
        code = B.ISSUE_CODE[kind]
    else:
        code = B.ISSUE_CODE[op.op]
    message = error.message
    for p in sorted(f.command.params, key=lambda p: -len(opts_text(p)) if p.decls else 0):
        if p.decls:
            message = message.replace(opts_text(p), f"'{p.name}'")
    return [code, message]


def translate(f: Feature, case: Case, interp: Interpreter, surface: B.Surface) -> ZodCase | None:
    """One interpreter case on the zod surface, or None when the surface has no input for it."""
    inv = case.inv
    occurrences, _ = tokenize(f, tuple(inv.argv), [])
    outcome = case.outcome
    defaults: dict[str, Any] = {}
    if surface.host == "object-method":
        value: dict[str, Any] = {}
        for name in fields_of(f):
            got = _supplied(f, name, inv, occurrences)
            if got is None:
                continue
            source, raw = got
            if source in ("cli", "env"):
                value[name] = _json_value(raw)
            else:
                defaults[name] = _json_value(raw)
        input_value: Any = value
        if outcome.ok:
            expected: Any = {k: _json_value(v) for k, v in outcome.values.items() if v is not None}
    else:
        got = _supplied(f, surface.param, inv, occurrences)
        if got is None:
            return None
        source, raw = got
        if f.param(surface.param).multiple:
            splits = any(o.op == "parse" and o.grammar.kind == "list_with_separator" for o in f.ops)
            if isinstance(raw, str):
                separated = splits and any(source in o.grammar.sources for o in f.ops
                                           if o.op == "parse" and o.grammar.kind == "list_with_separator")
                if not separated:
                    return None  # a single text for a repeated value: the library's own splitting, not the spec's
                input_value = raw
            else:
                input_value = [str(x) for x in raw]
                if not all(isinstance(x, str) for x in raw):
                    return None
        else:
            if not isinstance(raw, str):
                return None
            input_value = raw
        if outcome.ok:
            expected = _json_value(outcome.values[surface.param])
    if not outcome.ok:
        if outcome.error.param not in (None, surface.param):
            return None
        expected = _issue(f, outcome.error)
    return ZodCase(name="", input=input_value, ok=outcome.ok, expected=expected, plain=case.plain,
                   public=case.public, options=options_for(f, surface), defaults=defaults, kind=case.kind)


# --- boundary inputs: the schema has one input, so many source cases collapse; more are asked of the oracle ---

_BOUNDARY = {
    "string-method": ["", " ", "a", "ab", "abc", "abcd", "abc123", "  abc  ", "\tab\n", "   a   ", "  ", "ABC", "Abc",
                      "abc!", "ab c", " abc!", "a_c", "123", "12", "\u00e9\u00e9\u00e9", "\u00a0abc\u00a0", "abc\u2003",
                      "\U0001f600\U0001f600", "\U0001f600\U0001f600\U0001f600", "it's", "a" * 40],
    "list": ["a=1", " b = 2 ", "a=", "=x", "a", "1a=2", "a b=1", "a==b", "a=1=2", "_x=1", "A1=z", "a-b=1",
             "a=1,b=2", "a=1,,b=2", " a=1 , b=2 ,", ",", " , ", "a=1,bad", "bad,a=1", "it's", "x'\"y", "a=1\n",
             "\u00e9=1", "a\\b", ["a=1", "b=2"], ["a=1,b=2"], [" c=3 "], ["a=1", "bad"], ["bad", "=x"], [""],
             ["ok=1", "no"], ["tab\there"], ["k=v w"]],
    "number": ["30s", "29s", "31s", "30", "29", "3600", "3601", "3600s", "1h", "1h1s", "59m59s", "60m", "61m", "1m30s",
               "  45s  ", "\t2m\n", "90", "0", "0s", "1d", "m", "s", "1x", "30S", "1M", "1h1h", "30s1m", "1m 30s",
               "-30", "+30", "30.5", "1h30", "", " ", "000030s", "\u0663\u0660s", "1hm", "9" * 41 + "s",
               "100000000000d", "it's"],
}


def _variants(f: Feature, surface: B.Surface) -> list[Feature]:
    """The same rules with other option values (the options are the API's parameters), still judged by the
    interpreter: an option left out switches its rule off, and bounds move."""
    options = B.options_of(f, surface) if surface.host != "object-method" else ()
    if not options:
        return []
    api_names = {B._camel(a.name): a.name for a in f.api if a.kind == "new_parameter"}

    def make(drop: set[str], bounds: dict[str, int]) -> Feature | None:
        data = f.model_dump(mode="json", by_alias=True)
        ops = data["ops"]
        for kind in drop:
            gone = [o for o in ops if (kind == "flag" and o["op"] == "transform")
                    or (o["op"] == "validate" and ((kind == "pattern" and o["predicate"]["kind"] == "regex")
                        or (kind in ("min", "max") and o["predicate"].get(kind) is not None)))]
            for g in gone:
                ops.remove(g)
                for o in ops:
                    if g["id"] in o.get("after", []):
                        o["after"] = [a for a in o["after"] if a != g["id"]] + list(g.get("after", []))
                fe = g.get("on_error")
                if fe and not any(o.get("on_error") == fe for o in ops):
                    ops[:] = [o for o in ops if o["id"] != fe]
        for kind, value in bounds.items():
            for o in ops:
                if o["op"] == "validate" and o["predicate"].get(kind) is not None:
                    o["predicate"][kind] = value
        for p in data["command"]["params"]:
            for option in options:
                name = api_names.get(option.name)
                if name in p.get("api_args", {}):
                    if option.kind in drop:
                        p["api_args"].pop(name)
                    elif option.kind in bounds:
                        p["api_args"][name] = bounds[option.kind]
        return Feature.model_validate(data)

    kinds = [o.kind for o in options]
    out = [make({k}, {}) for k in kinds]
    out.append(make(set(kinds), {}))
    if surface.host == "string-method":
        out += [make(set(), {"min": 1}), make(set(), {"min": 5})]
    else:
        out += [make(set(), {"min": 90}), make(set(), {"max": 45}), make({"min"}, {"max": 90})]
    return [v for v in out if v is not None]


def _extra_cases(f: Feature, surface: B.Surface) -> list[tuple[Feature, Case]]:
    if surface.host == "object-method":
        return []
    p = f.param(surface.param)
    grammar = {o.grammar.kind for o in f.ops if o.op == "parse"}
    pool = _BOUNDARY["list" if "key_value" in grammar else "number" if "number_with_units" in grammar
                     else "string-method"]
    out: list[tuple[Feature, Case]] = []
    n = 0
    for variant in [f, *_variants(f, surface)]:
        interp = Interpreter(variant)
        texts = pool if variant is f else pool[::3] + ["  abc  ", "ab", "30s", "1h"][: 4]
        for item in texts:
            if isinstance(item, list):
                inv = Invocation(argv=tuple(x for v in item for x in (p.decls[-1], v)))
            elif p.multiple:
                inv = Invocation(env={p.envvar: item})
            else:
                inv = Invocation(argv=(p.decls[-1], item))
            try:
                outcome = interp.run(inv)
            except Unsupported:
                continue
            n += 1
            out.append((variant, Case(op_id="*", kind="boundary", label=f"input{n}", inv=inv, outcome=outcome,
                                      case_id=f"b{n:03d}")))
    return out


def zod_cases(f: Feature) -> tuple[list[ZodCase], dict[str, int]]:
    surface = B.SURFACES[f.id]
    interp = Interpreter(f)
    out: list[ZodCase] = []
    seen: set[str] = set()
    counts = {"derived": 0, "differential": 0, "boundary": 0, "without_schema_input": 0, "duplicates": 0}
    derived = derive_cases(f)
    rows = differential_rows(f, count=80)
    every = [(f, c) for c in [*derived, *rows]] + _extra_cases(f, surface)
    for feature, case in every:
        if case.outcome is None or case.outcome.exit is not None:
            continue
        got = translate(feature, case, interp, surface)
        if got is None:
            counts["without_schema_input"] += 1
            continue
        key = json.dumps([got.input, got.plain, got.options, got.defaults], sort_keys=True)
        if case.plain:  # a guard: the schema without the new API gives the input back
            got.ok, got.expected = True, ({**got.defaults, **got.input} if surface.host == "object-method"
                                          else got.input)
        if key in seen:
            counts["duplicates"] += 1
            continue
        seen.add(key)
        if case.kind in ("differential", "boundary"):
            got.name = f"{case.kind} {case.case_id}"
            counts[case.kind] += 1
        else:
            got.name = f"{'guard ' if case.plain else ''}{_slug(case.op_id)} {_slug(case.label)} {case.case_id}"
            counts["derived"] += 1
        out.append(got)
    return out, counts


def _schema_lines(f: Feature, surface: B.Surface) -> list[str]:
    if surface.host == "object-method":
        shape = ", ".join(f"{json.dumps(n)}: field(defaults, {json.dumps(n)})" for n in fields_of(f))
        return [
            "function field(defaults: Record<string, string>, name: string) {",
            "  const base = z.string();",
            "  return name in defaults ? base.default(defaults[name] as string) : base.optional();",
            "}",
            "",
            "function build(c: Case): any {",
            f"  const plain: any = z.object({{ {shape.replace('(defaults,', '(c.defaults,')} }});",
            "  if (c.plain) return plain;",
            f"  expect(typeof plain.{surface.name}).toBe(\"function\");",
            f"  return plain.{surface.name}(...{json.dumps(groups_of(f))});",
            "}",
        ]
    multiple = f.param(surface.param).multiple
    plain = "z.union([z.string(), z.array(z.string())])" if multiple else "z.string()"
    if surface.host == "string-method":
        return ["function build(c: Case): any {", "  const plain: any = z.string();", "  if (c.plain) return plain;",
                f"  expect(typeof plain.{surface.name}).toBe(\"function\");",
                f"  return plain.{surface.name}(c.options);", "}"]
    argument = "c.options" if B.options_of(f, surface) else ""
    return ["function build(c: Case): any {", f"  if (c.plain) return {plain};",
            f"  const factory = (z as any)[{json.dumps(surface.name)}];",
            "  expect(typeof factory).toBe(\"function\");", f"  return factory({argument});", "}"]


def render_module(f: Feature) -> str:
    surface = B.SURFACES[f.id]
    cases, _ = zod_cases(f)
    rows = [json.dumps({"name": c.name, "input": c.input, "ok": c.ok, "expected": c.expected, "plain": c.plain,
                        "options": c.options, "defaults": c.defaults}, sort_keys=True, ensure_ascii=True)
            for c in cases]
    lines = [
        f"// Feature tests for {f.id}, generated from its IR by RepoForge (adapter zod).",
        "// Only zod's public API is used. Expected outcomes come from the IR interpreter.",
        'import { expect, test } from "vitest";', IMPORT, "",
        "interface Case {", "  name: string;", "  input: any;", "  ok: boolean;", "  expected: any;",
        "  plain: boolean;", "  options: any;", "  defaults: Record<string, string>;", "}", "",
        "const CASES: Case[] = [", *[f"  {r}," for r in rows], "];", "",
        *_schema_lines(f, surface), "",
        "for (const c of CASES) {",
        "  test(c.name, () => {",
        "    const result = build(c).safeParse(c.input);",
        "    if (c.ok) {",
        "      expect(result.success ? \"success\" : result.error.issues).toEqual(\"success\");",
        "      expect(result.data).toEqual(c.expected);",
        "    } else {",
        "      expect(result.success).toBe(false);",
        "      expect(result.error.issues.map((i: any) => [i.code, i.message])).toEqual([c.expected]);",
        "    }",
        "  });",
        "}",
    ]
    return "\n".join(lines) + "\n"


# --- instruction ---------------------------------------------------------------------------------

def _usage(f: Feature, surface: B.Surface) -> str:
    if surface.host == "object-method":
        shape = ", ".join(f"{n}: z.string().optional()" for n in fields_of(f))
        groups = ", ".join(json.dumps(g) for g in groups_of(f))
        return f"const Settings = z.object({{ {shape} }}).{surface.name}({groups});"
    options = options_for(f, surface)
    literal = "{ " + ", ".join(f"{k}: {json.dumps(v)}" for k, v in options.items()) + " }" if options else ""
    if surface.host == "string-method":
        return f"const Value = z.string().{surface.name}({literal});"
    return f"const Value = z.{surface.name}({literal});"


def _rules(f: Feature, surface: B.Surface) -> list[str]:
    options = {o.kind: o for o in B.options_of(f, surface)} if surface.host != "object-method" else {}
    out: list[str] = []
    multiple = surface.param is not None and f.param(surface.param).multiple

    def when(kind: str) -> str:
        o = options.get(kind)
        return f"When `{o.name}` is given, " if o else ""

    for op in f.ops:
        if surface.param is not None and getattr(op, "param", None) != surface.param:
            continue
        if op.op == "parse" and op.grammar.kind == "list_with_separator":
            g = op.grammar
            out.append(f"The input is a string or an array of strings. A string is split on `{g.separator}`"
                       + (", whitespace around each item is removed" if g.strip_items else "")
                       + (" and empty items are dropped" if g.drop_empty else "")
                       + "; an array is taken item by item, as given.")
        elif op.op == "transform":
            verb = {"strip": "surrounding whitespace is removed before any check",
                    "lower": "the value is lowercased before any check"}[op.fn.kind]
            text = when("flag") + verb + "."
            out.append(text[:1].upper() + text[1:])
        elif op.op == "parse" and op.grammar.kind == "key_value":
            g = op.grammar
            out.append(f"Each item is `NAME{g.separator}VALUE`" + (" (surrounding whitespace removed first)"
                                                                   if g.strip else "")
                       + f", split at the first `{g.separator}`; NAME must fully match `{g.key_pattern}`; VALUE is any "
                         "text, possibly empty. The result is an array of `[NAME, VALUE]` pairs in input order. The "
                         "first invalid item fails.")
        elif op.op == "parse":
            g = op.grammar
            units = ", ".join(f"`{u}` = {s} s" for u, s in g.units)
            out.append("The input is one or more `<digits><unit>` segments with no separators; units: " + units
                       + (", largest first" if g.descending else "") + (", each at most once" if g.each_once else "")
                       + (", case-sensitive" if g.case_sensitive else "")
                       + ("; surrounding whitespace is removed first" if g.strip else "") + "; digits are ASCII."
                       + (f" Digits alone mean `{g.bare_number_unit}`." if g.bare_number_unit else "")
                       + (f" Totals above {g.max_total} seconds are invalid." if g.max_total is not None else "")
                       + " The result is the number of seconds.")
        elif op.op == "validate":
            p = op.predicate
            if p.kind == "length":
                for side, word in (("min", "at least"), ("max", "at most")):
                    if getattr(p, side) is not None:
                        o = options.get(side)
                        what = f"`{o.name}`" if o else str(getattr(p, side))
                        out.append(f"{when(side)}the value must have {word} {what} characters.".replace(
                            ", the", ", the"))
            elif p.kind == "regex":
                o = options.get("pattern")
                what = f"`{o.name}` (a regular expression source)" if o else f"`{p.pattern}`"
                out.append(f"{when('pattern')}the whole value must match {what}.")
            elif p.kind == "range":
                for side, word in (("min", "at least"), ("max", "at most")):
                    if getattr(p, side) is not None:
                        o = options.get(side)
                        what = f"`{o.name}` seconds" if o else f"{getattr(p, side)} seconds"
                        out.append(f"{when(side)}the result must be {word} {what} (inclusive)."
                                   if getattr(p, f"{side}_inclusive") else
                                   f"{when(side)}the result must be {word} {what} (exclusive).")
        elif op.op == "require_together":
            out.append(f"The fields of the group {', '.join(f'`{x}`' for x in op.params)} must be supplied together "
                       "or not at all.")
    if surface.host == "object-method":
        out.append("A field is supplied when its key is present in the input with a value other than `undefined`. A "
                   "value that comes from a schema `.default()` does not count.")
        out.append("When several groups fail, only one failure is reported: the one whose two named fields (the first "
                   "supplied and the first missing field of the group, in the order the object declares them) come "
                   "first in declaration order.")
    elif not multiple:
        out.append("Rules are applied in the order listed; only the first failure is reported.")
    return out


def _errors(f: Feature, surface: B.Surface) -> list[str]:
    words = {"count": "the number of characters in the value", "limit": "the limit that was broken",
             "bound": "the limit that was broken", "raw.repr": "the input as given, in quotes with backslash escapes "
             "(single quotes, or double quotes if it contains a single quote and no double quote)",
             "raw.str": "the input as given", "value.str": "the value",
             "value.compact": "the number of seconds written compactly (for example `1m30s`; zero is `0s`)",
             "bound.compact": "the bound written compactly", "given.opts": "the first supplied field of the group, in "
             "single quotes", "missing.opts": "the first missing field of the group, in single quotes",
             "first.opts": "the first field of the group, in single quotes"}
    out = []
    for fe in (o for o in f.ops if o.op == "format_error"):
        codes = []
        for o in f.ops:
            if getattr(o, "on_error", None) != fe.id or (surface.param and getattr(o, "param", None) != surface.param):
                continue
            if o.op == "validate" and o.predicate.kind in ("length", "range"):
                codes.append(B.ISSUE_CODE[f"{o.predicate.kind}.{'min' if o.predicate.min is not None else 'max'}"])
            elif o.op == "validate":
                codes.append(B.ISSUE_CODE[o.predicate.kind])
            else:
                codes.append(B.ISSUE_CODE[o.op])
        if not codes:
            continue
        fields = "; ".join(f"`{{{alias}}}` is {words[key]}" for alias, key in fe.fields.items())
        out.append(f"- code `{'` / `'.join(sorted(set(codes)))}`, message exactly:\n\n  ```\n  {fe.template}\n  ```"
                   + (f"\n\n  {fields}." if fields else ""))
    return out


def api_signature(f: Feature, surface: B.Surface) -> str:
    if surface.host == "object-method":
        return f"z.object(shape).{surface.name}(...groups: string[][])"
    options = B.options_of(f, surface)
    inner = ("options?: { " + "; ".join(f"{o.name}?: {o.ts}" for o in options) + " }") if options else ""
    return (f"z.string().{surface.name}({inner})" if surface.host == "string-method"
            else f"z.{surface.name}({inner})")


def render_instruction(f: Feature) -> str:
    surface = B.SURFACES[f.id]
    cases, _ = zod_cases(f)
    examples = []
    shown: set[str] = set()
    for c in cases:
        if c.plain or c.defaults or (not c.public and c.kind != "differential"):
            continue
        key = "ok" if c.ok else c.expected[1]
        if key in shown or len(examples) >= 6:
            continue
        shown.add(key)
        text = json.dumps(c.input, ensure_ascii=True)
        if c.ok:
            examples.append(f"- Parsing `{text}` succeeds with `{json.dumps(c.expected, ensure_ascii=True)}`.")
        else:
            examples.append(f"- Parsing `{text}` fails with one issue: code `{c.expected[0]}`, message:\n\n  ```\n  "
                            f"{c.expected[1]}\n  ```")
    return "\n".join([
        f"# Add `{surface.name}` to zod", "",
        "`/app` holds a checkout of zod, the TypeScript schema validation library (a pnpm workspace; the library is in "
        "`packages/zod`), with its dependencies installed.", "",
        "## Goal", "",
        f"Add `{api_signature(f, surface)}` to the classic zod v4 API.", "",
        "```ts", 'import * as z from "zod/v4";', "", _usage(f, surface), "```", "",
        "## Rules", "", *[f"{n}. {r}" for n, r in enumerate(_rules(f, surface), 1)], "",
        "## Errors", "",
        "A failed parse reports exactly one issue with the code and message below.", "", *_errors(f, surface), "",
        "## Examples", "", "These use the example schema above.", "", *examples, "",
        "## Constraints", "",
        "- Keep all existing behaviour and the repository's existing test suite passing.",
        "- Do not add new dependencies.", "",
    ])
