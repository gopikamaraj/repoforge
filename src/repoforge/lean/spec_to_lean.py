"""Spec -> Lean: the deterministic translation behind the Lean certificates (no model).

For one task (an IR spec) it writes ``lean/RepoForgeIR/Tasks/<Module>.lean`` holding:

* the spec term (and the plain fixture the guard tests run against);
* one **case certificate** per derived test case: ``eval spec <input> = <expected>``, where ``<expected>`` is the
  Python interpreter's outcome translated to Lean, so a certificate that fails to check is a real disagreement
  between the two interpreters;
* one **mutant certificate** per shipped wrong solution (spec mutant): the mutant's spec term and
  ``(eval mutant w).observe ≠ (eval spec w).observe`` on a case ``w`` that the test evidence shows killed it;
* **bounded equivalence** certificates for mutants the pipeline drops as equivalent, over the cases the deriver
  produces (labelled bounded everywhere);
* **reachability** certificates: for each rule-bearing node, a case where dropping the node changes what a test
  observes.

Whatever the Lean model does not cover is reported as *unmodelled* with a reason and left out of the certified set;
nothing is silently skipped. The module has no repository-specific knowledge (it reads the spec, the contract and
the generated test module).
"""

from __future__ import annotations

import ast
import copy
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from repoforge.ir.help import HelpContext, help_record
from repoforge.ir.interpreter import Interpreter, Invocation, Outcome, Unsupported, declare, opts_text
from repoforge.ir.models import UNSET, Feature
from repoforge.ir.validation import problems
from repoforge.lean import testcases as TC
from repoforge.synth.cases import plain_feature
from repoforge.synth.mutants import Mutant, equivalent, mutants as spec_mutants

TACTIC = "decide +kernel"


class Unmodelled(Exception):
    """A spec element or a case outside the Lean model."""


# ------------------------------------------------------------------------------------------------- Lean literals


def lean_str(s: str) -> str:
    out = []
    for c in s:
        o = ord(c)
        if c == '"':
            out.append('\\"')
        elif c == "\\":
            out.append("\\\\")
        elif c == "\n":
            out.append("\\n")
        elif c == "\t":
            out.append("\\t")
        elif o < 32 or o == 127:
            out.append(f"\\x{o:02x}")
        elif o > 0xFFFF:
            raise Unmodelled(f"code point above U+FFFF in {s!r}")
        elif o > 126:
            out.append(f"\\u{o:04x}")
        else:
            out.append(c)
    return '"' + "".join(out) + '"'


def txt(s: str) -> str:
    return "t!" + lean_str(s)


def lst(items: list[str]) -> str:
    return "[" + ", ".join(items) + "]"


def opt(v: str | None) -> str:
    return "none" if v is None else f"(some {v})"


def bool_(b: bool) -> str:
    return "true" if b else "false"


SOURCE = {"cli": ".cli", "env": ".env", "config": ".config", "default": ".dflt"}


def scalar(v: Any) -> str:
    if v is None:
        return ".none"
    if isinstance(v, bool):
        return f"(.bool {bool_(v)})"
    if isinstance(v, int):
        return f"(.int ({v}))"
    if isinstance(v, str):
        return f"(.str {txt(v)})"
    if isinstance(v, (tuple, list)) and len(v) == 2 and all(isinstance(x, str) for x in v):
        return f"(.kv {txt(v[0])} {txt(v[1])})"
    raise Unmodelled(f"value {v!r} ({type(v).__name__}) is outside the value domain")


def val(v: Any, multiple: bool, pair_valued: bool = False) -> str:
    """A Python value as a Lean `Val`; `pair_valued`: a tuple of two texts is one key=value pair."""
    if multiple:
        if not isinstance(v, (tuple, list)):
            if v is None:
                return "(.one .none)"
            raise Unmodelled(f"multiple value {v!r} is not a list")
        return f"(.many {lst([scalar(x) for x in v])})"
    if isinstance(v, (tuple, list)) and not (pair_valued and len(v) == 2):
        return f"(.many {lst([scalar(x) for x in v])})"
    return f"(.one {scalar(v)})"


# ------------------------------------------------------------------------------------------------- the spec term

KNOWN_ATTRS = {"help", "show_default", "show_envvar", "metavar"}
FIELDS = {"param.opts": ".paramOpts", "first.opts": ".firstOpts", "second.opts": ".secondOpts",
          "given.opts": ".givenOpts", "missing.opts": ".missingOpts", "raw.repr": ".rawRepr", "raw.str": ".rawStr",
          "value.str": ".valueStr", "count": ".count", "limit": ".limit", "bound": ".bound",
          "choices": ".choices", "choices.repr": ".choicesRepr", "envvar": ".envvar"}
KEY_PATTERNS = {r"[A-Za-z_][A-Za-z0-9_]*": "{ first := [(65, 90), (97, 122), (95, 95)], "
                                          "rest := [(65, 90), (97, 122), (48, 57), (95, 95)] }",
                r"[A-Za-z0-9_]+": "{ first := [(65, 90), (97, 122), (48, 57), (95, 95)], "
                                  "rest := [(65, 90), (97, 122), (48, 57), (95, 95)] }"}


def _class_ranges(body: str) -> list[tuple[int, int]]:
    """The ranges of a regex character class body (no negation, no escapes)."""
    if not body or body.startswith("^") or "\\" in body:
        raise Unmodelled(f"character class [{body}]")
    out, i = [], 0
    while i < len(body):
        if i + 2 < len(body) and body[i + 1] == "-":
            out.append((ord(body[i]), ord(body[i + 2])))
            i += 3
        else:
            out.append((ord(body[i]), ord(body[i])))
            i += 1
    return out


def regex_pat(pattern: str) -> str:
    """A full-match pattern of the shape `[A]+`, `[A]` or `[A][B]*` as a Lean `KeyPat` (LN-D16)."""
    m = re.fullmatch(r"\[([^\]]+)\](\+?)(?:\[([^\]]+)\]\*)?", pattern)
    if m is None or (m.group(2) and m.group(3)):
        raise Unmodelled(f"regex {pattern!r}")
    first = _class_ranges(m.group(1))
    rest = first if m.group(2) else (_class_ranges(m.group(3)) if m.group(3) else [])
    rng = lambda rs: lst([f"({a}, {b})" for a, b in rs])  # noqa: E731
    return f"{{ first := {rng(first)}, rest := {rng(rest)} }}"


def pair_valued(f: Feature, name: str) -> bool:
    return any(o.op == "parse" and o.param == name and o.grammar.kind == "key_value" for o in f.ops)


def param_term(f: Feature, p: Any) -> str:
    if p.nargs != 1 and not (p.nargs == -1 and p.kind == "argument"):
        raise Unmodelled(f"param {p.name}: nargs={p.nargs}")
    if p.dest:
        raise Unmodelled(f"param {p.name}: dest (shared destination)")
    if p.kind in ("help", "exit"):
        raise Unmodelled(f"param {p.name}: kind {p.kind}")
    extra = set(p.attrs) - KNOWN_ATTRS
    if extra:
        raise Unmodelled(f"param {p.name}: attributes {sorted(extra)}")
    if set(p.type_args) - {"choices"}:
        raise Unmodelled(f"param {p.name}: type_args {sorted(p.type_args)}")
    parts = [f"name := {txt(p.name)}"]
    if p.decls:
        parts.append(f"decls := {lst([txt(d) for d in p.decls])}")
    if p.secondary:
        parts.append(f"secondary := {lst([txt(d) for d in p.secondary])}")
    if p.kind != "option":
        parts.append(f"kind := .{p.kind}")
    if p.type != "str":
        parts.append(f"ty := {txt(p.type)}")
    if p.type_args.get("choices"):
        parts.append(f"choices := {lst([txt(str(c)) for c in p.type_args['choices']])}")
    if p.envvar:
        parts.append(f"envvar := some {txt(p.envvar)}")
    if p.has_default:
        parts.append(f"default := some {val(p.default, p.multiple, pair_valued(f, p.name))}")
    if p.has_flag_value:
        parts.append(f"flagValue := some {scalar(p.flag_value)}")
    if p.multiple:
        parts.append("multiple := true")
    if p.count:
        parts.append("count := true")
    if p.nargs == -1:
        parts.append("variadic := true")
    if p.attrs:
        parts.append("attrs := " + lst([f"({txt(k)}, {scalar(v)})" for k, v in p.attrs.items()]))
    # new-API arguments are read only by help items (`attr`); a list-valued one (e.g. the names of other
    # options) is left out, and a help certificate that needed it would fail rather than pass (LN-D14)
    api = [(k, v) for k, v in p.api_args.items() if not isinstance(v, (list, tuple, dict))]
    if api:
        parts.append("apiArgs := " + lst([f"({txt(k)}, {scalar(v)})" for k, v in api]))
    return "{ " + ", ".join(parts) + " }"


def help_template(t: str) -> str:
    n = t.count("{value}")
    if n > 1 or t.replace("{value}", "").count("{") or t.replace("{value}", "").count("}"):
        raise Unmodelled(f"help template {t!r}")
    if n == 0:
        return f"{{ pre := {txt(t)}, hasValue := false }}"
    pre, post = t.split("{value}")
    return f"{{ pre := {txt(pre)}, post := {txt(post)} }}"


def op_term(f: Feature, o: Any, pidx: dict[str, int], oidx: dict[str, int]) -> str:
    k = o.op
    P = lambda name: str(pidx[name])  # noqa: E731
    srcs = lambda xs: lst([SOURCE[x] for x in xs])  # noqa: E731
    on_err = lambda: str(oidx[o.on_error])  # noqa: E731
    if k == "config_lookup":  # v1.9 E1: the key paths, in the order they are read
        from repoforge.ir.interpreter import config_paths

        p = f.param(o.param)
        _config_keys_are_names(f)
        paths = [lst([txt(x) for x in path]) for path in config_paths(o, p)]
        return f".configLookup {P(o.param)} {lst(paths)} {bool_(o.own_entry == 'first')}"
    if k == "default_rule":  # v1.9 E3: extend (default first?, extend a value from the default?)
        return f".defaultRule {P(o.param)} {bool_(o.position == 'first')} {bool_(o.from_default)}"
    if k == "read_source":
        nu = None if o.none_is_unset is None else bool_(o.none_is_unset)
        return f".readSource {P(o.param)} {SOURCE[o.source]} {opt(nu)}"
    if k == "resolve_precedence":
        return f".precedence {P(o.param)} {srcs(o.order)}"
    if k == "parse":
        g = o.grammar
        if g.kind == "list_with_separator":
            return (f".parse {P(o.param)} (.listSep {txt(g.separator)} {bool_(g.strip_items)} {bool_(g.drop_empty)} "
                    f"{srcs(g.sources)}) {on_err()}")
        if g.kind == "value_map":  # v1.9 E5
            entries = lst([f"({txt(k)}, {v})" if v >= 0 else f"({txt(k)}, ({v}))" for k, v in g.entries])
            return (f".parse {P(o.param)} (.valueMap {entries} {bool_(g.case_sensitive)} "
                    f"{bool_(g.on_miss == 'first')}) {on_err()}")
        if g.kind == "key_value":
            if g.key_pattern not in KEY_PATTERNS:
                raise Unmodelled(f"key pattern {g.key_pattern!r}")
            return (f".parse {P(o.param)} (.keyValue {txt(g.separator)} {KEY_PATTERNS[g.key_pattern]} "
                    f"{bool_(g.strip)}) {on_err()}")
        raise Unmodelled(f"grammar {g.kind}")
    if k == "validate":
        pr = o.predicate
        if pr.kind == "one_of":
            pt = f"(.oneOf {lst([txt(v) for v in pr.values])} {bool_(pr.case_sensitive)})"
        elif pr.kind == "length":
            pt = (f"(.length {opt(None if pr.min is None else str(pr.min))} {opt(None if pr.max is None else str(pr.max))} "
                  f"{bool_(pr.min_inclusive)} {bool_(pr.max_inclusive)} {bool_(pr.applies_to == 'items')} "
                  f"{bool_(pr.skip_when_default)})")
        elif pr.kind == "required":
            pt = ".required"
        elif pr.kind == "range":
            if any(b is not None and (not isinstance(b, int) or b < 0) for b in (pr.min, pr.max)):
                raise Unmodelled("range with a negative or non-integer bound")
            pt = (f"(.range {opt(None if pr.min is None else str(pr.min))} {opt(None if pr.max is None else str(pr.max))} "
                  f"{bool_(pr.min_inclusive)} {bool_(pr.max_inclusive)})")
        elif pr.kind == "regex":
            pt = f"(.regex {regex_pat(pr.pattern)})"
        elif pr.kind == "suffix":  # v1.9 E6
            pt = (f"(.suffix {lst([txt(v) for v in pr.values])} {bool_(pr.case_sensitive)} {bool_(pr.anywhere)} "
                  f"{bool_(pr.dotless_ok)})")
        else:
            raise Unmodelled(f"predicate {pr.kind}")
        return f".validate {P(o.param)} {pt} {on_err()}"
    if k == "require_together":
        return f".requireTogether {lst([P(x) for x in o.params])} {srcs(o.explicit_sources)} {on_err()}"
    if k == "conflict":
        return f".conflict {lst([P(x) for x in o.params])} {bool_(o.symmetric)} {srcs(o.explicit_sources)} {on_err()}"
    if k == "accumulate":
        mc = None if o.max_count is None else str(o.max_count)
        return f".accumulate {P(o.param)} {opt(mc)} {bool_(o.inclusive)} {srcs(o.count_sources)} {on_err()}"
    if k == "format_error":
        if o.conditional:
            raise Unmodelled("format_error with conditional fields")
        for key in o.fields.values():
            if key not in FIELDS:
                raise Unmodelled(f"error field {key}")
        cls = ".usage" if o.error_class == "usage" else ".badParameter"
        fields = lst([f"({txt(a)}, {FIELDS[key]})" for a, key in o.fields.items()])
        return f".formatError {cls} {o.exit_code} {fields}"
    if k == "transform":
        fn = o.fn
        if fn.kind in ("lower", "strip"):
            return f".transform {P(o.param)} .{fn.kind}"
        mn = None if fn.min is None else f"({fn.min})"
        mx = None if fn.max is None else f"({fn.max})"
        return f".transform {P(o.param)} (.clamp {opt(mn)} {opt(mx)})"
    if k == "record_state":
        return f".recordState {P(o.param)}"
    if k == "activate":
        for name in ("unset_flag_value", "default_true_sentinel", "config_true", "unset_default"):
            if getattr(o, name) is not None:
                raise Unmodelled(f"activate.{name}")
        env = {None: "none", "bool": "(some .bool)", "flag_value_if_set": "(some .flagValueIfSet)"}.get(o.env)
        if env is None:
            raise Unmodelled(f"activate.env {o.env}")
        return f".activate {P(o.param)} {env}"
    if k == "declare_check":
        if o.decls_rule is not None:
            raise Unmodelled("declare_check.decls_rule")
        if "{" in o.template:
            raise Unmodelled("declare_check template with placeholders")
        tests = []
        for t in o.when:
            if t.lt is not None or t.gt_attr is not None:
                raise Unmodelled("declare_check numeric test")
            v = t.is_
            if v is None:
                tests.append(f".isNone {txt(t.attr)}")
            elif isinstance(v, bool):
                tests.append(f".isBool {txt(t.attr)} {bool_(v)}")
            elif isinstance(v, str):
                tests.append(f".isStr {txt(t.attr)} {txt(v)}")
            elif isinstance(v, int):
                tests.append(f".isInt {txt(t.attr)} ({v})")
            else:
                raise Unmodelled(f"declare_check test value {v!r}")
        defaults = lst([f"({txt(a)}, {scalar(v)})" for a, v in o.defaults.items()])
        cls = ".typeError" if o.error_class == "TypeError" else ".valueError"
        return f".declareCheck {lst(tests)} {defaults} {cls}"
    if k == "help_fragment":
        if o.settings_order is not None or o.settings_combine is not None or o.render:
            raise Unmodelled("help_fragment era settings")
        ps = lst([P(x) for x in o.params])
        if o.slot == "names":
            return f".helpNames {ps} {bool_(o.name_order == 'prefix')}"
        if o.slot == "help":
            return f".helpText {ps} {bool_(o.dedent)}"
        if o.slot == "extra":
            if o.key == "envvar":
                key = ".envvar"
            elif o.key == "attr":
                key = f"(.attr {txt(o.attr)})"
            elif o.key == "default":
                key = f"(.dflt {bool_(o.default_from == 'default_map')})"
            else:
                raise Unmodelled(f"help extra key {o.key}")
            when = []
            for w in o.when:
                if w.attr is None:
                    raise Unmodelled("help_fragment when on a context setting")
                when.append(f"({txt(w.attr)}, {bool_(w.truthy)})")
            return f".helpExtra {ps} {key} {help_template(o.template)} {lst(when)}"
        raise Unmodelled(f"help slot {o.slot}")
    raise Unmodelled(f"operation {k}")


def spec_term(f: Feature) -> str:
    if getattr(f, "target", None) is not None:
        raise Unmodelled("a target era other than the pin")
    if f.command.context_settings:
        raise Unmodelled("command context_settings")
    pidx = {p.name: i for i, p in enumerate(f.command.params)}
    oidx = {o.id: i for i, o in enumerate(f.ops)}
    params = [param_term(f, p) for p in f.command.params]
    ops = []
    for o in f.ops:
        after = [str(oidx[a]) for a in o.after]
        body = op_term(f, o, pidx, oidx)
        ops.append(f"{{ op := {body}" + (f", after := {lst(after)}" if after else "") + " }")
    nl = ",\n    "
    return f"where\n  params := [\n    {nl.join(params)}]\n  ops := [\n    {nl.join(ops)}]"


# ------------------------------------------------------------------------------------------------- inputs, outcomes


def _config_keys_are_names(f: Feature) -> None:
    """v1.9 E1: the Lean model reads a parameter's own default-map entry by its name."""
    for p in f.command.params:
        if p.key != p.name:
            raise Unmodelled(f"param {p.name}: default-map key {p.key!r} differs from its name")


def config_leaves(config: Any, prefix: tuple[str, ...] = ()) -> list[tuple[tuple[str, ...], Any]]:
    """v1.9 E1: the default map as (key path, leaf value) pairs, sorted; an empty mapping or a key that is not a
    text is outside the Lean model."""
    from collections.abc import Mapping

    out: list[tuple[tuple[str, ...], Any]] = []
    for k in sorted(config, key=str):
        if not isinstance(k, str):
            raise Unmodelled(f"default-map key {k!r} is not a text")
        v = config[k]
        if isinstance(v, Mapping):
            if not v:
                raise Unmodelled("an empty mapping in the default map")
            out += config_leaves(v, prefix + (k,))
        else:
            out.append((prefix + (k,), v))
    return out


def has_config_lookup(f: Feature) -> bool:
    return any(o.op == "config_lookup" for o in f.ops)


def input_term(f: Feature, inv: Invocation) -> str:
    if inv.input:
        raise Unmodelled("prompt input")
    by_key = {p.key: i for i, p in enumerate(f.command.params)}
    by_name = {p.name: i for i, p in enumerate(f.command.params)}
    parts = []
    if inv.argv:
        parts.append(f"argv := {lst([txt(a) for a in inv.argv])}")
    if inv.env:
        parts.append("env := " + lst([f"({txt(k)}, {txt(v)})" for k, v in sorted(inv.env.items())]))
    cfg = []
    lookup = has_config_lookup(f)
    for k, v in sorted(inv.config.items()):
        if k in by_key and not (lookup and isinstance(v, dict)):  # v1.9: a mapping is in cfgTree only
            p = f.command.params[by_key[k]]
            cfg.append(f"({by_key[k]}, {val(v, p.multiple and isinstance(v, (list, tuple)), pair_valued(f, p.name))})")
    if cfg:
        parts.append(f"config := {lst(cfg)}")
    dfl = []
    for k, v in sorted(inv.defaults.items()):
        if k in by_name:
            p = f.command.params[by_name[k]]
            dfl.append(f"({by_name[k]}, {val(v, p.multiple and isinstance(v, (list, tuple)), pair_valued(f, p.name))})")
    if dfl:
        parts.append(f"defaults := {lst(dfl)}")
    if lookup and inv.config:  # v1.9 E1: the nested default map, as leaves
        leaves = [f"({lst([txt(x) for x in path])}, {val(v, isinstance(v, (list, tuple)))})"
                  for path, v in config_leaves(inv.config)]
        parts.append(f"cfgTree := {lst(leaves)}")
    return "{ " + ", ".join(parts) + " }" if parts else "{}"


def _arg(f: Feature, key: str, s: str) -> str:
    """A field's rendered text back to a structured Lean `Arg`; checked to render back to the same text."""
    if key.endswith(".opts"):
        hits = [i for i, p in enumerate(f.command.params) if opts_text(p) == s]
        if len(hits) != 1:
            raise Unmodelled(f"options text {s!r}")
        return f".opts {hits[0]}"
    if key in ("count", "limit", "bound"):
        if not re.fullmatch(r"\d+", s):
            raise Unmodelled(f"{key} {s!r}")
        return f".nat {int(s)}"
    if key == "raw.repr":
        v = ast.literal_eval(s)
        if repr(v) != s:
            raise Unmodelled(f"raw.repr {s!r}")
        return f".repr {val(v, False)}"
    if key == "choices":
        return f".strs {lst([txt(x) for x in s.split(', ')])}"
    if key == "choices.repr":
        xs = ast.literal_eval("[" + s + "]")
        if ", ".join(repr(x) for x in xs) != s:
            raise Unmodelled(f"choices.repr {s!r}")
        return f".reprs {lst([txt(x) for x in xs])}"
    if key == "envvar":
        return ".envvar none" if s == "None" else f".envvar (some {txt(s)})"
    raise Unmodelled(f"field {key} has no exact inverse")


def outcome_term(f: Feature, out: Outcome) -> str:
    if out.exit is not None:
        raise Unmodelled("an eager exit (help/version)")
    if out.prompts:
        raise Unmodelled("prompts")
    oidx = {o.id: i for i, o in enumerate(f.ops)}
    pidx = {p.name: i for i, p in enumerate(f.command.params)}
    if out.error is not None:
        e = out.error
        if e.op_id not in oidx:
            raise Unmodelled(f"a library error ({e.message!r})")
        fe = f.op(f.op(e.op_id).on_error)
        fields = dict(e.fields)
        args = []
        for alias, key in fe.fields.items():
            if key not in fields:
                raise Unmodelled(f"field {key} not offered")
            args.append(f"({txt(alias)}, {_arg(f, key, fields[key])})")
        if fe.template.format(**{a: fields[k] for a, k in fe.fields.items()}) != e.message:
            raise Unmodelled("message does not render from its fields")
        cls = ".usage" if e.error_class == "usage" else ".badParameter"
        param = "none" if e.param is None else f"(some {pidx[e.param]})"
        return (f".err {{ cls := {cls}, exit := {e.exit_code}, tmpl := {oidx[fe.id]}, args := {lst(args)}, "
                f"op := {oidx[e.op_id]}, param := {param} }}")
    vals, srcs = [], []
    for p in f.command.params:
        vals.append(val(out.values[p.key], p.multiple, pair_valued(f, p.name)))
        srcs.append(SOURCE[out.sources[p.key]])
    return f".ok {lst(vals)} {lst(srcs)}"


def decl_term(f: Feature, attrs: dict[str, Any]) -> str:
    return lst([f"({txt(k)}, {scalar(v)})" for k, v in attrs.items()])


def decl_outcome_term(f: Feature, d: Any) -> str:
    if d.error_class is None:
        return ".ok"
    oidx = {o.id: i for i, o in enumerate(f.ops)}
    o = f.op(d.op_id)
    if d.message != o.template:
        raise Unmodelled("declaration message with fields")
    return f".err {'.typeError' if d.error_class == 'TypeError' else '.valueError'} {oidx[d.op_id]}"


def help_ctx_term(f: Feature, c: Any) -> str:
    parts = []
    if c.show_default is not None:
        parts.append(f"showDefault := some {bool_(c.show_default)}")
    if c.default_map:
        by_key = {p.key: i for i, p in enumerate(f.command.params)}
        items = []
        for k, v in c.default_map.items():
            p = f.command.params[by_key[k]]
            items.append(f"({by_key[k]}, {val(v, p.multiple and isinstance(v, (list, tuple)))})")
        parts.append(f"defaultMap := {lst(items)}")
    return "{ " + ", ".join(parts) + " }" if parts else "{}"


def help_expected(rec: Any) -> str:
    if rec is None:
        return "some none"
    return f"some (some ({txt(rec[0])}, {txt(rec[1])}))"


# ------------------------------------------------------------------------------------------------- test evidence


def test_index(test_src: str) -> dict[str, tuple[str, str]]:
    """Test function name -> (kind, case id) from the generated module's ``@rule`` tags."""
    out: dict[str, tuple[str, str]] = {}
    pending: list[tuple[str, str]] = []
    for ln in test_src.splitlines():
        m = re.match(r"^@rule\('[^']*', '([^']*)', '([^']*)'\)", ln)
        if m:
            pending.append((m.group(1), m.group(2)))
            continue
        m = re.match(r"^def (test_\w+)\(", ln)
        if m:
            if pending:
                out[m.group(1)] = pending[0]
            pending = []
        elif ln.strip() and not ln.strip().startswith("@"):
            pending = []
    return out


# ------------------------------------------------------------------------------------------------- one task


@dataclass
class Cert:
    id: str
    kind: str  # case | guard | row | decl | help | mutant | equiv-bounded | reachability
    source: str  # the case id, test name or mutant id it certifies
    statement: str
    tactic: str = TACTIC
    test: str | None = None
    checked: bool | None = None
    axioms: list[str] | None = None


@dataclass
class TaskGen:
    task: str
    module: str
    feature: Feature
    lean: str = ""
    certs: list[Cert] = field(default_factory=list)
    defs: list[str] = field(default_factory=list)
    unmodelled: list[dict[str, str]] = field(default_factory=list)
    crosscheck: list[dict[str, Any]] = field(default_factory=list)
    disagreements: list[dict[str, str]] = field(default_factory=list)
    covered: list[dict[str, str]] = field(default_factory=list)
    partial: list[str] = field(default_factory=list)
    status_reason: str = ""


def module_name(task: str) -> str:
    return "".join(w.capitalize() for w in re.split(r"[^A-Za-z0-9]+", task) if w)


def ident_of(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_")


def renderer(f: Feature) -> Any:
    """The adapter's test renderer (what a generated test asserts for an outcome), looked up by adapter name."""
    import importlib

    return importlib.import_module(f"repoforge.adapters.{f.repo.adapter}_bindings.tests_render")


def drop_node(f: Feature, node: str) -> Feature | None:
    """The spec without one node (its consumers take its inputs; an orphaned format_error goes too)."""
    d = f.model_dump(mode="json")
    removed = next(o for o in d["ops"] if o["id"] == node)
    d["ops"] = [o for o in d["ops"] if o["id"] != node]
    for x in d["ops"]:
        if node in x.get("after", []):
            x["after"] = [a for a in x["after"] if a != node] + list(removed.get("after", []))
    fe = removed.get("on_error")
    if fe and not any(x.get("on_error") == fe for x in d["ops"]):
        d["ops"] = [x for x in d["ops"] if x["id"] != fe]
    if not d["ops"]:
        return None
    try:
        mf = Feature.model_validate(d)
    except Exception:  # noqa: BLE001
        return None
    return None if problems(mf) else mf


RULE_OPS = {"validate", "accumulate", "conflict", "require_together", "parse", "activate", "declare_check"}


def rule_nodes(f: Feature) -> list[str]:
    out = []
    for o in f.ops:
        if o.op in RULE_OPS or (o.op == "help_fragment" and o.slot == "extra"):
            out.append(o.id)
        elif o.op == "resolve_precedence":
            reads = [x.source for x in f.ops if x.op == "read_source" and x.param == o.param]
            if list(o.order) != [s for s in ("cli", "env", "config", "default") if s in reads]:
                out.append(o.id)
    return out


class Observer:
    """What each test of the module observes, for a given feature (the spec, or a mutant)."""

    def __init__(self, f: Feature, render: Any, tm: TC.TestModule) -> None:
        self.f, self.R, self.tm = f, render, tm
        self.interp = Interpreter(f)
        self.pinterp = Interpreter(plain_feature(f))
        self.help_param = {h.case_id: h.param_index for h in tm.help if not h.direct}

    def inv(self, c: TC.InvCase, keys_from: Feature) -> Any:
        out = (self.pinterp if c.plain else self.interp).run(_inv(c))
        if out.exit is not None:
            return ("exit", out.exit.kind, out.exit.text)
        if out.error is not None:
            return self.R.error_line(keys_from, out)
        return self.R.expected_lines(keys_from, out)

    def help(self, h: TC.HelpTest) -> Any:
        idx = self.help_param.get(h.case_id) if h.direct else h.param_index
        if idx is None or idx >= len(self.f.command.params):
            return None
        ctx = HelpContext() if h.direct else HelpContext(show_default=h.show_default, default_map=h.default_map)
        return help_record(self.f, self.f.command.params[idx].name, ctx)

    def decl(self, d: TC.DeclTest) -> Any:
        r = declare(self.f, tuple(d.decls), d.attrs)
        return (r.error_class, r.message)

    def all(self, keys_from: Feature) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for c in self.tm.invocations + self.tm.rows:
            try:
                out[c.test] = self.inv(c, keys_from)
            except Unsupported:
                out[c.test] = "<unsupported>"
        for h in self.tm.help:
            out[h.test] = self.help(h)
        for d in self.tm.decls:
            out[d.test] = self.decl(d)
        return out


def _inv(c: TC.InvCase) -> Invocation:
    return Invocation(argv=tuple(c.argv), env=dict(c.env), config=dict(c.default_map), defaults=dict(c.defaults))


def _test_expect(h: Any) -> Any:
    if isinstance(h, TC.HelpTest):
        return tuple(h.expected) if isinstance(h.expected, list) else h.expected
    if isinstance(h, TC.DeclTest):
        return (h.error_class, h.message)
    return h.expect


def generate(task: str, spec_path: Path, test_src: str | None, shipped: list[str],
             killing: dict[str, list[str]] | None = None, killing_source: str = "") -> TaskGen:
    """Build the Lean module text and the certificate list for one task.

    The cases are the committed test module's (``testcases.parse``); their expected outcomes are the Python
    interpreter's, checked to render to exactly what each test asserts. ``shipped``: the contract's wrong-patch
    ids. ``killing``: per wrong patch, the tests that failed for it in the evidence.
    """
    import yaml

    f = Feature.model_validate(yaml.safe_load(spec_path.read_text(encoding="utf-8")))
    g = TaskGen(task=task, module=module_name(task), feature=f)
    if test_src is None:
        raise Unmodelled("no committed test module")
    tm = TC.parse(test_src)
    for name in tm.other:
        g.unmodelled.append({"what": f"test {name}", "why": "a test shape the reader does not cover"})
    body: list[str] = []
    # Extension ops (count_value, callable_default) are outside the Lean model: such a task is certified only
    # partially, on the spec without them, and only for the tests whose outcome the extension does not change
    ext = [o.id for o in f.ops if o.op == "extension"]
    full = f
    pfull = plain_feature(f)
    if ext:
        g.partial = ext
        core_f = drop_ops(full, ext)
        core_pf = drop_ops(pfull, [o.id for o in pfull.ops if o.op == "extension"])
        if core_f is None or core_pf is None:
            raise Unmodelled("the spec without its extension ops is not valid")
        f, pf = core_f, core_pf
    else:
        pf = pfull
    spec_lean = spec_term(f)  # raises Unmodelled for the whole task
    body.append(f"def spec : Spec {spec_lean}\n")
    body.append(f"/-- The fixture without the new API keywords (what the guard tests run against). -/\n"
                f"def plain : Spec {spec_term(pf)}\n")
    R = renderer(full)
    obs = Observer(full, R, tm)
    core = Observer(f, R, tm) if ext else obs
    seen: set[str] = set()

    def add(cid: str, kind: str, source: str, stmt: str, test: str | None) -> None:
        base, n = cid, 2
        while cid in seen:
            cid, n = f"{base}_{n}", n + 1
        seen.add(cid)
        g.certs.append(Cert(id=cid, kind=kind, source=source, statement=stmt, test=test))
        body.append(f"theorem {cid} :\n    {stmt} := by {TACTIC}\n")

    def agree(test: str, interp_view: Any, expect: Any) -> None:
        if interp_view != expect:
            g.disagreements.append({"test": test, "interpreter": repr(interp_view), "test_asserts": repr(expect)})

    # 1. case certificates: every invocation test (guards on the plain fixture), every differential row, every
    #    declaration test and every help-record test of the committed module
    for c in tm.invocations + tm.rows:
        is_row = c in tm.rows
        try:
            out = (obs.pinterp if c.plain else obs.interp).run(_inv(c))
            agree(c.test, obs.inv(c, full), c.expect)
            if ext and _observed_full(out) != _observed_full((core.pinterp if c.plain else core.interp).run(_inv(c))):
                raise Unmodelled("the outcome depends on an extension op")
            stmt = f"eval {'plain' if c.plain else 'spec'} {input_term(f, _inv(c))} = {outcome_term(pf if c.plain else f, out)}"
            cid = f"row_{int(c.case_id.split()[1]):02d}" if is_row else f"case_{c.case_id}"
            add(cid, "row" if is_row else ("guard" if c.plain else "case"), c.case_id, stmt, c.test)
        except (Unmodelled, Unsupported) as exc:
            g.unmodelled.append({"what": c.test, "why": str(exc) or type(exc).__name__})
    for d in tm.decls:
        try:
            r = declare(full, tuple(d.decls), d.attrs)
            agree(d.test, (r.error_class, r.message), (d.error_class, d.message))
            if ext and core.decl(d) != (r.error_class, r.message):
                raise Unmodelled("the verdict depends on an extension op")
            stmt = f"declare spec {decl_term(f, d.attrs)} = {decl_outcome_term(f, r)}"
            add(f"decl_{d.case_id}", "decl", d.case_id, stmt, d.test)
        except Unmodelled as exc:
            g.unmodelled.append({"what": d.test, "why": str(exc)})
    for h in tm.help:
        try:
            rec = obs.help(h)
            agree(h.test, rec, _test_expect(h))
            if ext and core.help(h) != rec:
                raise Unmodelled("the help record depends on an extension op")
            if h.direct:
                g.covered.append({"test": h.test, "by": f"help_{h.case_id}",
                                  "why": "a directly constructed parameter; same expected record as its context test"})
                continue
            stmt = f"helpRecord spec {help_ctx_term(f, h)} {h.param_index} = {help_expected(rec)}"
            add(f"help_{h.case_id}", "help", h.case_id, stmt, h.test)
        except Unmodelled as exc:
            g.unmodelled.append({"what": h.test, "why": str(exc)})

    if ext:  # partial: wrong patches and rule reachability are not certified on a spec without its extensions
        for mid in shipped:
            g.unmodelled.append({"what": f"wrong patch {mid}", "why": "partial task (extension ops): not certified"})
        return _finish(g, spec_path, body)
    # 2. mutant certificates for the shipped wrong solutions
    base_obs = obs.all(f)
    all_m = {m.id: m for m in spec_mutants(f)}
    for mid in shipped:
        m = all_m.get(mid)
        if m is None:
            g.unmodelled.append({"what": f"wrong patch {mid}", "why": "not produced by the spec mutator"})
            continue
        try:
            _mutant_cert(g, f, m, tm, R, base_obs, (killing or {}).get(mid), body, add)
        except (Unmodelled, Unsupported) as exc:
            g.unmodelled.append({"what": f"wrong patch {mid}", "why": str(exc)})
    # 3. bounded equivalence for the mutants the pipeline drops as equivalent
    for mid, m in all_m.items():
        if mid in shipped or not equivalent(f, m.feature)["equivalent"]:
            continue
        try:
            _equiv_cert(g, f, m, tm, body, add)
        except (Unmodelled, Unsupported) as exc:
            g.unmodelled.append({"what": f"equivalent mutant {mid}", "why": str(exc)})
    # 4. reachability: dropping each rule-bearing node changes what some test observes
    for node in rule_nodes(f):
        try:
            _reach_cert(g, f, node, tm, R, base_obs, body, add)
        except (Unmodelled, Unsupported) as exc:
            g.unmodelled.append({"what": f"reachability of {node}", "why": str(exc)})
    return _finish(g, spec_path, body)


def _observed_full(o: Outcome) -> tuple:
    return (o.values, o.sources, None if o.error is None else (o.error.error_class, o.error.message, o.error.exit_code,
                                                              o.error.op_id, o.error.param, o.error.fields), o.exit)


def drop_ops(f: Feature | None, ids: list[str]) -> Feature | None:
    """The feature without these ops (their consumers take their inputs)."""
    for node in ids:
        if f is None:
            return None
        d = f.model_dump(mode="json")
        removed = next(o for o in d["ops"] if o["id"] == node)
        d["ops"] = [o for o in d["ops"] if o["id"] != node]
        for x in d["ops"]:
            if node in x.get("after", []):
                x["after"] = [a for a in x["after"] if a != node] + list(removed.get("after", []))
        try:
            f = Feature.model_validate(d)
        except Exception:  # noqa: BLE001
            return None
        if problems(f):
            return None
    return f


def _finish(g: TaskGen, spec_path: Path, body: list[str]) -> TaskGen:
    header = (f"/- Generated by repoforge.lean.spec_to_lean from {_rel(spec_path)} and the committed tests.\n"
              f"   Do not edit: change the spec or the generator and regenerate. -/\n"
              f"import RepoForgeIR.Eval\nimport RepoForgeIR.Ops.Declare\nimport RepoForgeIR.Ops.Help\n\n"
              f"set_option maxRecDepth 100000\nset_option maxHeartbeats 0\n\n"
              f"namespace RF.Tasks.{g.module}\nopen RF\n\n")
    g.lean = header + "\n".join(body) + f"\nend RF.Tasks.{g.module}\n"
    return g


def _witness_stmt(f: Feature, tm: TC.TestModule, test: str, mname: str, mplain: str) -> str:
    for c in tm.invocations + tm.rows:
        if c.test == test:
            i = input_term(f, _inv(c))
            a, b = (mplain, "plain") if c.plain else (mname, "spec")
            return f"(eval {a} {i}).observe ≠ (eval {b} {i}).observe"
    for d in tm.decls:
        if d.test == test:
            return f"declare {mname} {decl_term(f, d.attrs)} ≠ declare spec {decl_term(f, d.attrs)}"
    for h in tm.help:
        if h.test == test and not h.direct:
            hc = help_ctx_term(f, h)
            return f"helpRecord {mname} {hc} {h.param_index} ≠ helpRecord spec {hc} {h.param_index}"
    raise Unmodelled(f"no certificate form for {test}")


def _mutant_cert(g: TaskGen, f: Feature, m: Mutant, tm: TC.TestModule, R: Any, base_obs: dict[str, Any],
                 killing: list[str] | None, body: list[str], add: Any) -> None:
    mobs = Observer(m.feature, R, tm).all(f)
    predicted = [t for t in base_obs if mobs.get(t) != base_obs[t]]
    if killing is not None:
        g.crosscheck.append({"mutant": m.id, "failed_in_evidence": sorted(killing),
                             "predicted_by_interpreter": sorted(predicted),
                             "only_in_evidence": sorted(set(killing) - set(predicted)),
                             "only_predicted": sorted(set(predicted) - set(killing))})
    order = [t for t in predicted if not t.endswith("_direct")]
    pick = next((t for t in order if killing is None or t in killing), None)
    if pick is None:
        pick = next(iter(order), None)
    if pick is None:
        raise Unmodelled("no committed test tells the wrong patch apart from the spec")
    ident = "m_" + ident_of(m.id)
    body.append(f"/-- Wrong solution `{m.id}`: {m.breaks}. -/\ndef {ident} : Spec {spec_term(m.feature)}\n")
    body.append(f"def {ident}_plain : Spec {spec_term(plain_feature(m.feature))}\n")
    stmt = _witness_stmt(f, tm, pick, ident, f"{ident}_plain")
    add(f"{ident}_differs", "mutant", m.id, stmt, pick)


def _equiv_cert(g: TaskGen, f: Feature, m: Mutant, tm: TC.TestModule, body: list[str], add: Any) -> None:
    ident = "m_" + ident_of(m.id)
    invs = [c for c in tm.invocations + tm.rows if not c.plain]
    body.append(f"/-- Dropped as equivalent: `{m.id}` ({m.breaks}). -/\ndef {ident} : Spec {spec_term(m.feature)}\n")
    body.append(f"/-- The finite domain: the inputs of every invocation test and differential row. -/\n"
                f"def {ident}_domain : List Input := {lst([input_term(f, _inv(c)) for c in invs])}\n")
    add(f"{ident}_equiv_bounded", "equiv-bounded", m.id,
        f"∀ i ∈ {ident}_domain, (eval {ident} i).observe = (eval spec i).observe", None)
    if tm.decls:
        body.append(f"def {ident}_decl_domain : List (List (Txt × Scalar)) := "
                    f"{lst([decl_term(f, d.attrs) for d in tm.decls])}\n")
        add(f"{ident}_equiv_bounded_decl", "equiv-bounded", m.id,
            f"∀ a ∈ {ident}_decl_domain, declare {ident} a = declare spec a", None)
    helps = [h for h in tm.help if not h.direct]
    if helps:
        body.append(f"def {ident}_help_domain : List (HelpCtx × Nat) := "
                    f"{lst([f'({help_ctx_term(f, h)}, {h.param_index})' for h in helps])}\n")
        add(f"{ident}_equiv_bounded_help", "equiv-bounded", m.id,
            f"∀ x ∈ {ident}_help_domain, helpRecord {ident} x.1 x.2 = helpRecord spec x.1 x.2", None)


def _reach_cert(g: TaskGen, f: Feature, node: str, tm: TC.TestModule, R: Any, base_obs: dict[str, Any],
                body: list[str], add: Any) -> None:
    mf = drop_node(f, node)
    if mf is None:
        raise Unmodelled("dropping the node leaves an invalid spec")
    dobs = Observer(mf, R, tm).all(f)
    tests = [t for t in base_obs if dobs.get(t) != base_obs[t] and not t.endswith("_direct")]
    # a guard test runs on the plain fixture, which never holds the feature's rules: skip those
    plain_tests = {c.test for c in tm.invocations if c.plain}
    tests = [t for t in tests if t not in plain_tests]
    if not tests:
        raise Unmodelled("no committed test reaches the node (a dead rule)")
    ident = "drop_" + ident_of(node)
    body.append(f"def {ident} : Spec {spec_term(mf)}\n")
    stmt = _witness_stmt(f, tm, tests[0], ident, ident)
    add(f"{ident}_reachable", "reachability", node, stmt, tests[0])


def manifest(g: TaskGen, spec_rel: str, source_commit: str | None) -> dict[str, Any]:
    counts: dict[str, int] = {}
    for c in g.certs:
        counts[c.kind] = counts.get(c.kind, 0) + 1
    return {"task": g.task, "module": f"RepoForgeIR.Tasks.{g.module}", "spec": spec_rel,
            "source_commit": source_commit, "tactic": TACTIC,
            "certificates": [{"id": c.id, "kind": c.kind, "source": c.source, "test": c.test, "tactic": c.tactic,
                              "checked": c.checked, "axioms": c.axioms} for c in g.certs],
            "counts": dict(sorted(counts.items())), "unmodelled": g.unmodelled, "crosscheck": g.crosscheck,
            "interpreter_vs_tests": g.disagreements, "covered_by_other_certificates": g.covered,
            "partial_extension_ops": g.partial}


def dumps(obj: Any) -> str:
    return json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


def _rel(p: Path) -> str:
    """A spec path as written into generated files: relative to the repository root, so the bytes do not depend on
    where the worktree is (SG-D1)."""
    root = Path(__file__).resolve().parents[3]
    try:
        return Path(p).resolve().relative_to(root).as_posix()
    except ValueError:
        return Path(p).as_posix()
