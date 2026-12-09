"""Hand-written click bindings: one code template per IR operation (or API item), each with named holes.

A *unit* is what one binding contributes to a feature: a list of holes (each with candidates and where
they came from) and a ``render(fill)`` that returns libcst edits once every hole has a value.

Templates use ``<<name>>`` markers for holes and parameters (not ``str.format``, so the code's own braces
need no escaping). Filled templates are parsed by libcst before any file is touched (``edits.py``).

Bindings and the anchors they use (click 8.5.1):

  op / API item                      file              anchor                                        holes
  ---------------------------------  ----------------  --------------------------------------------  ----------------------------
  API new_parameter on Option        core.py           Option.__init__ (**attrs), super().__init__,   none (deterministic)
                                                       Option.to_info_dict (final return)
  conflict / require_together        core.py           new Command._check_<api>; call in             index, ctx, raise
                                                       Command.parse_args at a body index
  conflict (symmetric: false)        core.py           Option.process_value at a body index          index, raise
  accumulate / validate(length)      core.py           Option.process_value at a body index          index, sentinel, raise
  API new_type (+ parse, validate,   types.py,         new class after DateTime; sorted re-export    raise
    format_error)                    __init__.py       ``from .types import X as X``
  read_source / resolve_precedence   (none)            click's own consume_value: cli > env >        - (standard order only;
    / record_state                                     default_map > default; ctx.get_parameter_source  other orders: unresolved)

Click conventions the bindings apply to every feature (not derived from the IR; documented as binding
behaviour in docs/research/phase0/ir.md): cross-parameter checks are skipped under
``ctx.resilient_parsing`` and raise ``TypeError`` for names that are not other options of the command;
a new type passes through values that already have its result type.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from repoforge.adapters.click_bindings.edits import (
    AddImport, AddKeywordParam, AddMethod, AddSortedReexport, AddTopLevel, Edit, InsertAfterSuperInit,
    InsertBeforeReturn, InsertInMethod, method_body_len, method_params, module_names,
)
from repoforge.ir.models import Feature

CORE = "src/click/core.py"
TYPES = "src/click/types.py"
INIT = "src/click/__init__.py"
DECORATORS = "src/click/decorators.py"  # Phase 2 (Stage 4)
TERMUI = "src/click/termui.py"  # Phase 2 (Stage 5)
SOURCE_ENUM = {"cli": "ParameterSource.COMMANDLINE", "env": "ParameterSource.ENVIRONMENT",
               "config": "ParameterSource.DEFAULT_MAP", "default": "ParameterSource.DEFAULT"}
STANDARD = ["cli", "env", "config", "default"]


class Unbindable(Exception):
    """The IR asks for something no binding can express: the hole is unresolved."""


def fill(template: str, **values: Any) -> str:
    out = template
    for k, v in values.items():
        out = out.replace(f"<<{k}>>", str(v))
    if "<<" in out:
        raise ValueError(f"unfilled marker in template: {out[out.index('<<'):][:40]}")
    return out


def indent(text: str, n: int) -> str:
    pad = " " * n
    return "\n".join(pad + line if line.strip() else line for line in text.splitlines())


@dataclass
class Hole:
    id: str
    candidates: list[Any]
    source: str  # where the candidates came from
    value: Any = None
    rung: str = "unresolved"


MAX_ANCHORS = 3  # Phase 2 Stage 2.2: a multi-site template edits at most this many anchors
MAX_COMBOS = 200  # Phase 2 Stage 2.2: joint hole fillings enumerated per binding


@dataclass
class Unit:
    name: str
    ops: list[str]
    holes: list[Hole] = field(default_factory=list)
    render: Callable[[dict[str, Any]], list[Edit]] = lambda fill_: []
    rung: str = "deterministic"
    anchors: tuple[str, ...] = ()  # Phase 2: the anchors a multi-site template edits (at most MAX_ANCHORS)
    resolved: list[str] = field(default_factory=list)  # Phase 2: which anchor alternative resolved, per anchor


# --- format_error ----------------------------------------------------------------------------------


def message_expr(f: Feature, fe_id: str, field_exprs: dict[str, str]) -> str:
    fe = f.op(fe_id)
    args = []
    for alias, key in fe.fields.items():
        if key not in field_exprs:
            raise Unbindable(f"format_error {fe_id}: field {key!r} has no expression in this binding context")
        args.append(f"{alias}={field_exprs[key]}")
    lit = repr(fe.template)
    return f"_({lit}).format({', '.join(args)})" if args else f"_({lit})"


def raise_candidates(error_class: str, where: str) -> list[str]:
    """Existing click helpers that raise each error class, in the order the search tries them."""
    if where == "type":
        return (["self.fail(<<msg>>, param, ctx)", "raise BadParameter(<<msg>>, ctx=ctx, param=param)"]
                if error_class == "bad_parameter" else ["raise UsageError(<<msg>>, ctx=ctx)"])
    if where == "option":
        return (["raise UsageError(<<msg>>, ctx=ctx)", "ctx.fail(<<msg>>)"] if error_class == "usage"
                else ["raise BadParameter(<<msg>>, ctx=ctx, param=self)", "self.type.fail(<<msg>>, self, ctx)"])
    return (["raise UsageError(<<msg>>, ctx=ctx)", "ctx.fail(<<msg>>)"] if error_class == "usage"
            else ["raise BadParameter(<<msg>>, ctx=ctx)"])


OPTS = "\" / \".join(f\"'{o}'\" for o in <<who>>.opts)"


# --- API: new keyword parameter on Option ----------------------------------------------------------


NAMES_NORMALISE = """\
if <<n>> is None:
    <<n>> = ()
elif isinstance(<<n>>, str):
    <<n>> = (<<n>>,)

self.<<n>>: tuple[str, ...] = tuple(<<n>>)
"""


GROUPS_NORMALISE = """self.<<n>>: list[tuple[str, ...]] = [(g,) if isinstance(g, str) else tuple(g) for g in (<<n>> or ())]
"""


def command_api_unit(f: Feature, api: Any, pristine: dict[str, str]) -> Unit:
    n = api.name
    if api.binds != "require_together.params":
        raise Unbindable(f"new_parameter on Command binds {api.binds}: only require_together groups are bound")
    n_body = method_body_len(pristine[CORE], "Command", "__init__")

    def render(_: dict[str, Any]) -> list[Edit]:
        return [
            AddKeywordParam(CORE, f"Command.__init__ gains {n}", cls="Command", meth="__init__",
                            param_source=f"{n}: cabc.Sequence[cabc.Sequence[str] | str] | None = None"),
            InsertInMethod(CORE, f"Command stores {n}", cls="Command", meth="__init__", index=n_body,
                           source=fill(GROUPS_NORMALISE, n=n)),
        ]
    return Unit(name=f"api:{n}", ops=[], render=render)


def api_param_unit(f: Feature, api: Any) -> Unit:
    if api.owner != "Option":
        raise Unbindable(f"new_parameter on {api.owner}: only Option is bound")
    n = api.name
    names = api.binds in ("conflict.params", "require_together.params")
    if names:
        ann = "cabc.Sequence[str] | str | None"
    else:  # Phase 1: bool and str keywords too
        ann = {"bool": "bool", "str": "str | None"}.get(api.value_type, "int | None")
    dflt = "False" if ann == "bool" else "None"
    norm = fill(NAMES_NORMALISE, n=n) if names else f"self.{n}: {ann} = {n}\n"
    info = (f"if self.{n}:\n    info_dict[{n!r}] = list(self.{n})\n" if names
            else f"if self.{n} is not None:\n    info_dict[{n!r}] = self.{n}\n")

    def render(_: dict[str, Any]) -> list[Edit]:
        edits: list[Edit] = [
            AddKeywordParam(CORE, f"Option.__init__ gains {n}", cls="Option", meth="__init__",
                            param_source=f"{n}: {ann} = {dflt}"),
            InsertAfterSuperInit(CORE, f"Option stores {n}", cls="Option", source=norm),
        ]
        if api.info_dict:
            edits.append(InsertBeforeReturn(CORE, f"Option.to_info_dict reports {n}", cls="Option",
                                            meth="to_info_dict", source=info))
        return edits
    return Unit(name=f"api:{n}", ops=[], render=render)


def _api_for(f: Feature, binds: str, params: tuple[str, ...]) -> Any:
    for a in f.api:
        if a.kind == "new_parameter" and a.binds == binds and a.owner == "Command" and a.name in f.command.api_args:
            return a
    for a in f.api:
        if a.kind == "new_parameter" and a.binds == binds and any(a.name in f.param(p).api_args for p in params):
            return a
    raise Unbindable(f"no new_parameter API binds {binds} for {params}")


# --- conflict / require_together: a check method on Command, called from parse_args ----------------


CONFLICT_METHOD = """\
def _check_<<api>>(self, ctx: Context) -> None:
    params = self.get_params(ctx)
    order = {id(p): i for i, p in enumerate(params)}
    options = {p.name: p for p in params if isinstance(p, Option) and p.name}
    pairs: dict[tuple[int, int], tuple[Option, Option]] = {}

    for param in params:
        if not isinstance(param, Option):
            continue

        for other_name in param.<<api>>:
            other = options.get(other_name)

            if other is None or other is param:
                raise TypeError(
                    f"Option {param.name!r} of command {self.name!r} names {other_name!r} in"
                    " <<api>>, which is not another option of that command."
                )

            first, second = sorted((param, other), key=lambda p: order[id(p)])
            pairs[(order[id(first)], order[id(second)])] = (first, second)

    if ctx.resilient_parsing:
        return

    explicit = (<<explicit>>,)

    for key in sorted(pairs):
        first, second = pairs[key]

        if (
            ctx.get_parameter_source(first.name) in explicit  # type: ignore[arg-type]
            and ctx.get_parameter_source(second.name) in explicit  # type: ignore[arg-type]
        ):
<<raise>>
"""

TOGETHER_METHOD = """\
def _check_<<api>>(self, ctx: Context) -> None:
    params = self.get_params(ctx)
    order = {id(p): i for i, p in enumerate(params)}
    options = {p.name: p for p in params if isinstance(p, Option) and p.name}
    groups: list[list[Option]] = []

    for param in params:
        if not isinstance(param, Option) or not param.<<api>>:
            continue

        group = [param]

        for other_name in param.<<api>>:
            other = options.get(other_name)

            if other is None or other is param:
                raise TypeError(
                    f"Option {param.name!r} of command {self.name!r} names {other_name!r} in"
                    " <<api>>, which is not another option of that command."
                )

            group.append(other)

        groups.append(sorted(group, key=lambda p: order[id(p)]))

    if ctx.resilient_parsing:
        return

    explicit = (<<explicit>>,)
    failures = []

    for group in groups:
        given = [p for p in group if ctx.get_parameter_source(p.name) in explicit]  # type: ignore[arg-type]
        missing = [p for p in group if p not in given]

        if given and missing:
            key = tuple(sorted((order[id(given[0])], order[id(missing[0])])))
            failures.append((key, group[0], given[0], missing[0]))

    if failures:
        _key, first, given, missing = min(failures, key=lambda item: item[0])
<<raise>>
"""

GROUPS_METHOD = """def _check_<<api>>(self, ctx: Context) -> None:
    params = self.get_params(ctx)
    order = {id(p): i for i, p in enumerate(params)}
    options = {p.name: p for p in params if isinstance(p, Option) and p.name}
    groups: list[list[Option]] = []

    for names in self.<<api>>:
        group = []

        for name in names:
            option = options.get(name)

            if option is None:
                raise TypeError(
                    f"Command {self.name!r} names {name!r} in <<api>>, which is not one of its options."
                )

            group.append(option)

        groups.append(sorted(group, key=lambda p: order[id(p)]))

    if ctx.resilient_parsing:
        return

    explicit = (<<explicit>>,)
    failures = []

    for group in groups:
        given = [p for p in group if ctx.get_parameter_source(p.name) in explicit]  # type: ignore[arg-type]
        missing = [p for p in group if p not in given]

        if given and missing:
            key = tuple(sorted((order[id(given[0])], order[id(missing[0])])))
            failures.append((key, group[0], given[0], missing[0]))

    if failures:
        _key, first, given, missing = min(failures, key=lambda item: item[0])
<<raise>>
"""

ONE_WAY_CONFLICT = """\
if self.<<api>> and not ctx.resilient_parsing:
    explicit = (<<explicit>>,)

    if ctx.get_parameter_source(self.name) in explicit:  # type: ignore[arg-type]
        params = ctx.command.get_params(ctx)
        order = {p.name: i for i, p in enumerate(params)}
        by_name = {p.name: p for p in params}

        for other_name in self.<<api>>:
            if other_name in ctx.params and ctx.get_parameter_source(other_name) in explicit:
                first, second = sorted((self, by_name[other_name]), key=lambda p: order[p.name])
<<raise>>
"""


def _explicit(sources: tuple[str, ...]) -> str:
    return ", ".join(SOURCE_ENUM[s] for s in sources)


def cross_check_unit(f: Feature, kind: str, ops: list[Any], pristine: dict[str, str]) -> Unit:
    params = tuple(sorted({p for o in ops for p in o.params}))
    api = _api_for(f, f"{kind}.params", params)
    if len({o.on_error for o in ops}) != 1 or len({tuple(o.explicit_sources) for o in ops}) != 1:
        raise Unbindable(f"{kind} ops sharing {api.name} must share one error and one explicit-source set")
    if kind == "conflict" and len({o.symmetric for o in ops}) != 1:
        raise Unbindable(f"conflict ops sharing {api.name} must agree on symmetry")
    fe = f.op(ops[0].on_error)
    explicit = _explicit(ops[0].explicit_sources)
    if kind == "conflict":
        exprs = {"first.opts": fill(OPTS, who="first"), "second.opts": fill(OPTS, who="second")}
    else:
        exprs = {"first.opts": fill(OPTS, who="first"), "given.opts": fill(OPTS, who="given"),
                 "missing.opts": fill(OPTS, who="missing")}
    msg = message_expr(f, fe.id, exprs)
    one_way = kind == "conflict" and not ops[0].symmetric

    if one_way:
        n_body = method_body_len(pristine[CORE], "Option", "process_value")
        holes = [Hole("raise", raise_candidates(fe.error_class, "option"), "click helpers that raise this error class"),
                 Hole("index", list(range(n_body + 1)), f"every statement boundary in Option.process_value "
                                                         f"({n_body} statements)")]

        def render_one_way(v: dict[str, Any]) -> list[Edit]:
            r = fill(v["raise"], msg=msg)
            src = fill(ONE_WAY_CONFLICT, api=api.name, explicit=explicit, **{"raise": indent(r, 16)})
            return [InsertInMethod(CORE, f"one-way {api.name} check in Option.process_value", cls="Option",
                                   meth="process_value", index=v["index"], source=src)]
        return Unit(name=f"check:{api.name}", ops=[o.id for o in ops], holes=holes, render=render_one_way)

    n_body = method_body_len(pristine[CORE], "Command", "parse_args")
    scope = [name for name, _ in method_params(pristine[CORE], "Command", "parse_args")]
    holes = [
        Hole("raise", raise_candidates(fe.error_class, "command"), "click helpers that raise this error class"),
        Hole("ctx", scope, "parameters of Command.parse_args (variables in scope)"),
        Hole("index", list(range(n_body + 1)), f"every statement boundary in Command.parse_args ({n_body} statements)"),
    ]
    template = CONFLICT_METHOD if kind == "conflict" else (GROUPS_METHOD if api.owner == "Command"
                                                          else TOGETHER_METHOD)

    def render(v: dict[str, Any]) -> list[Edit]:
        r = fill(v["raise"], msg=msg)
        method = fill(template, api=api.name, explicit=explicit, **{"raise": indent(r, 12 if kind == "conflict" else 8)})
        return [
            AddMethod(CORE, f"Command._check_{api.name}", cls="Command", source=method, after_method="parse_args"),
            InsertInMethod(CORE, f"parse_args calls _check_{api.name}", cls="Command", meth="parse_args",
                           index=v["index"], source=f"self._check_{api.name}({v['ctx']})\n"),
        ]
    return Unit(name=f"check:{api.name}", ops=[o.id for o in ops], holes=holes, render=render)


# --- accumulate and validate(length): checks in Option.process_value ------------------------------


ACCUMULATE = """\
if self.<<api>> is not None and value is not <<sentinel>> and ctx.get_parameter_source(self.name) in (<<sources>>,):
    count = <<count>>

    if count <<cmp>> self.<<api>>:
<<raise>>
"""

LENGTH = """\
if self.<<api>> is not None<<skip>>:
    count = 0 if value is <<sentinel>> else len(value)

    if count <<cmp>> self.<<api>>:
<<raise>>
"""


def option_check_unit(f: Feature, ops: list[Any], pristine: dict[str, str]) -> Unit:
    n_body = method_body_len(pristine[CORE], "Option", "process_value")
    sentinels = [n for n in ("UNSET", "None") if n == "None" or n in module_names(pristine[CORE])]
    error_classes = {f.op(o.on_error).error_class for o in ops}
    holes = [Hole("sentinel", sentinels, "module-level names in core.py that mark a missing value"),
             Hole("index", list(range(n_body + 1)),
                  f"every statement boundary in Option.process_value ({n_body} statements)")]
    for ec in sorted(error_classes):
        holes.insert(0, Hole(f"raise_{ec}", raise_candidates(ec, "option"), "click helpers that raise this error class"))

    def render(v: dict[str, Any]) -> list[Edit]:
        blocks = []
        for o in ops:
            fe = f.op(o.on_error)
            if o.op == "accumulate":
                api = _api_for(f, "accumulate.max_count", (o.param,))
                exprs = {"param.opts": fill(OPTS, who="self"), "count": "count", "limit": f"self.{api.name}"}
                r = fill(v[f"raise_{fe.error_class}"], msg=message_expr(f, fe.id, exprs))
                blocks.append(fill(ACCUMULATE, api=api.name, sentinel=v["sentinel"], sources=_explicit(o.count_sources),
                                   count="value" if o.policy == "count" else "len(value)",
                                   cmp=">" if o.inclusive else ">=", **{"raise": indent(r, 8)}))
            else:
                pr = o.predicate
                if pr.kind != "length" or pr.applies_to != "items":
                    raise Unbindable(f"validate {pr.kind} on an option: no binding")
                for side in ("min", "max"):
                    bound = getattr(pr, side)
                    if bound is None:
                        continue
                    api = _api_for(f, f"length.{side}", (o.param,))
                    incl = getattr(pr, f"{side}_inclusive")
                    cmp = ("<" if incl else "<=") if side == "min" else (">" if incl else ">=")
                    exprs = {"param.opts": fill(OPTS, who="self"), "count": "count", "limit": f"self.{api.name}",
                             "bound": f"self.{api.name}"}
                    r = fill(v[f"raise_{fe.error_class}"], msg=message_expr(f, fe.id, exprs))
                    skip = " and ctx.get_parameter_source(self.name) is not ParameterSource.DEFAULT" \
                        if pr.skip_when_default else ""
                    blocks.append(fill(LENGTH, api=api.name, sentinel=v["sentinel"], cmp=cmp, skip=skip,
                                       **{"raise": indent(r, 8)}))
        return [InsertInMethod(CORE, "per-option checks in Option.process_value", cls="Option", meth="process_value",
                               index=v["index"], source="\n".join(blocks))]
    return Unit(name="option-checks", ops=[o.id for o in ops], holes=holes, render=render)


# --- new_type: a ParamType subclass in types.py, re-exported from click ----------------------------


NUMBER_HELPERS = """\
_<<N>>_UNITS = <<units>>
_<<N>>_SEGMENT = re.compile(r"(<<digit>>+)(<<alts>>)"<<flags>>)


def _<<n>>_compact(value: <<rt>>) -> str:
    seconds = <<to_int>>

    if seconds == 0:
        return "0<<last>>"

    parts = []

    for unit, size in _<<N>>_UNITS:
        count, seconds = divmod(seconds, size)

        if count:
            parts.append(f"{count}{unit}")

    return "".join(parts)


def _<<n>>_parse(text: str) -> int | None:
    text = <<strip>>

    if not text:
        return None

    symbols = [unit for unit, _size in _<<N>>_UNITS]
    sizes = dict(_<<N>>_UNITS)
<<bare>>
    total, pos, last, seen = 0, 0, -1, set()

    while pos < len(text):
        match = _<<N>>_SEGMENT.match(text, pos)

        if match is None:
            return None

        index = symbols.index(match.group(2)<<lower>>)

<<order_checks>>        seen.add(index)
        last = index

        try:
            total += int(match.group(1)) * sizes[symbols[index]]
        except ValueError:
            return None

        pos = match.end()

    return total
"""

ORDER_CHECK = """\
        if index <= last:
            return None

"""

ONCE_CHECK = """\
        if index in seen:
            return None

"""

BARE = """
    if <<isdigit>>:
        try:
            return int(text) * sizes[<<bare_unit>>]
        except ValueError:
            return None
"""

TYPE_CLASS = """\
class <<Name>>(ParamType[<<rt>>]):
    \"\"\"<<doc>>

    .. versionadded:: 8.6
    \"\"\"

    name = <<name>>
<<class_attrs>>
    def __init__(self<<ctor_sig>>) -> None:
<<ctor_body>>

<<methods>>    def convert(self, value: t.Any, param: Parameter | None, ctx: Context | None) -> <<rt>>:
<<convert_body>>
        return result

    def __repr__(self) -> str:
        return <<Name_repr>>
"""


def new_type_unit(f: Feature, api: Any) -> Unit:
    name = api.name
    params = [p for p in f.command.params if p.type == name]
    pnames = {p.name for p in params}
    ops = [o for o in f.ops if getattr(o, "param", None) in pnames and o.op in ("parse", "validate", "transform")]
    order = {oid: i for i, oid in enumerate(__import__("repoforge.ir.validation", fromlist=["topo_order"])
                                               .topo_order(f))}
    ops.sort(key=lambda o: order[o.id])
    fail_classes = sorted({f.op(o.on_error).error_class for o in ops if o.on_error})
    holes = [Hole(f"raise_{ec}", raise_candidates(ec, "type"), "click helpers that raise this error class")
             for ec in fail_classes]
    n = name.lower()
    N = name.upper()
    nwu = [o for o in ops if o.op == "parse" and o.grammar.kind == "number_with_units"]
    kv = [o for o in ops if o.op == "parse" and o.grammar.kind == "key_value"]
    lst = [o for o in ops if o.op == "parse" and o.grammar.kind == "list_with_separator"]
    vm = [o for o in ops if o.op == "parse" and o.grammar.kind == "value_map"]  # v1.9 E5
    if len([x for x in (nwu, kv, vm) if x]) > 1 or len(vm) > 1:
        raise Unbindable("a type with two value grammars")
    timedelta_rt = bool(nwu) and nwu[0].grammar.result == "timedelta"
    rt = "timedelta" if timedelta_rt else ("int" if nwu or vm else ("tuple[str, str]" if kv else "str"))

    def render(v: dict[str, Any]) -> list[Edit]:
        helpers = ""
        imports = [AddImport(TYPES, "types.py imports re", statement="import re")]
        if timedelta_rt:
            imports.append(AddImport(TYPES, "types.py imports timedelta", statement="from datetime import timedelta"))
        convert: list[str] = []
        fields_raw = {"raw.repr": "repr(value)", "raw.str": "str(value)"}

        def fail(op: Any, exprs: dict[str, str]) -> str:
            fe = f.op(op.on_error)
            return fill(v[f"raise_{fe.error_class}"], msg=message_expr(f, fe.id, exprs))

        # pass-through convention + parse
        if nwu:
            g = nwu[0].grammar
            units = tuple((u, s) for u, s in g.units)
            alts = "|".join(sorted((u for u, _ in units), key=len, reverse=True))
            flags = []
            if g.ascii_digits_only:
                flags.append("re.ASCII")
            if not g.case_sensitive:
                flags.append("re.IGNORECASE")
            bare = ""
            if g.bare_number_unit is not None:
                isdigit = "text.isascii() and text.isdigit()" if g.ascii_digits_only else "text.isdigit()"
                bare = fill(BARE, isdigit=isdigit, bare_unit=repr(g.bare_number_unit))
            helpers = fill(NUMBER_HELPERS, N=N, n=n, units=repr(units), digit="[0-9]" if g.ascii_digits_only else r"\d",
                           alts=alts, flags=(", " + " | ".join(flags)) if flags else "", rt=rt,
                           to_int="int(value.total_seconds())" if timedelta_rt else "int(value)",
                           last=units[-1][0], strip="text.strip()" if g.strip else "text",
                           bare=bare, lower=".lower()" if not g.case_sensitive else "",
                           order_checks=(ORDER_CHECK if g.descending else "") + (ONCE_CHECK if g.each_once else ""))
            bad = fail(nwu[0], fields_raw)
            convert.append(f"if isinstance(value, {rt}):\n    result = value\nelse:")
            convert.append(f"    if not isinstance(value, str):\n{indent(bad, 8)}\n")
            convert.append(f"    seconds = _{n}_parse(value)\n\n    if seconds is None:\n{indent(bad, 8)}\n")
            if g.max_total is not None:
                convert.append(f"    if seconds > {g.max_total}:\n{indent(bad, 8)}\n")
            if timedelta_rt:
                convert.append(f"    try:\n        result = timedelta(seconds=seconds)\n    except OverflowError:\n"
                               f"{indent(bad, 8)}\n")
            else:
                convert.append("    result = seconds\n")
        elif kv:
            g = kv[0].grammar
            helpers = f"_{N}_KEY = re.compile({g.key_pattern!r})\n"
            bad = fail(kv[0], fields_raw)
            convert.append("if isinstance(value, tuple) and len(value) == 2:\n    return value  # type: ignore[return-value]\n")
            convert.append(f"if not isinstance(value, str):\n{indent(bad, 4)}\n")
            convert.append(f"text = {'value.strip()' if g.strip else 'value'}\n"
                           f"key, sep, rest = text.partition({g.separator!r})\n")
            convert.append(f"if not sep or _{N}_KEY.fullmatch(key) is None:\n{indent(bad, 4)}\n")
            convert.append("result = (key, rest)\n")
        elif vm:  # v1.9 E5: the table and a fold; the lookup is placed in op order below (after strip / lower)
            g = vm[0].grammar
            helpers = (f"_{N}_VALUES: dict[str, int] = {dict(g.entries)!r}\n\n\n"
                       f"def _{n}_fold(text: str) -> str:\n"
                       '    return "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in text)\n')
            convert.append("result = value\n")
        else:
            convert.append("result = value\n")

        compact = f"_{n}_compact" if nwu else "str"
        ctor_attr: dict[tuple[str, str], str] = {}
        for c in api.ctor:
            ctor_attr[tuple(c.binds.split("."))] = c.name  # type: ignore[index]
        for o in ops:
            if o.op == "parse" and o.grammar.kind == "value_map":
                g = o.grammar
                bad = fail(o, {"raw.repr": "repr(result)", "raw.str": "str(result)"})
                key = "result" if g.case_sensitive else f"_{n}_fold(result)"
                miss = f"result = {g.entries[0][1]!r}" if g.on_miss == "first" else bad
                convert.append(f"if isinstance(result, int) and not isinstance(result, bool):\n"
                               f"    if result not in _{N}_VALUES.values():\n{indent(bad, 8)}\n"
                               f"elif not isinstance(result, str):\n{indent(bad, 4)}\n"
                               f"elif {key} in _{N}_VALUES:\n    result = _{N}_VALUES[{key}]\n"
                               f"else:\n{indent(miss, 4)}\n")
                continue
            if o.op == "validate":
                pr = o.predicate
                if pr.kind == "range":
                    for side in ("min", "max"):
                        b = getattr(pr, side)
                        if b is None:
                            continue
                        attr = ctor_attr.get(("range", side))
                        bound = f"self.{attr}" if attr else (f"timedelta(seconds={b})" if timedelta_rt else repr(b))
                        incl = getattr(pr, f"{side}_inclusive")
                        cmp = ("<" if incl else "<=") if side == "min" else (">" if incl else ">=")
                        exprs = {**fields_raw, "value.compact": f"{compact}(result)", "bound.compact": f"{compact}({bound})",
                                 "value.str": "str(result)", "bound": f"str({bound})", "limit": f"str({bound})"}
                        guard = f"{bound} is not None and " if attr else ""
                        convert.append(f"if {guard}result {cmp} {bound}:\n{indent(fail(o, exprs), 4)}\n")
                elif pr.kind == "one_of":
                    exprs = {**fields_raw, "value.str": "str(result)", "choices": repr(", ".join(pr.values))}
                    vals = repr(tuple(pr.values))
                    test = f"result not in {vals}" if pr.case_sensitive else \
                        f"str(result).lower() not in {tuple(x.lower() for x in pr.values)!r}"
                    convert.append(f"if {test}:\n{indent(fail(o, exprs), 4)}\n")
                elif pr.kind == "regex":
                    exprs = {**fields_raw, "value.str": "str(result)"}
                    convert.append(f"if re.fullmatch({pr.pattern!r}, str(result)) is None:\n{indent(fail(o, exprs), 4)}\n")
                elif pr.kind == "suffix":  # v1.9 E6: str.endswith with the (ASCII-folded) suffixes
                    exprs = {**fields_raw, "value.str": "str(result)", "choices": repr(", ".join(pr.values)),
                             "choices.repr": repr(", ".join(repr(x) for x in pr.values))}
                    text = "result" if pr.case_sensitive else \
                        '"".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in result)'
                    vals = tuple(pr.values) if pr.case_sensitive else tuple(x.lower() for x in pr.values)
                    test = (f"any(suffix in text for suffix in {vals!r})" if pr.anywhere
                            else f"text.endswith({vals!r})")
                    if pr.dotless_ok:
                        test = f'"." not in result or {test}'
                    convert.append(f"text = {text}\n\nif not ({test}):\n{indent(fail(o, exprs), 4)}\n")
                else:
                    raise Unbindable(f"validate {pr.kind} inside a type")
            elif o.op == "transform":
                fn = o.fn
                if fn.kind in ("lower", "strip") and vm:  # v1.9 E5: a number passed through is not text
                    convert.append(f"if isinstance(result, str):\n    result = result.{fn.kind}()\n")
                elif fn.kind == "lower":
                    convert.append("result = result.lower()\n")
                elif fn.kind == "strip":
                    convert.append("result = result.strip()\n")
                else:
                    if fn.min is not None:
                        convert.append(f"result = max(result, {fn.min})\n")
                    if fn.max is not None:
                        convert.append(f"result = min(result, {fn.max})\n")

        class_attrs = ""
        methods = ""
        if lst:
            g = lst[0].grammar
            if set(g.sources) != {"env"}:
                raise Unbindable("list_with_separator outside the environment source")
            class_attrs = f"    envvar_list_splitter: t.ClassVar[str] = {g.separator!r}\n"
            split = ["items = rv.split(self.envvar_list_splitter)"]
            if g.strip_items:
                split.append("items = [item.strip() for item in items]")
            if g.drop_empty:
                split.append("items = [item for item in items if item]")
            split.append("return items")
            methods += ("    def split_envvar_value(self, rv: str) -> cabc.Sequence[str]:\n"
                        + indent("\n".join(split), 8) + "\n\n")
        ctor_sig = "".join(f", {c.name}: {rt} | None = None" for c in api.ctor)
        ctor_body = "\n".join(f"        self.{c.name} = {c.name}" for c in api.ctor) or "        pass"
        if api.info_dict and api.ctor:
            parts = ", ".join(f"{c.name}=None if self.{c.name} is None else {compact}(self.{c.name})"
                              if c.binds.startswith("range") else f"{c.name}=self.{c.name}" for c in api.ctor)
            methods += ("    def to_info_dict(self) -> ParamTypeInfoDict:\n"
                        "        info_dict = super().to_info_dict()\n"
                        f"        info_dict.update({parts})  # type: ignore[typeddict-item]\n"
                        "        return info_dict\n\n")
        if api.metavar:
            methods += ("    def get_metavar(self, param: Parameter, ctx: Context) -> str | None:\n"
                        f"        return {api.metavar!r}\n\n")
        cls = fill(TYPE_CLASS, Name=name, rt=rt, doc=(api.doc or name).strip().replace('"""', "'''"),
                   name=repr(api.value_type or n), class_attrs=class_attrs, ctor_sig=ctor_sig, ctor_body=ctor_body,
                   methods=methods, convert_body=indent("\n".join(convert), 8), Name_repr=repr(name))
        return [*imports,
                AddTopLevel(TYPES, f"class {name} (+ helpers) after DateTime", after_class="DateTime",
                            source=(helpers + "\n\n" if helpers else "") + cls),
                AddSortedReexport(INIT, f"click.{name} re-export", module="types", name=name)]
    return Unit(name=f"type:{name}", ops=[o.id for o in ops], holes=holes, render=render)


# --- the feature as a whole -------------------------------------------------------------------------


def units_for(f: Feature, pristine: dict[str, str], checkout: Any = None) -> tuple[list[Unit], list[dict[str, str]]]:
    """Binding units for every op and API item, plus the ops left unresolved (no binding).

    ``checkout`` (Phase 1): the target tree, used to probe whether the fixture can be declared there.
    """
    from repoforge.adapters.click_bindings import change_bindings as cb

    units: list[Unit] = []
    unresolved: list[dict[str, str]] = []
    covered: set[str] = set()

    def attempt(make: Callable[[], Unit]) -> None:
        try:
            u = make()
            units.append(u)
            covered.update(u.ops)
        except Unbindable as exc:
            unresolved.append({"binding": getattr(make, "__name__", "?"), "why": str(exc)})

    for a in f.api:
        if a.kind == "new_parameter" and a.owner == "Command":
            attempt(lambda a=a: command_api_unit(f, a, pristine))
        elif a.kind == "new_parameter":
            attempt(lambda a=a: api_param_unit(f, a))
        elif a.kind == "new_type":
            attempt(lambda a=a: new_type_unit(f, a))
        elif a.kind == "new_function" and a.returns is not None:
            attempt(lambda a=a: cb.message_method_unit(f, a, pristine, message_expr, Unit))
        elif a.kind == "new_function" and a.returns_help is not None:
            pass  # bound by help_units below
        else:
            unresolved.append({"binding": f"api:{a.name}", "why": "new_function has no click binding in Phase 0"})
    try:
        units.extend(cb.relax_units(f, pristine, checkout, Unit))
        units.extend(cb.default_units(f, pristine, Unit, Hole, fill))
    except cb.Unbindable as exc:
        unresolved.append({"binding": "fixture-declaration", "why": str(exc)})
    for kind in ("conflict", "require_together"):
        ops = f.ops_of(kind)
        if ops:
            attempt(lambda kind=kind, ops=ops: cross_check_unit(f, kind, ops, pristine))
    for o in f.ops:
        if cb.native(f, o):
            covered.add(o.id)
    per_option = [o for o in f.ops if ((o.op == "accumulate" and o.max_count is not None)
                                       or (o.op == "validate" and o.predicate.kind == "length"))
                  and f.param(o.param).type in ("str", "int", "bool")]
    if per_option:
        attempt(lambda: option_check_unit(f, per_option, pristine))
    try:
        units.extend(cb.conditional_units(f, pristine, Unit))
    except cb.Unbindable as exc:
        unresolved.append({"binding": "conditional-field", "why": str(exc)})
    helps = f.ops_of("help_fragment")
    if helps or any(a.kind == "new_function" and a.returns_help for a in f.api):
        try:
            units.extend(cb.help_units(f, pristine, Unit, Hole))
            covered.update(o.id for o in helps)
        except cb.Unbindable as exc:
            unresolved.append({"binding": "help", "why": str(exc)})
    acts = f.ops_of("activate")
    if acts:
        try:
            units.extend(cb.activate_units(f, pristine, acts, Unit))
            covered.update(o.id for o in acts)
        except cb.Unbindable as exc:
            unresolved.append({"binding": "activate", "why": str(exc)})
    decls = f.ops_of("declare_check")
    if decls:
        try:
            units.extend(cb.declare_units(f, pristine, decls, Unit, Hole, checkout))
            covered.update(o.id for o in decls)
        except cb.Unbindable as exc:
            unresolved.append({"binding": "declare_check", "why": str(exc)})
    try:  # Phase 2 Stage 5: in-family binding gaps
        units.extend(cb.argument_help_units(f, pristine, Unit, Hole))
        units.extend(cb.lenient_default_units(f, pristine, Unit))
    except cb.Unbindable as exc:
        unresolved.append({"binding": "stage5", "why": str(exc)})
    pops = f.ops_of("prompt")  # Phase 2 (Stage 5)
    if pops:
        try:
            units.extend(cb.prompt_units(f, pristine, pops, Unit))
            covered.update(o.id for o in pops)
        except cb.Unbindable as exc:
            unresolved.append({"binding": "prompt", "why": str(exc)})
    hops = f.ops_of("help_option")  # Phase 2 (Stage 4)
    if hops:
        try:
            units.extend(cb.help_option_units(f, pristine, hops, Unit, Hole))
            covered.update(o.id for o in hops)
        except cb.Unbindable as exc:
            unresolved.append({"binding": "help_option", "why": str(exc)})
    for o in f.ops_of("extension"):  # Phase 2 Stage 7: an extension package's click binding
        from repoforge.adapters.click_bindings import extensions as ext_bind
        from repoforge.ir import extensions as ir_ext

        try:
            units.extend(ext_bind.get(o.ext).units(f, pristine, checkout, o, ir_ext.get(o.ext).parse_args(o.args),
                                                   Unit, Hole))
            covered.add(o.id)
        except cb.Unbindable as exc:
            unresolved.append({"binding": f"extension:{o.ext}", "why": str(exc)})
    cfg = f.ops_of("config_lookup")  # v1.9 E1
    if cfg:
        from repoforge.adapters.click_bindings import v19

        try:
            units.extend(v19.config_lookup_units(f, pristine, cfg, Unit))
            covered.update(o.id for o in cfg)
        except v19.Unbindable as exc:
            unresolved.append({"binding": "config_lookup", "why": str(exc)})
    dr = f.ops_of("default_rule")  # v1.9 E3
    if dr:
        from repoforge.adapters.click_bindings import v19

        try:
            units.extend(v19.default_rule_units(f, pristine, dr, Unit))
            covered.update(o.id for o in dr)
        except v19.Unbindable as exc:
            unresolved.append({"binding": "default_rule", "why": str(exc)})
    merges = f.ops_of("merge")
    if merges:
        attempt(lambda: cb.merge_units(f, pristine, merges, Unit)[0])
    flipped = [o for o in f.ops if o.op == "resolve_precedence"
               and list(o.order) != [s for s in STANDARD if s in o.order]]
    if flipped:
        try:
            units.extend(cb.precedence_units(f, pristine, flipped, Unit, Hole))  # Phase 1: precedence as data
        except cb.Unbindable as exc:
            unresolved.append({"binding": "precedence", "why": str(exc)})
    for o in f.ops:
        if o.op == "resolve_precedence":
            covered.add(o.id)
        elif o.op in ("read_source", "record_state", "format_error"):
            covered.add(o.id)  # click's own sources / ctx.get_parameter_source / rendered by the failing op
    for o in f.ops:
        if o.id not in covered and not any(u["binding"] == f"op:{o.id}" for u in unresolved):
            unresolved.append({"binding": f"op:{o.id}", "why": f"no binding consumed {o.op} {o.id}"})
    return units, unresolved
