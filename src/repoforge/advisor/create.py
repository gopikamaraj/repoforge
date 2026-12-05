"""Phase 5: candidate kinds that create code, generated from the spec's own declarations; and bundles.

Phase 4's templates only change code that exists (a condition, a name, a call). A spec that declares a new keyword
(``api: new_parameter``) needs code that does not exist yet: the keyword, the attribute that stores it, the check that
reads it and the help item that shows it. These kinds are generated from what the spec declares (the keyword's owner,
name, value type and default; the validate op's bound and inclusivity; the error's message template and fields; the help
fragment's template) and never from upstream code. The repository adapter supplies only conventions: the annotation and
default for a value type, the info-dict method, the expressions for message fields, the raise forms of an error class.

Kinds (``KINDS``), each a candidate with a stable id like Phase 4's:

  new-kwarg     the keyword on the owner's ``__init__`` (before ``**kwargs``), ``self.<name> = <name>`` (after
                ``super().__init__``, or at the start), and the info-dict entry when the spec asks for it: one candidate
  class-attr    ``<name> = <default>`` in a class body (the owner or a base class), so code in a base method can read it
  module-const  ``<NAME> = <literal>`` after the module's imports (a message template the spec declares)
  check-attr    ``if <attr is set> and <value> <cmp> <attr>: raise <Error>(<message>)`` at a located position
  transform-attr ``if <attr is set> and isinstance(<value>, <type>): <value> = <fn>(<value>)`` (lower, strip, clamp)
  help-append   ``if <attr is set>: <list>.append(<template>.format(value=<attr>))`` where a list of help items is in scope
  reorder       swap two adjacent sibling ``if`` blocks with the same test (source precedence: env / config / default)

Every candidate's fills are plain strings holding everything its text depends on, so its id (a hash of position,
kind and fills) identifies its edit, and replay regenerates it with no spec-side state.

Bundles: ``merge`` combines candidates by their line hunks against the pristine files. Hunks that overlap make the
bundle invalid; insertions at the same line keep the bundle's order. A bundle is a candidate whose parts are candidates
(``Candidate.parts``), so a decision log records every part, and ``bundle_id`` is a hash of the part ids in order.
"""

from __future__ import annotations

import ast
import difflib
import hashlib
from dataclasses import dataclass, field
from typing import Any

from repoforge.advisor.candidates import Func, Index, Position, Site, pid, positions, sid, words

KINDS = ("new-kwarg", "class-attr", "module-const", "check-attr", "transform-attr", "help-append", "reorder")
PART_ONLY = ("new-kwarg", "class-attr", "module-const", "check-attr", "transform-attr", "help-append")

CHECK_AT = {"before-return": 0, "body-end": 1, "after-loop": 2, "stmt": 3, "literal-stmt": 3, "if-condition": 3,
            "body-start": 4}  # where a check can go, in the generator's order of preference


# --- the spec's declarations -----------------------------------------------------------------------------------------


@dataclass
class Kwarg:
    owner: str  # class name
    name: str
    annotation: str
    default: str
    info: bool  # the spec asks for the info-dict entry


@dataclass
class Check:
    op: str  # the validate op id
    attr: str  # the keyword it reads
    owner: str
    compare: str  # the test, with V for the value and A for the attribute: "V > A", "len(V) < A"
    count: str  # the count expression with V ("len(V)" or "V")
    template: str
    fields: dict[str, str]  # alias -> field key
    error_class: str


@dataclass
class Transform:
    op: str
    attr: str
    owner: str
    gate: str  # with A for the attribute: "A" for a bool keyword, "A is not None" otherwise
    guard: str  # with V: "isinstance(V, str)"
    expr: str  # with V and A: "V.strip()", "min(V, 10)"


@dataclass
class Help:
    op: str
    attr: str
    owner: str
    template: str


@dataclass
class Decls:
    kwargs: list[Kwarg] = field(default_factory=list)
    checks: list[Check] = field(default_factory=list)
    helps: list[Help] = field(default_factory=list)
    transforms: list[Transform] = field(default_factory=list)
    messages: list[tuple[str, str]] = field(default_factory=list)  # (format_error op id, template)
    precedence: bool = False  # the spec has a resolve_precedence op

    def any(self) -> bool:
        return bool(self.kwargs)


def declarations(feature: Any, adapter: Any) -> Decls:
    """What the spec declares that code must create (keywords, checks reading them, help items, messages)."""
    d = Decls()
    owners: dict[str, str] = {}
    for a in getattr(feature, "api", None) or []:
        if a.kind != "new_parameter" or a.owner == "Command":
            continue
        ann, dflt = adapter.annotation(a.value_type, a.binds)
        d.kwargs.append(Kwarg(a.owner, a.name, ann, dflt, bool(getattr(a, "info_dict", False))))
        owners[a.name] = a.owner
    by_param: dict[str, list[str]] = {}
    # SG2-D15: a command-level keyword owned by another class (a context setting) applies to every parameter
    shared = [k for k in (getattr(feature.command, "api_args", None) or {}) if k in owners]
    for p in feature.command.params:
        by_param[p.name] = [k for k in (p.api_args or {}) if k in owners] or shared
    ops = {o.id: o for o in feature.ops}
    for o in feature.ops:
        if o.op == "format_error":
            d.messages.append((o.id, o.template))
        if o.op == "resolve_precedence":
            d.precedence = True
        if o.op == "validate" and o.predicate.kind in ("range", "length") and by_param.get(o.param):
            pr = o.predicate
            fe = ops.get(o.on_error)
            if fe is None:
                continue
            for side in ("min", "max"):
                bound = getattr(pr, side, None)
                if bound is None:
                    continue
                attr = _attr_for(feature, o.param, by_param[o.param], side, bound, owners)
                if attr is None:
                    continue
                incl = getattr(pr, f"{side}_inclusive", True)
                cmp = ("<" if incl else "<=") if side == "min" else (">" if incl else ">=")
                v = "len(V)" if pr.kind == "length" else "V"
                d.checks.append(Check(o.id, attr, owners[attr], f"{v} {cmp} A", v, fe.template, dict(fe.fields),
                                      fe.error_class))
        if o.op == "validate" and o.predicate.kind == "regex" and by_param.get(o.param) and o.on_error in ops:
            # the value must match the keyword's pattern (the whole value, as the interpreter's fullmatch)
            keys = by_param[o.param]
            p = next(x for x in feature.command.params if x.name == o.param)
            attr = next((k for k in keys if (p.api_args or {}).get(k) == o.predicate.pattern),
                        keys[0] if len(keys) == 1 else None)
            fe = ops[o.on_error]
            check = Check(o.id, attr, owners.get(attr, ""), "re.fullmatch(A, str(V)) is None", "V", fe.template,
                          dict(fe.fields), fe.error_class) if attr else None
            if check and not any((c.attr, c.compare, c.template) == (check.attr, check.compare, check.template)
                                 for c in d.checks):  # one check serves every parameter with the same keyword
                d.checks.append(check)
        if o.op == "transform" and by_param.get(o.param):
            keys = by_param[o.param]
            types = {a.name: a.value_type for a in feature.api if a.kind == "new_parameter"}
            attr = next((k for k in keys if types.get(k) == "bool"), keys[0] if len(keys) == 1 else None)
            fn = o.fn
            if attr is not None:
                gate = "A" if types.get(attr) == "bool" else "A is not None"
                if fn.kind in ("lower", "strip"):
                    d.transforms.append(Transform(o.id, attr, owners[attr], gate, "isinstance(V, str)",
                                                  f"V.{fn.kind}()"))
                elif fn.kind == "clamp":
                    e = "V"
                    if fn.max is not None:
                        e = f"min({e}, {fn.max})"
                    if fn.min is not None:
                        e = f"max({e}, {fn.min})"
                    d.transforms.append(Transform(o.id, attr, owners[attr], gate,
                                                  "isinstance(V, int) and not isinstance(V, bool)", e))
        if o.op == "help_fragment" and getattr(o, "slot", None) == "extra" and getattr(o, "key", None) == "attr" \
                and getattr(o, "attr", None) in owners:
            d.helps.append(Help(o.id, o.attr, owners[o.attr], o.template))
    return d


def _attr_for(feature: Any, param: str, keys: list[str], side: str, bound: Any, owners: dict[str, str]) -> str | None:
    """The new keyword a validate bound reads: the one that binds ``length.<side>``, else the keyword whose value on
    the parameter equals the bound."""
    for a in feature.api:
        if a.kind == "new_parameter" and a.name in keys and a.binds == f"length.{side}":
            return a.name
    p = next(x for x in feature.command.params if x.name == param)
    for k in keys:
        if (p.api_args or {}).get(k) == bound:
            return k
    return keys[0] if len(keys) == 1 else None


# --- generation ------------------------------------------------------------------------------------------------------


def _cid(position: str, kind: str, fills: dict[str, str]) -> str:
    from repoforge.advisor.templates import cand_id

    return cand_id(position, kind, fills)


def _class_key(index: Index, name: str) -> str | None:
    keys = index.class_names.get(name) or []
    return keys[0] if keys else None


def _init_of(index: Index, owner: str) -> Func | None:
    ck = _class_key(index, owner)
    if ck is None:
        return None
    k = index.member(ck, "__init__")
    return index.funcs.get(k)


def _has_param(f: Func, name: str) -> bool:
    a = f.node.args
    return any(x.arg == name for x in a.posonlyargs + a.args + a.kwonlyargs)


TYPE_CHECK_AT = {"stmt": 0, "literal-stmt": 0, "if-condition": 1, "body-start": 2, "before-return": 3, "body-end": 4,
                 "after-loop": 4}  # SG2-D14: in a type's own method, the input is checked early, before conversion


def _check_rank(index: Index, f: Func, owner: str, pos: Any, body: tuple[int, int] | None) -> Any:
    """A check's position rank. Unchanged for parameter sites. For a type-owned keyword in the type's own method
    (SG2-D14): top-level positions first (a check inside one branch would skip the others), then positions after
    the body's first line (a transform of the same input goes at the body start, and the IR runs it first), then
    early ones."""
    if not _owner_first(index, f, owner):
        return CHECK_AT[pos.kind]
    indent, line = body if body is not None else (None, None)
    return (0 if indent is None or pos.indent == indent else 1, 1 if pos.line == line else 0,
            TYPE_CHECK_AT.get(pos.kind, 5))


def _type_owned(owner: str) -> bool:
    """The keyword belongs to a builtin parameter *type* class (e.g. ``Path``), not to a parameter class (SG2-D9)."""
    from repoforge.ir.models import BUILTIN_TYPES

    return owner in BUILTIN_TYPES


def _attr_expr(index: Index, f: Func, attr: str, owner: str, adapter: Any = None) -> str:
    """How code at site ``f`` reads the keyword's attribute. In the owner's class (or a subclass): ``self.<attr>``.
    Elsewhere, through the adapter's way to reach the owner from the site (SG2-D9, SG2-D15: a parameter's type, the
    context), else ``getattr(self, <attr>, None)`` as before."""
    if _inherits(index, f, owner):
        return f"self.{attr}"
    base = adapter.owner_access(owner) if adapter is not None and hasattr(adapter, "owner_access") else None
    if base:
        return f"getattr({base}, {attr!r}, None)"
    return f"getattr(self, {attr!r}, None)"


def _reachable(expr: str, names: list[str]) -> bool:
    """Every lower-case free name in ``expr`` (other than ``self``) is in scope at the site."""
    try:
        tree = ast.parse(expr)
    except SyntaxError:
        return False
    free = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)
            and n.id[:1].islower() and n.id not in ("self", "getattr", "isinstance", "len", "min", "max", "str")}
    return free <= set(names)


def _owner_first(index: Index, f: Func, owner: str) -> bool:
    """A type-owned keyword's code goes first in the type's own methods (``Path.convert``)."""
    return _type_owned(owner) and _inherits(index, f, owner)


def _inherits(index: Index, f: Func, owner: str) -> bool:
    """The site's class is the owner or one of its subclasses (so ``self.<attr>`` always exists there)."""
    ck = _class_key(index, owner)
    return f.cls is not None and ck is not None and ck in index.mro(f.cls)


def generate(index: Index, sites: list[Site], decls: Decls, adapter: Any, *, values: int = 3) -> list[Any]:
    """Every create-kind candidate for the spec (described, not applied), in the generator's order."""
    from repoforge.advisor.templates import Candidate, scope_at

    out: list[Any] = []
    # new-kwarg: one candidate per (keyword, where the attribute is stored)
    for k in decls.kwargs:
        f = _init_of(index, k.owner)
        if f is None or _has_param(f, k.name):
            continue
        site = Site(sid(f.path, f.qualname), f.path, f.qualname, "def", f.start, 0, 0.0, "", "new keyword")
        pos = {p.kind: p for p in positions(index, site)}
        info_m, info_v = adapter.info_method()
        for vi, store in enumerate(("after-super-init", "body-start")):
            if store not in pos:
                continue
            fills = {"name": k.name, "annotation": k.annotation, "default": k.default, "store": store,
                     "info_method": info_m if k.info else "", "info_var": info_v if k.info else ""}
            out.append(Candidate(_cid(pos[store].id, "new-kwarg", fills), site.id, pos[store].id, "new-kwarg", fills,
                                 f.path, f.key, pos[store].line, rank=(0, 0, vi, pos[store].line),
                                 snippet=f"{k.owner}.__init__ gains {k.name}"))
    # class-attr: the keyword's default as a class attribute, on the owner and its bases
    for k in decls.kwargs:
        ck = _class_key(index, k.owner)
        if ck is None:
            continue
        for bi, c in enumerate(index.mro(ck)):
            cf = index.funcs.get(c)
            if cf is None or any(isinstance(n, (ast.Assign, ast.AnnAssign)) and _target(n) == k.name
                                 for n in cf.node.body):
                continue
            body = [n for n in cf.node.body if not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))]
            line = (body[0] if body else cf.node.body[-1]).lineno
            p_id = pid(cf.path, cf.qualname, "class-attr-new", line)
            fills = {"name": k.name, "value": k.default, "cls": cf.qualname}
            out.append(Candidate(_cid(p_id, "class-attr", fills), sid(cf.path, cf.qualname), p_id, "class-attr",
                                 fills, cf.path, cf.key, line, rank=(0, 3, bi, line), snippet=f"class {cf.qualname}"))
    # module-const: each message template the spec declares, in the owner's module
    paths = list(dict.fromkeys(f.path for k in decls.kwargs if (f := _init_of(index, k.owner)) is not None))
    for path in paths:
        try:
            tree = ast.parse(index.files[path])
        except SyntaxError:
            continue
        last = max((n.end_lineno for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))), default=0)
        for mi, (op, tpl) in enumerate(decls.messages):
            p_id = pid(path, "<module>", "module-const", last + 1)
            fills = {"name": f"_{op.upper()}", "value": repr(tpl)}
            out.append(Candidate(_cid(p_id, "module-const", fills), sid(path, "<module>"), p_id, "module-const",
                                 fills, path, "", last + 1, rank=(0, 4, mi, last), snippet=f"{path} constants"))
    # check-attr and help-append at the located sites: the sites of the op's own family first (its entry symbols, in
    # the adapter's order), then the rest in locate order
    def family_order(op: str) -> dict[str, int]:
        keys: list[str] = []
        for sym in (adapter.op_entries(op) if hasattr(adapter, "op_entries") else []):
            keys += [k for k in index.resolve(sym) if k not in keys]
        return {k: i for i, k in enumerate(keys)}

    v_order, h_order = family_order("validate"), family_order("help_fragment")
    t_order = family_order("transform")

    def site_rank(order: dict[str, int], si: int, key: str) -> int:
        return order[key] if key in order else len(order) + si

    for si, site in enumerate(sites):
        f = index.funcs.get(site.key)
        if f is None or f.kind != "def" or f.cls is None:
            continue
        site_positions = positions(index, site)
        start = next((p for p in site_positions if p.kind == "body-start"), None)
        body_indent = (start.indent, start.line) if start is not None else None
        for pos in site_positions:
            scope = scope_at(index, f, pos.line)
            for ch in decls.checks:
                if pos.kind not in CHECK_AT:
                    continue
                if not _reachable(_attr_expr(index, f, ch.attr, ch.owner, adapter), scope.names):
                    continue
                for vi, v in enumerate(_values(scope.names, pos)[:values]):
                    where = "type" if _owner_first(index, f, ch.owner) else "parameter"
                    for ri, form in enumerate(_raise_forms(adapter, ch.error_class, where, scope.names)):
                        fills = check_fills(index, f, ch, v, form, adapter, where)
                        if fills is None:
                            continue
                        out.append(Candidate(_cid(pos.id, "check-attr", fills), site.id, pos.id, "check-attr", fills,
                                             f.path, f.key, pos.line, rank=(-1 if _owner_first(index, f, ch.owner)
                                                                            else site_rank(v_order, si, f.key),
                                                                            _check_rank(index, f, ch.owner, pos,
                                                                                        body_indent),
                                                                            vi * 2 + ri, pos.line),
                                             snippet=pos.snippet))
            for tr in decls.transforms:
                if pos.kind not in CHECK_AT:
                    continue
                attr = _attr_expr(index, f, tr.attr, tr.owner, adapter)
                if not _reachable(attr, scope.names):
                    continue
                for vi, v in enumerate(_values(scope.names, pos)[:values]):
                    fills = {"op": tr.op, "gate": tr.gate.replace("A", attr), "guard": tr.guard.replace("V", v),
                             "var": v, "expr": tr.expr.replace("V", v).replace("A", attr)}
                    out.append(Candidate(_cid(pos.id, "transform-attr", fills), site.id, pos.id, "transform-attr",
                                         fills, f.path, f.key, pos.line,
                                         rank=(-1 if _owner_first(index, f, tr.owner) else site_rank(t_order, si, f.key),
                                               _T_AT.get(pos.kind, 5), vi, pos.line),
                                         snippet=pos.snippet))
            for hp in decls.helps:
                if pos.kind not in CHECK_AT:
                    continue
                for li, lst in enumerate(scope.lists):
                    attr = _attr_expr(index, f, hp.attr, hp.owner, adapter)
                    if not _reachable(attr, scope.names):
                        continue
                    fills = {"op": hp.op, "list": lst, "gate": f"{attr} is not None",
                             "item": f"{hp.template!r}.format(value={attr})"}
                    near = 0 if lst in pos.snippet and ".append" not in pos.snippet else 1
                    out.append(Candidate(_cid(pos.id, "help-append", fills), site.id, pos.id, "help-append", fills,
                                         f.path, f.key, pos.line, rank=(site_rank(h_order, si, f.key), near, li,
                                                                        pos.line), snippet=pos.snippet))
    # reorder: adjacent sibling ifs with the same test, at the located sites (source precedence)
    if decls.precedence:
        for si, site in enumerate(sites):
            f = index.funcs.get(site.key)
            if f is None or f.kind != "def":
                continue
            for a, b in same_test_pairs(f):
                p_id = pid(f.path, f.qualname, "reorder", a.lineno)
                fills = {"first": str(a.lineno), "second": str(b.lineno), "test": ast.unparse(a.test)}
                out.append(Candidate(_cid(p_id, "reorder", fills), site.id, p_id, "reorder", fills, f.path, f.key,
                                     a.lineno, rank=(si, 1, 0, a.lineno), snippet=f"if {fills['test']}: (2 blocks)"))
    kind_order = {k: i for i, k in enumerate(KINDS)}
    out.sort(key=lambda c: (kind_order[c.template], c.rank, c.id))  # each kind in its own generator order
    return out


_T_AT = {"body-start": 0, "stmt": 1, "literal-stmt": 1, "if-condition": 1, "before-return": 2, "body-end": 3,
         "after-loop": 3}  # a transform goes before the value is used: the start of the function first


def _target(n: ast.AST) -> str | None:
    t = n.targets[0] if isinstance(n, ast.Assign) else n.target
    return t.id if isinstance(t, ast.Name) else None


def _values(names: list[str], pos: Position) -> list[str]:
    """Value names for a check: the name a ``return`` returns first, then names that say value, then the rest."""
    ret = pos.detail.get("value") if pos.kind == "before-return" else None
    order = sorted(names, key=lambda n: (n != ret, "value" not in n and n not in ("rv", "val"), names.index(n)))
    return [n for n in order if n not in ("ctx", "self", "cls")]


def _accepts_where(fn: Any) -> bool:
    import inspect

    try:
        return "where" in inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return False


def _raise_forms(adapter: Any, error_class: str, where: str, names: list[str]) -> list[str]:
    """The adapter's raise forms for the site (SG2-D13). A form whose lower-case free names (other than ``self``) are
    not in scope at the site is skipped: it could only raise ``NameError``."""
    forms = adapter.raise_forms(error_class, where=where) if _accepts_where(adapter.raise_forms)         else adapter.raise_forms(error_class)
    if where == "parameter":
        return forms  # unchanged for parameter sites (Phase 5's candidates)
    out = []
    for form in forms:
        try:
            tree = ast.parse(form.replace("<<msg>>", "''"))
        except SyntaxError:
            continue
        free = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)
                and n.id[:1].islower() and n.id != "self"}
        if free <= set(names):
            out.append(form)
    return out


def check_fills(index: Index, f: Func, ch: Check, value: str, form: str, adapter: Any,
                where: str = "parameter") -> dict[str, str] | None:
    attr = _attr_expr(index, f, ch.attr, ch.owner, adapter)
    read = attr if attr.startswith("getattr(") and not attr.startswith("getattr(self,") else f"self.{ch.attr}"
    gate = f"{attr} is not None and {value} is not None"
    test = ch.compare.replace("V", value).replace("A", read)
    args = []
    for alias, key in ch.fields.items():
        e = adapter.message_field(key, value=value, attr=read, count=ch.count.replace("V", value), where=where)             if where != "parameter" and _accepts_where(adapter.message_field) else             adapter.message_field(key, value=value, attr=read, count=ch.count.replace("V", value))
        if e is None:
            return None
        args.append(f"{alias}={e}")
    msg = f"{ch.template!r}.format({', '.join(args)})" if args else repr(ch.template)
    return {"op": ch.op, "gate": gate, "test": test, "raise": form.replace("<<msg>>", msg)}


def same_test_pairs(f: Func) -> list[tuple[ast.If, ast.If]]:
    out = []
    for n in ast.walk(f.node):
        body = getattr(n, "body", None)
        for blk in (body, getattr(n, "orelse", None)):
            if not isinstance(blk, list):
                continue
            for a, b in zip(blk, blk[1:]):
                if isinstance(a, ast.If) and isinstance(b, ast.If) and not a.orelse and not b.orelse \
                        and ast.dump(a.test) == ast.dump(b.test):
                    out.append((a, b))
    return out


# --- application -----------------------------------------------------------------------------------------------------


def _lines(src: str) -> list[str]:
    return src.split("\n")


def _insert(src: str, line: int, block: str, indent: int) -> str:
    lines = _lines(src)
    pad = " " * indent
    new = [pad + ln if ln.strip() else ln for ln in block.split("\n")]
    return "\n".join(lines[:line - 1] + new + lines[line - 1:])


def apply(index: Index, kind: str, src: str, f: Func | None, pos: Position | None, fills: dict[str, str]) -> str | None:
    """The module with the create-kind edit applied, or None when it does not apply."""
    if kind == "check-attr":
        from repoforge.advisor.templates import with_imports

        block = f"if {fills['gate']} and {fills['test']}:\n    {fills['raise']}"
        new = _insert(src, pos.line, block, pos.indent)
        return with_imports(new, "re.fullmatch") if "re.fullmatch(" in fills["test"] else new
    if kind == "transform-attr":
        block = f"if {fills['gate']} and {fills['guard']}:" + "\n" + f"    {fills['var']} = {fills['expr']}"
        return _insert(src, pos.line, block, pos.indent)
    if kind == "help-append":
        block = f"if {fills['gate']}:\n    {fills['list']}.append({fills['item']})"
        return _insert(src, pos.line, block, pos.indent)
    if kind == "module-const":
        return _insert(src, int(pos.line), f"{fills['name']} = {fills['value']}", 0)
    if kind == "class-attr":
        body = [n for n in f.node.body if not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))]
        anchor = body[0] if body else f.node.body[-1]
        return _insert(src, anchor.lineno, f"{fills['name']} = {fills['value']}\n", anchor.col_offset)
    if kind == "reorder":
        a = next((n for n in ast.walk(f.node) if isinstance(n, ast.If) and n.lineno == int(fills["first"])), None)
        b = next((n for n in ast.walk(f.node) if isinstance(n, ast.If) and n.lineno == int(fills["second"])), None)
        if a is None or b is None:
            return None
        lines = _lines(src)
        ta = lines[a.lineno - 1:a.end_lineno]
        tb = lines[b.lineno - 1:b.end_lineno]
        gap = lines[a.end_lineno:b.lineno - 1]
        return "\n".join(lines[:a.lineno - 1] + tb + gap + ta + lines[b.end_lineno:])
    if kind == "new-kwarg":
        return _apply_kwarg(index, src, f, fills)
    return None


def _apply_kwarg(index: Index, src: str, f: Func, fills: dict[str, str]) -> str | None:
    node = f.node
    n = fills["name"]
    param = f"{n}: {fills['annotation']} = {fills['default']}"
    edits: list[tuple[int, int, str]] = []  # (line, col or -1 for a whole-line insertion before, text)
    lines = _lines(src)
    kw = node.args.kwarg
    if kw is not None:
        line = lines[kw.lineno - 1]
        star = line.rfind("**", 0, kw.col_offset + 1)
        if star < 0:
            return None
        if line[:star].strip() == "":  # ``**attrs`` on its own line: a new line before it
            edits.append((kw.lineno, -1, " " * star + param + ","))
        else:
            edits.append((kw.lineno, star, param + ", "))
    else:
        last = (node.args.kwonlyargs or node.args.args)[-1]
        d = (node.args.kw_defaults[-1] if node.args.kwonlyargs else
             (node.args.defaults[-1] if node.args.defaults else None))
        end = d if d is not None else last
        tail = lines[end.end_lineno - 1][end.end_col_offset:]
        if tail.strip() == "," and lines[last.lineno - 1][:last.col_offset].strip() == "":
            # one parameter per line, with a trailing comma: the keyword on a line of its own after it
            edits.append((end.end_lineno + 1, -1, " " * last.col_offset + param + ","))
        else:
            edits.append((end.end_lineno, end.end_col_offset, ", " + param))
    # the attribute
    body = [x for x in node.body if not (isinstance(x, ast.Expr) and isinstance(x.value, ast.Constant))] or node.body
    store_line, indent = body[0].lineno, body[0].col_offset
    if fills["store"] == "after-super-init":
        sup = next((x for x in body if isinstance(x, ast.Expr) and isinstance(x.value, ast.Call)
                    and isinstance(x.value.func, ast.Attribute) and x.value.func.attr == "__init__"
                    and isinstance(x.value.func.value, ast.Call)
                    and getattr(x.value.func.value.func, "id", "") == "super"), None)
        if sup is None:
            return None
        store_line, indent = sup.end_lineno + 1, sup.col_offset
    edits.append((store_line, -1, f"{' ' * indent}self.{n} = {n}"))
    # the info-dict entry, before the info method's last return
    if fills.get("info_method"):
        k = index.method(f.cls, fills["info_method"]) if f.cls else None  # the owner's, or inherited
        im = index.funcs.get(k) if k else None
        if im is None or im.path != f.path:
            return None
        ret = [x for x in im.node.body if isinstance(x, ast.Return)]
        if not ret:
            return None
        r = ret[-1]
        v = fills["info_var"]
        pad = " " * r.col_offset
        get = f"self.{n}" if im.cls == f.cls else f"getattr(self, {n!r}, None)"  # a base class's method
        edits.append((r.lineno, -1, f"{pad}if {get} is not None:\n{pad}    {v}[{n!r}] = {get}\n"))
    for line, col, text in sorted(edits, key=lambda e: (e[0], e[1]), reverse=True):
        if col < 0:
            lines[line - 1:line - 1] = text.split("\n")
        else:
            s = lines[line - 1]
            lines[line - 1] = s[:col] + text + s[col:]
    return "\n".join(lines)


def materialize(index: Index, cand: Any) -> Any:
    """Apply a create-kind candidate (None when it does not apply or does not parse)."""
    from repoforge.advisor.templates import parses

    if cand.new_source is not None:
        return cand
    src = index.files[cand.path]
    f = index.funcs.get(cand.func) if cand.func else None
    pos = None
    if cand.template in ("check-attr", "transform-attr", "help-append"):
        site = Site(cand.site, f.path, f.qualname, f.kind, f.start, 0, 0.0, "", "")
        pos = next((p for p in positions(index, site) if p.id == cand.position), None)
        if pos is None:
            return None
    elif cand.template == "module-const":
        pos = Position(cand.position, cand.site, "module-const", cand.line, "", 0)
    new = apply(index, cand.template, src, f, pos, cand.fills)
    if new is None or new == src or not parses(new):
        return None
    cand.new_source = new
    return cand


# --- bundles: merging candidates by hunks ----------------------------------------------------------------------------


def hunks(old: str, new: str) -> list[tuple[int, int, list[str]]]:
    """The line hunks that turn ``old`` into ``new``: (start, end, new lines), old lines [start, end) replaced."""
    a, b = old.split("\n"), new.split("\n")
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    return [(i1, i2, b[j1:j2]) for tag, i1, i2, j1, j2 in sm.get_opcodes() if tag != "equal"]


def merge(pristine: dict[str, str], parts: list[dict[str, str]]) -> dict[str, str] | None:
    """The files of a bundle: each part's hunks against the pristine files, combined. None when two parts' hunks
    overlap (or touch the same lines); insertions at the same point keep the parts' order."""
    per: dict[str, list[tuple[int, int, int, list[str]]]] = {}
    for order, files in enumerate(parts):
        for path, text in files.items():
            for i1, i2, new in hunks(pristine[path], text):
                per.setdefault(path, []).append((i1, i2, order, new))
    out: dict[str, str] = {}
    for path, hs in per.items():
        hs.sort(key=lambda h: (h[0], h[1], h[2]))
        for x, y in zip(hs, hs[1:]):
            if y[0] < x[1] or (x[0] < x[1] and y[0] == x[0]):  # overlapping replacements, or a part edits lines
                return None  # another part replaces
        lines = pristine[path].split("\n")
        for i1, i2, _o, new in sorted(hs, key=lambda h: (h[0], h[1], h[2]), reverse=True):
            lines[i1:i2] = new
        out[path] = "\n".join(lines)
    return out


def bundle_id(part_ids: list[str]) -> str:
    return "b-" + hashlib.sha1("+".join(part_ids).encode()).hexdigest()[:10]


def describe(c: Any) -> str:
    """One line for a create-kind candidate (questions and logs)."""
    f = c.fills
    if c.template == "new-kwarg":
        return f"add keyword {f['name']}: {f['annotation']} = {f['default']} (stored {f['store']})"
    if c.template == "check-attr":
        return f"line {c.line} `{c.snippet[:50]}`: if {f['test']}: {f['raise'].split('(')[0]}"
    if c.template == "transform-attr":
        return f"line {c.line} `{c.snippet[:50]}`: {f['var']} = {f['expr']}"
    if c.template == "help-append":
        return f"line {c.line} `{c.snippet[:50]}`: {f['list']}.append({f['item'][:60]})"
    if c.template == "class-attr":
        return f"class {f['cls']}: {f['name']} = {f['value']}"
    if c.template == "module-const":
        return f"{c.path}: {f['name']} = {f['value'][:50]}"
    if c.template == "reorder":
        return f"swap the two `if {f['test']}` blocks at lines {f['first']} and {f['second']}"
    return c.template


def words_of(c: Any) -> set[str]:
    return words(" ".join(c.fills.values()))
