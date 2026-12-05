"""The help-record oracle (Phase 1, Stage 5): ``(left, right)`` of ``Parameter.get_help_record(ctx)``.

Pure Python, no CLI library. The record is assembled from the feature's ``help_fragment`` ops; a parameter no
fragment names has no modelled record. Line wrapping and columns are the formatter's (DECISIONS P1-D10).

Context settings the oracle reads (``HelpContext``): ``show_default`` (None / bool) and ``default_map``.
"""

from __future__ import annotations

import enum
import inspect
from dataclasses import dataclass, field
from typing import Any

from repoforge.ir import eras, extensions, render
from repoforge.ir.models import UNSET, Feature, ParamSpec

METAVAR = {"str": "TEXT", "int": "INTEGER", "float": "FLOAT", "bool": "BOOLEAN", "Path": "PATH"}


@dataclass(frozen=True)
class HelpContext:
    show_default: bool | None = None
    default_map: dict[str, Any] = field(default_factory=dict)
    defaults: dict[str, Any] = field(default_factory=dict)  # declared-default overrides (like Invocation.defaults)


def _frags(f: Feature, p: ParamSpec) -> list[Any]:
    return [o for o in f.ops if o.op == "help_fragment" and (not o.params or p.name in o.params)]


def has_record(f: Feature, p: ParamSpec) -> bool:
    return any(o.slot in ("names", "help", "extra") for o in _frags(f, p))


def _prefix(opt: str) -> str:
    if opt[:1].isalnum():
        return ""
    return opt[:2] if opt[1:2] == opt[:1] else opt[:1]


def join_options(opts: list[str], order: str) -> tuple[str, bool]:
    keyed = [(len(_prefix(o)), o) for o in opts]
    if order == "prefix":
        keyed = sorted(keyed, key=lambda x: x[0])
    any_slash = any(_prefix(o) == "/" for o in opts)
    return ", ".join(o for _, o in keyed), any_slash


def metavar(p: ParamSpec) -> str:
    if "metavar" in p.attrs:
        return str(p.attrs["metavar"])
    if p.kind == "argument":
        return p.name.upper()
    if p.type == "Choice":
        return "[" + "|".join(str(c) for c in p.type_args.get("choices", [])) + "]"
    return METAVAR.get(p.type, p.type.upper())


def is_bool_flag(p: ParamSpec) -> bool:
    return p.kind == "flag" and (not p.has_flag_value or isinstance(p.flag_value, bool))


def left(f: Feature, p: ParamSpec) -> str:
    if p.kind == "argument":
        return metavar(p)
    names = next((o for o in _frags(f, p) if o.slot == "names"), None)
    order = names.name_order if names is not None else "prefix"
    parts = []
    any_slash = False
    for group in (list(p.decls), list(p.secondary)):
        if not group:
            continue
        text, slash = join_options(group, order)
        any_slash = any_slash or slash
        if p.kind not in ("flag", "help", "exit") and not p.count:
            text += f" {metavar(p)}"
        parts.append(text)
    return ("; " if any_slash else " / ").join(parts)


def _help_text(f: Feature, p: ParamSpec) -> str:
    frag = next((o for o in _frags(f, p) if o.slot == "help"), None)
    text = p.attrs.get("help")
    if text is not None and (frag is None or frag.dedent):
        text = inspect.cleandoc(text)
    dep = p.attrs.get("deprecated")
    if dep:
        label = "(DEPRECATED)" if dep is True else f"(DEPRECATED: {dep})"
        sep = frag.label_separator if frag is not None else " "
        text = f"{text}{sep}{label}" if text is not None else label
    return text or ""


def _show_default(f: Feature, o: Any, p: ParamSpec, ctx: HelpContext) -> tuple[bool, bool]:
    """(show, show_is_str) by the fragment's settings precedence."""
    opt = p.attrs.get("show_default")
    if isinstance(opt, str):
        return True, True
    if eras.settings_combine(f, o) == "or":  # Phase 2: the 8.0 line ORs Option.show_default and Context.show_default
        return bool(opt) or bool(ctx.show_default), False
    for which in eras.settings_order(f, o):
        v = opt if which == "option" else ctx.show_default
        if v is not None:
            return bool(v), False
    return False, False


def _default_value(o: Any, p: ParamSpec, ctx: HelpContext) -> Any:
    if o.default_from == "default_map" and p.key in ctx.default_map:
        return ctx.default_map[p.key]
    v = ctx.defaults.get(p.name, p.default)
    if isinstance(v, str) and v == UNSET:  # no default declared: the kind's own value (as the interpreter)
        if p.multiple:
            return ()
        if p.kind == "flag":
            return False if is_bool_flag(p) else None
        if p.count:
            return 0
        return None
    return v


def _default_string(f: Feature, o: Any, p: ParamSpec, v: Any) -> str:
    r = eras.help_render(f, o)
    if isinstance(v, (list, tuple)):
        return ", ".join(str(x) for x in v)
    if isinstance(v, enum.Enum):
        return str(v.value) if r.get("enum") == "value" else v.name
    if is_bool_flag(p) and p.secondary:
        if r.get("bool_switch", "opt-name") == "opt-name":
            opt = (p.decls if v else p.secondary)[0]
            return opt[len(_prefix(opt)):]
        return str(v)
    if is_bool_flag(p) and not p.secondary and not v and r.get("bool_flag_false", "hidden") == "hidden":
        return ""
    if isinstance(v, str) and v == "":
        return '""' if r.get("empty_string", "quoted") == "quoted" else ""
    return render.text(v)


def _attr(p: ParamSpec, name: str) -> Any:
    if name in p.attrs:
        return p.attrs[name]
    if name in p.api_args:
        return p.api_args[name]
    return getattr(p, name, None)


def _when(o: Any, p: ParamSpec, ctx: HelpContext) -> bool:
    for w in o.when:
        v = _attr(p, w.attr) if w.attr else getattr(ctx, w.ctx, None)
        if bool(v) != w.truthy:
            return False
    return True


def right(f: Feature, p: ParamSpec, ctx: HelpContext) -> str:
    text = _help_text(f, p)
    extras: list[str] = []
    slots: list[str] = []  # Phase 2 Stage 7: which kind of item each extra is (extension items are placed by it)
    exts = extensions.ops_of(f, p)
    for o in _frags(f, p):
        if o.slot != "extra" or not _when(o, p, ctx):
            continue
        n = len(extras)
        if o.key == "envvar":
            if _attr(p, "show_envvar") and p.envvar:  # Phase 3: a new-API show_envvar keyword counts too
                extras.append(o.template.format(value=p.envvar))
        elif o.key == "attr":
            v = _attr(p, o.attr)
            if v is not None and v is not False:
                extras.append(o.template.format(value=v))
        elif o.key == "required":
            if p.attrs.get("required"):
                extras.append(o.template.format(value="required"))
        elif o.key == "default":
            show, is_str = _show_default(f, o, p, ctx)
            overridden = p.name in ctx.defaults or (o.default_from == "default_map" and p.key in ctx.default_map)
            owned = next((x for x in exts if x[0].owns_default(p, x[2])), None) if not overridden else None
            v = _default_value(o, p, ctx)
            unset = isinstance(v, str) and v == UNSET
            if is_str:
                s = f"({p.attrs['show_default']})"
            elif show and owned is not None:  # Phase 2 Stage 7: an extension's declared default (e.g. a callable)
                s = owned[0].default_text(f, p, ctx, owned[2]) or ""
            elif show and v is not None and not unset:
                s = _default_string(f, o, p, v)
            else:
                s = ""
            if s:
                extras.append(o.template.format(value=s))
        slots += [o.key] * (len(extras) - n)
    for ext, _o, a in exts:  # library order: envvar, default, <extension items>, required
        for _slot, item in ext.help_items(f, p, ctx, a):
            at = slots.index("required") if "required" in slots else len(extras)
            extras.insert(at, item)
            slots.insert(at, _slot)
    if extras:
        joined = "; ".join(extras)
        return f"{text}  [{joined}]" if text else f"[{joined}]"
    return text


def help_option_record(f: Feature) -> tuple[str, str] | None:
    """Phase 2 (Stage 4): the implicit help option's record, or None when the command has none."""
    from repoforge.ir.interpreter import help_names

    names = help_names(f)
    if not names:
        return None
    op = next((o for o in f.ops if o.op == "help_option"), None)
    text, _ = join_options(names, "prefix")
    return text, (op.help if op is not None else "Show this message and exit.")


def help_names_ordered(f: Feature) -> bool:
    """Is the implicit help option's left part determined? Under the era rule "set" the names come from a set, so
    two names with the same prefix length have no fixed order."""
    from repoforge.ir.interpreter import help_names

    op = next((o for o in f.ops if o.op == "help_option"), None)
    order = (op.names_order if op is not None and op.names_order else None) or eras.baseline(f).help_names_order
    if order == "declaration":
        return True
    lens = [len(_prefix(n)) for n in help_names(f)]
    return len(lens) == len(set(lens))


def help_record(f: Feature, name: str, ctx: HelpContext) -> tuple[str, str] | None:
    from repoforge.ir.interpreter import HELP

    if name == HELP:
        return help_option_record(f)
    p = f.param(name)
    if p.kind in ("help", "exit"):
        text, _ = join_options(list(p.decls), "prefix")
        default = "Show this message and exit." if p.kind == "help" else ""
        return text, str(p.attrs.get("help", default))
    if p.attrs.get("hidden") and any(o.slot == "hidden" for o in _frags(f, p)):
        return None
    return left(f, p), right(f, p, ctx)
