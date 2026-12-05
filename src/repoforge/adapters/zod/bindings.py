"""zod bindings: compile an IR feature's value rules into a new zod API, as TypeScript, by code.

The same IR file that was compiled for another repository is compiled here; nothing in it changes. What is
repository-specific, and lives only in this adapter:

* the **surface** (``SURFACES``): which new zod API carries a spec's rules (a method on the string schema, a method on
  the object schema, or a factory) and its name. Written by hand (provenance ``human-authored``);
* the **outcome mapping**: where the IR's interpreter says "error", zod reports **one** ``ZodError`` issue whose code
  follows the failing operation (``ISSUE_CODE``) and whose message is the IR's message; option strings in a message
  become the field name in single quotes;
* **sources**: a schema has one input. The value zod receives is the one the IR's precedence selects; for the
  together rule, a field is "supplied" when its key is present in the input, and a configured or default value is a
  schema ``.default()``.

The code is emitted from the operations in their topological order, so a mutated spec compiles through the same path
(the wrong solutions). An operation or mutation this generator cannot express raises ``Unsupported``.
"""

from __future__ import annotations

import json
import string
from dataclasses import dataclass
from typing import Any

from repoforge.ir.models import Feature
from repoforge.ir.validation import topo_order

CLASSIC = "packages/zod/src/v4/classic"
SCHEMAS = f"{CLASSIC}/schemas.ts"
EXTERNAL = f"{CLASSIC}/external.ts"


class Unsupported(ValueError):
    """The generator has no code for this operation, field or mutation."""


@dataclass(frozen=True)
class Surface:
    host: str  # string-method | object-method | factory
    name: str
    file: str  # the new module, without extension
    param: str | None = None  # the IR parameter whose rules the API carries (None: cross-parameter)


SURFACES: dict[str, Surface] = {
    "trim-value-min-size-value-regex": Surface("string-method", "sanitize", "sanitize", "token"),
    "together-with": Surface("object-method", "requireTogether", "require-together"),
    "key-value": Surface("factory", "keyValue", "key-value", "define"),
    "duration": Surface("factory", "compactDuration", "compact-duration", "timeout"),
}

ISSUE_CODE = {"parse": "invalid_format", "length.min": "too_small", "length.max": "too_big",
              "range.min": "too_small", "range.max": "too_big", "regex": "invalid_format", "one_of": "invalid_value",
              "require_together": "custom", "conflict": "custom"}

HELPERS = {
    "pyStrip": r"""// whitespace as the specification defines it (the Unicode whitespace set)
const SPACE = "[\\t\\n\\v\\f\\r\\x1c-\\x1f \\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000]";
const EDGES = new RegExp(`^${SPACE}+|${SPACE}+$`, "g");
function pyStrip(text: string): string {
  return text.replace(EDGES, "");
}""",
    "pyRepr": r"""// a string written in quotes, with escapes, as the specification's messages show it
function pyRepr(text: string): string {
  const quote = text.includes("'") && !text.includes('"') ? '"' : "'";
  let out = "";
  for (const ch of text) {
    const code = ch.codePointAt(0) as number;
    if (ch === "\\" || ch === quote) out += `\\${ch}`;
    else if (ch === "\n") out += "\\n";
    else if (ch === "\r") out += "\\r";
    else if (ch === "\t") out += "\\t";
    else if (code < 0x20 || (code >= 0x7f && code <= 0xa0) || code === 0xad) out += `\\x${code.toString(16).padStart(2, "0")}`;
    else out += ch;
  }
  return quote + out + quote;
}""",
}


def _camel(name: str) -> str:
    head, *rest = name.split("_")
    return head + "".join(w[:1].upper() + w[1:] for w in rest)


def _compact_helper(units: tuple[tuple[str, int], ...]) -> str:
    return ("// the number of seconds written compactly, e.g. 90 -> \"1m30s\"\n"
            f"const UNITS: ReadonlyArray<readonly [string, number]> = {json.dumps([list(u) for u in units])};\n"
            "function compact(total: number): string {\n"
            "  let rest = total;\n"
            "  let out = \"\";\n"
            "  for (const [symbol, size] of UNITS) {\n"
            "    const n = Math.floor(rest / size);\n"
            "    if (n > 0) {\n"
            "      out += `${n}${symbol}`;\n"
            "      rest -= n * size;\n"
            "    }\n"
            "  }\n"
            "  return out === \"\" ? `0${(UNITS[UNITS.length - 1] as readonly [string, number])[0]}` : out;\n"
            "}")


def _template(template: str, fields: dict[str, str], values: dict[str, str], used: set[str]) -> str:
    """A TypeScript template literal for an IR message template; ``values`` maps a field key to an expression."""
    out = []
    for literal, name, spec, conversion in string.Formatter().parse(template):
        out.append(literal.replace("\\", "\\\\").replace("`", "\\`").replace("${", "\\${"))
        if name is None:
            continue
        if spec or conversion:
            raise Unsupported(f"format spec in template {template!r}")
        key = fields.get(name)
        if key not in values:
            raise Unsupported(f"no zod rendering for field {key!r}")
        expression = values[key]
        for helper in ("pyRepr", "compact"):
            if expression.startswith(f"{helper}("):
                used.add(helper)
        out.append("${" + expression + "}")
    return "`" + "".join(out) + "`"


@dataclass(frozen=True)
class Option:
    name: str  # the zod option name
    kind: str  # "flag" (switches a transform on) | "min" | "max" | "pattern"
    ts: str


def options_of(f: Feature, surface: Surface) -> tuple[Option, ...]:
    """The new API's options, from the spec's new parameters (their zod names are camelCase) or a new type's
    constructor parameters."""
    out: list[Option] = []
    for a in f.api:
        if a.kind == "new_parameter" and surface.host == "string-method":
            if a.value_type == "bool":
                out.append(Option(_camel(a.name), "flag", "boolean"))
            elif a.binds and a.binds.startswith("length."):
                out.append(Option(_camel(a.name), a.binds.split(".")[1], "number"))
            elif a.value_type == "str":
                out.append(Option(_camel(a.name), "pattern", "string"))
            else:
                raise Unsupported(f"api parameter {a.name}")
        for c in a.ctor:
            kind, attr = c.binds.split(".")
            if kind != "range":
                raise Unsupported(f"constructor parameter {c.name}")
            out.append(Option(_camel(c.name), attr, "number"))
    return tuple(out)


def _param_body(f: Feature, surface: Surface, options: tuple[Option, ...], used: set[str]) -> list[str]:
    """The statements that apply the parameter's rules to ``value``, in the operations' order."""
    by_kind = {o.kind: o for o in options}
    errors = {o.id: o for o in f.ops if o.op == "format_error"}
    multiple = f.param(surface.param).multiple
    lines: list[str] = []
    parsed_units: tuple | None = None

    def fail(op: Any, code: str, extra: str, values: dict[str, str], indent: str) -> list[str]:
        fe = errors.get(op.on_error)
        if fe is None or fe.conditional:
            raise Unsupported(f"operation {op.id} has no plain error message")
        message = _template(fe.template, fe.fields, values, used)
        return [f"{indent}ctx.addIssue({{ code: \"{code}\", {extra}input: raw, message: {message} }});",
                f"{indent}return NEVER;"]

    ordered = [f.op(i) for i in topo_order(f)]
    for op in ordered:
        if getattr(op, "param", None) != surface.param or op.op in ("read_source", "resolve_precedence",
                                                                     "record_state"):
            continue
        if op.op == "parse" and op.grammar.kind == "list_with_separator":
            g = op.grammar
            expr = f"value.split({json.dumps(g.separator)})"
            if g.strip_items:
                used.add("pyStrip")
                expr += ".map(pyStrip)"
            if g.drop_empty:
                expr += ".filter((item: string) => item !== \"\")"
            lines += ["  // one string is a separated list; an array is taken item by item",
                      f"  if (typeof value === \"string\") value = {expr};",
                      "  raw = value;"]
        elif op.op == "transform":
            fn = op.fn.kind
            if fn == "strip":
                used.add("pyStrip")
                apply = "pyStrip"
            elif fn == "lower":
                apply = "((text: string) => text.toLowerCase())"
            else:
                raise Unsupported(f"transform {fn}")
            body = (f"value = value.map({apply});" if multiple else f"value = {apply}(value);")
            flag = by_kind.get("flag")
            lines.append(f"  if (options.{flag.name}) {body}" if flag else f"  {body}")
        elif op.op == "parse" and op.grammar.kind == "key_value":
            g = op.grammar
            used.add("pyRepr")
            if not multiple:
                raise Unsupported("a single pair")
            lines += ["  const pairs: Array<[string, string]> = [];",
                      "  for (const item of value as string[]) {",
                      f"    const text = {'pyStrip(item)' if g.strip else 'item'};",
                      f"    const at = text.indexOf({json.dumps(g.separator)});",
                      f"    const name = at < 0 ? \"\" : text.slice(0, at);",
                      f"    if (at < 0 || !new RegExp({json.dumps('^(?:' + g.key_pattern + ')$')}).test(name)) {{"]
            if g.strip:
                used.add("pyStrip")
            lines += fail(op, ISSUE_CODE["parse"], "format: \"key_value\", ",
                          {"raw.repr": "pyRepr(item)", "raw.str": "item"}, "      ")
            lines += ["    }", f"    pairs.push([name, text.slice(at + {len(g.separator)})]);", "  }",
                      "  value = pairs;"]
        elif op.op == "parse" and op.grammar.kind == "number_with_units":
            g = op.grammar
            if multiple or not g.ascii_digits_only:
                raise Unsupported("number grammar variant")
            parsed_units = g.units
            used.add("pyRepr")
            used.add("parseUnits")
            lines += [f"  const total = parseUnits(value);", "  if (total === undefined) {"]
            lines += fail(op, ISSUE_CODE["parse"], "format: \"duration\", ",
                          {"raw.repr": "pyRepr(raw)", "raw.str": "raw"}, "    ")
            lines += ["  }", "  value = total;"]
        elif op.op == "validate":
            if multiple:
                raise Unsupported("a validation of a repeated value")
            p = op.predicate
            base = {"raw.repr": "pyRepr(raw)", "raw.str": "raw", "value.str": "String(value)"}
            if p.kind == "length":
                if p.applies_to == "items" or p.skip_when_default:
                    raise Unsupported("length variant")
                for side, bad in (("min", "<" if p.min_inclusive else "<="), ("max", ">" if p.max_inclusive else ">=")):
                    bound = getattr(p, side)
                    if bound is None:
                        continue
                    option = by_kind.get(side)
                    limit = f"options.{option.name}" if option else str(bound)
                    guard = f"{limit} !== undefined && " if option else ""
                    lines += ["  {", "    const count = [...value].length; // characters, not code units",
                              f"    if ({guard}count {bad} {limit}) {{"]
                    word = "minimum" if side == "min" else "maximum"
                    lines += fail(op, ISSUE_CODE[f"length.{side}"], f"origin: \"string\", {word}: {limit}, ",
                                  {**base, "count": "count", "limit": limit, "bound": limit}, "      ")
                    lines += ["    }", "  }"]
            elif p.kind == "regex":
                option = by_kind.get("pattern")
                source = f"options.{option.name}" if option else json.dumps(p.pattern)
                guard = f"{source} !== undefined && " if option else ""
                lines.append(f"  if ({guard}!new RegExp(`^(?:${{{source}}})$`).test(value)) {{")
                lines += fail(op, ISSUE_CODE["regex"], "format: \"regex\", ", base, "    ")
                lines.append("  }")
            elif p.kind == "range":
                for side, bad in (("min", "<" if p.min_inclusive else "<="), ("max", ">" if p.max_inclusive else ">=")):
                    bound = getattr(p, side)
                    if bound is None:
                        continue
                    option = by_kind.get(side)
                    limit = f"options.{option.name}" if option else str(bound)
                    guard = f"{limit} !== undefined && " if option else ""
                    lines.append(f"  if ({guard}value {bad} {limit}) {{")
                    word = "minimum" if side == "min" else "maximum"
                    values = {**base, "value.compact": "compact(value)", "bound.compact": f"compact({limit} as number)"}
                    if parsed_units is None:
                        values.update({"bound": limit, "limit": limit})
                    lines += fail(op, ISSUE_CODE[f"range.{side}"], f"origin: \"number\", {word}: {limit} as number, ",
                                  values, "    ")
                    lines.append("  }")
            else:
                raise Unsupported(f"predicate {p.kind}")
        elif op.op != "format_error":
            raise Unsupported(f"operation {op.op}")
    return lines


def _parse_units(f: Feature, surface: Surface) -> str:
    g = next(o.grammar for o in f.ops if o.op == "parse" and o.param == surface.param
             and o.grammar.kind == "number_with_units")
    bare = None if g.bare_number_unit is None else dict(g.units)[g.bare_number_unit]
    symbols = sorted(enumerate(g.units), key=lambda e: -len(e[1][0]))
    lines = [f"const SYMBOLS: ReadonlyArray<readonly [number, string, number]> = "
             f"{json.dumps([[i, u, s] for i, (u, s) in symbols])};",
             "// seconds in a compact duration, or undefined when the text is not one",
             "function parseUnits(input: string): number | undefined {",
             f"  const text = {'pyStrip(input)' if g.strip else 'input'};",
             "  if (text === \"\") return undefined;",
             "  let total = 0;"]
    if bare is not None:
        lines += ["  if (/^[0-9]+$/.test(text)) {", f"    total = Number(text) * {bare};",
                  *([f"    return total > {g.max_total} ? undefined : total;"] if g.max_total is not None
                    else ["    return total;"]), "  }"]
    lines += ["  let last = -1;", "  const seen = new Set<number>();", "  let rest = text;", "  while (rest !== \"\") {",
              "    const digits = /^[0-9]+/.exec(rest)?.[0];",
              "    if (digits === undefined) return undefined;",
              "    const tail = rest.slice(digits.length);",
              "    const found = SYMBOLS.find(([, symbol]) => "
              + ("tail.startsWith(symbol));" if g.case_sensitive else
                 "tail.toLowerCase().startsWith(symbol.toLowerCase()));"),
              "    if (found === undefined) return undefined;", "    const [index, symbol, size] = found;"]
    if g.descending:
        lines.append("    if (index <= last) return undefined;")
    if g.each_once:
        lines.append("    if (seen.has(index)) return undefined;")
    lines += ["    seen.add(index);", "    last = index;", "    total += Number(digits) * size;",
              "    rest = tail.slice(symbol.length);", "  }"]
    lines.append(f"  return total > {g.max_total} ? undefined : total;" if g.max_total is not None
                 else "  return total;")
    lines.append("}")
    return "\n".join(lines)


def _together_body(f: Feature, used: set[str]) -> list[str]:
    ops = [o for o in f.ops if o.op == "require_together"]
    errors = {o.id: o for o in f.ops if o.op == "format_error"}
    if not ops or any(o.op not in ("require_together", "format_error", "read_source", "resolve_precedence")
                      for o in f.ops):
        raise Unsupported("only require-together rules are carried by an object method")
    sources = set(ops[0].explicit_sources)
    if any(set(o.explicit_sources) != sources for o in ops) or not {"cli", "env"} <= sources:
        # a schema cannot tell a command line from an environment value: both are "the key is in the input"
        raise Unsupported("explicit sources other than cli, env and config")
    fe = errors.get(ops[0].on_error)
    if fe is None or any(o.on_error != ops[0].on_error for o in ops):
        raise Unsupported("one shared message is expected")
    count_defaults = "config" in sources
    used.add("pyRepr")
    message = _template(fe.template, fe.fields, {"given.opts": "pyRepr(given[0] as string)",
                                                 "missing.opts": "pyRepr(missing[0] as string)",
                                                 "first.opts": "pyRepr(names[0] as string)"}, used)
    supplied = "record[name] !== undefined"
    if count_defaults:
        supplied = f"({supplied} || schema._zod.def.shape[name]?._zod.def.type === \"default\")"
    return [
        "  const declared = Object.keys(schema._zod.def.shape);",
        "  const position = (name: string) => declared.indexOf(name);",
        "  return preprocess((input, ctx) => {",
        "    if (typeof input !== \"object\" || input === null) return input;",
        "    const record = input as Record<string, unknown>;",
        "    let found: { first: number; second: number; message: string } | undefined;",
        "    for (const group of groups) {",
        "      const names = [...group].sort((a, b) => position(a) - position(b));",
        f"      const given = names.filter((name) => {supplied});",
        "      const missing = names.filter((name) => !given.includes(name));",
        "      if (given.length === 0 || missing.length === 0) continue;",
        "      const pair = [position(given[0] as string), position(missing[0] as string)].sort((a, b) => a - b);",
        "      const [first, second] = pair as [number, number];",
        "      // report the failing group whose two named fields are declared first",
        "      if (!found || first < found.first || (first === found.first && second < found.second)) {",
        f"        found = {{ first, second, message: {message} }};",
        "      }",
        "    }",
        "    if (found) {",
        "      ctx.addIssue({ code: \"custom\", input, message: found.message });",
        "      return NEVER;",
        "    }",
        "    return input;",
        "  }, schema);",
    ]


def module_source(f: Feature, surface: Surface) -> str:
    used: set[str] = set()
    name = surface.name
    cap = name[:1].upper() + name[1:]
    head = ["// Generated by RepoForge from a feature specification. Do not edit."]
    if surface.host == "object-method":
        body = _together_body(f, used)
        imports = ['import { NEVER } from "../core/index.js";', 'import { preprocess } from "./schemas.js";']
        code = [f"/** Each group's fields must be supplied together or not at all. */",
                f"export function {name}Of(schema: any, groups: ReadonlyArray<ReadonlyArray<string>>): any {{",
                *body, "}"]
    else:
        options = options_of(f, surface)
        statements = _param_body(f, surface, options, used)
        interface = [f"export interface {cap}Options {{",
                     *[f"  {o.name}?: {o.ts} | undefined;" for o in options], "}"] if options else []
        multiple = f.param(surface.param).multiple
        kind = "string | string[]" if multiple else "string"
        result = "any"
        signature = (f"export function {name}Rules(input: {kind}, ctx: any"
                     + (f", options: {cap}Options" if options else "") + f"): {result} {{")
        code = [*interface, "", signature, "  let value: any = input;", "  let raw: any = input;", *statements,
                "  return value;", "}"] if interface else [signature, "  let value: any = input;",
                                                           "  let raw: any = input;", *statements, "  return value;", "}"]
        imports = ['import { NEVER } from "../core/index.js";']
        if surface.host == "factory":
            imports.append('import { array, string, union } from "./schemas.js";' if multiple
                           else 'import { string } from "./schemas.js";')
            source = "union([string(), array(string())])" if multiple else "string()"
            arguments = f"options: {cap}Options = {{}}" if options else ""
            call = f"{name}Rules(input, ctx" + (", options" if options else "") + ")"
            code += ["", f"export function {name}({arguments}) {{",
                     f"  return {source}.transform((input, ctx) => {call});", "}"]
    helpers = []
    if "parseUnits" in used:
        if "number_with_units" in {o.grammar.kind for o in f.ops if o.op == "parse"}:
            g = next(o.grammar for o in f.ops if o.op == "parse" and o.grammar.kind == "number_with_units")
            if g.strip:
                used.add("pyStrip")
    for key in ("pyStrip", "pyRepr"):
        if key in used:
            helpers.append(HELPERS[key])
    if "parseUnits" in used:
        helpers.append(_parse_units(f, surface))
    if "compact" in used:
        g = next(o.grammar for o in f.ops if o.op == "parse" and o.grammar.kind == "number_with_units")
        helpers.append(_compact_helper(g.units))
    return "\n".join(head + imports + [""] + [h + "\n" for h in helpers] + code) + "\n"


def _insert_before(source: str, anchor: str, text: str) -> str:
    if source.count(anchor) != 1:
        raise Unsupported(f"insertion point not found exactly once: {anchor.strip()!r}")
    return source.replace(anchor, text + anchor)


def compile_feature(f: Feature, pristine: dict[str, str]) -> dict[str, str]:
    """Repository path -> new content: the generated module and its wiring into the pinned sources."""
    surface = SURFACES.get(f.id)
    if surface is None:
        raise Unsupported(f"no zod surface for {f.id}")
    out = {f"{CLASSIC}/{surface.file}.ts": module_source(f, surface)}
    name, cap = surface.name, surface.name[:1].upper() + surface.name[1:]
    if surface.host == "factory":
        out[EXTERNAL] = _insert_before(pristine[EXTERNAL], 'export * from "./compat.js";\n',
                                       f'export * from "./{surface.file}.js";\n')
        return out
    schemas = pristine[SCHEMAS]
    first_import = "import * as core from \"../core/index.js\";\n"
    if surface.host == "string-method":
        options = options_of(f, surface)
        kind = f"{cap}Options"
        schemas = _insert_before(schemas, first_import, f'import {{ type {kind}, {name}Rules }} from "./{surface.file}.js";\n')
        schemas = _insert_before(schemas, "      slugify() {\n        return this.check(checks.slugify());\n",
                                 f"      {name}(options: {kind} = {{}}) {{\n"
                                 f"        return this.transform((input: string, ctx: any) => {name}Rules(input, ctx"
                                 + (", options" if options else "") + "));\n      },\n")
        # the method table is typed by the _ZodString interface, so the member is declared there
        schemas = _insert_before(schemas, "  slugify(): this;\n",
                                 f"  /** Applies the {name} rules to the string. */\n"
                                 f"  {name}(options?: {kind}): ZodPipe<this, ZodTransform<any, string>>;\n")
    else:
        schemas = _insert_before(schemas, first_import, f'import {{ {name}Of }} from "./{surface.file}.js";\n')
        schemas = _insert_before(schemas, "    keyof() {\n      return _enum(Object.keys(this._zod.def.shape));\n",
                                 f"    {name}(...groups: string[][]) {{\n      return {name}Of(this, groups);\n"
                                 "    },\n")
        anchor = "  keyof(): ZodEnum<util.ToEnum<keyof Shape & string>>;\n"
        schemas = _insert_before(schemas, anchor, "")
        schemas = schemas.replace(anchor, "  /** Each group of fields is supplied together or not at all. */\n"
                                      f"  {name}(...groups: Array<Array<keyof Shape & string>>): ZodPipe<ZodTransform, this>;\n"
                                  + anchor)
    out[SCHEMAS] = schemas
    return out
