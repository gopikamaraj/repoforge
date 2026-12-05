"""Click binding of the ``callable_default`` extension (Phase 2 Stage 7; provenance: human-authored).

Rendering: the generated tests declare the callable with one of the ``PREAMBLE`` factories, so its signature is
exactly the spec's ``params`` (optional positional parameters) and its value says whether a context was passed.

Bindings (one anchor each; no unit when the parent already behaves as the spec says):

* ``help_object``: the Option help method's callable test. ``elif callable(default_value):`` renders every callable
  as ``(dynamic)``. ``elif inspect.isfunction(default_value):`` lets an object fall through to ``str()``.
* ``pass_ctx``: the statement that calls the default (``value = value()``), in ``Option.get_default`` when it
  calls, else ``Parameter.get_default``. It becomes a call with the context under the rule's condition on
  ``inspect.signature``.
"""

from __future__ import annotations

from typing import Any

from repoforge.adapters.click_bindings.bindings import CORE, Unbindable
from repoforge.adapters.click_bindings.edits import AddImport, ReplaceExpression, ReplaceSimpleStatement, \
    method_source
from repoforge.ir import extensions as ir_ext
from repoforge.ir.extensions.callable_default import semantics

PREAMBLE = '''def _ctx_default(without, with_ctx=None, params=0):
    """A function default with ``params`` optional positional parameters (the first one is the context)."""
    if params == 0:
        def default():
            return without
    elif params == 1:
        def default(ctx=None):
            return without if ctx is None else with_ctx
    else:
        def default(ctx=None, other=None):
            return without if ctx is None else with_ctx
    return default


class _CallableDefault:
    """An object default with ``__call__`` and ``__str__``."""

    def __init__(self, without, text, with_ctx=None):
        self.without, self.text, self.with_ctx = without, text, with_ctx

    def __str__(self):
        return self.text


class _CallableDefault0(_CallableDefault):
    def __call__(self):
        return self.without


class _CallableDefault1(_CallableDefault):
    def __call__(self, ctx=None):
        return self.without if ctx is None else self.with_ctx


class _CallableDefault2(_CallableDefault):
    def __call__(self, ctx=None, other=None):
        return self.without if ctx is None else self.with_ctx
'''


def default_literal(feature: Any, p: Any, a: Any) -> str | None:
    if a.form == "object":
        return f"_CallableDefault{a.params}({a.returns!r}, {a.text!r}, {a.returns_ctx!r})"
    return f"_ctx_default({a.returns!r}, {a.returns_ctx!r}, {a.params})"


CALL = "value = value()"
COUNT = """\
try:
    n_params = len(inspect.signature(value).parameters)
except (TypeError, ValueError):
    n_params = 0

value = value(ctx) if <<cond>> else value()
"""
CONDITIONS = {"one-param": "n_params == 1", "one-param-functions": "n_params == 1 and inspect.isfunction(value)",
              "any-param": "n_params >= 1"}


def _rules(f: Any, attr: str, default: str) -> str:
    vals = {getattr(a, attr) or default for ext, o, a in ir_ext.ops_of(f) if o.ext == "callable_default"}
    if len(vals) != 1:
        raise Unbindable(f"callable_default ops disagree on {attr}; the library has one rule")
    return vals.pop()


def _help_unit(f: Any, core: str, op: Any, Unit: Any) -> list[Any]:
    want = _rules(f, "help_object", "str")
    meth = next((m for m in ("get_help_extra", "get_help_record")
                 if "(dynamic)" in method_source(core, "Option", m)), None)
    if meth is None:
        raise Unbindable("no '(dynamic)' default rendering in the Option help methods")
    src = method_source(core, "Option", meth)
    have = "str" if "inspect.isfunction(default_value)" in src else (
        "dynamic" if "callable(default_value)" in src else None)
    if have is None:
        raise Unbindable("no callable test of the default in the help method")
    if want == have:
        return []
    old, new = (("callable(default_value)", "inspect.isfunction(default_value)") if want == "str"
                else ("inspect.isfunction(default_value)", "callable(default_value)"))

    def render(_v: dict[str, Any]) -> list[Any]:
        return [AddImport(CORE, "core.py imports inspect", statement="import inspect"),
                ReplaceExpression(CORE, f"an object callable default is shown as {want}", cls="Option", meth=meth,
                                  old=old, new=new)]
    return [Unit(name=f"extension:callable_default:help-{want}", ops=[op.id], anchors=(f"Option.{meth}",),
                 render=render)]


def _call_unit(f: Any, core: str, op: Any, Unit: Any, Hole: Any) -> list[Any]:
    from repoforge.adapters.click_bindings.bindings import fill

    want = _rules(f, "pass_ctx", "never")
    owner = "Option" if CALL in method_source(core, "Option", "get_default") else "Parameter"
    src = method_source(core, owner, "get_default")
    if "n_params" in src or "value(ctx)" in src:
        raise Unbindable("the parent already passes the context to some callables; no template for that state")
    if want == "never":
        return []
    if CALL not in src:
        raise Unbindable(f"no {CALL!r} in {owner}.get_default")
    hole = Hole("cond", [CONDITIONS[want]], "the pass_ctx rule as a signature test")

    def render(v: dict[str, Any]) -> list[Any]:
        return [AddImport(CORE, "core.py imports inspect", statement="import inspect"),
                ReplaceSimpleStatement(CORE, f"a callable default gets the context ({want})", cls=owner,
                                       meth="get_default", needle=CALL, source=fill(COUNT, cond=v["cond"]))]
    return [Unit(name=f"extension:callable_default:pass-{want}", ops=[op.id], holes=[hole], render=render,
                 anchors=(f"{owner}.get_default",))]


def units(f: Any, pristine: dict[str, str], checkout: Any, op: Any, a: Any, Unit: Any, Hole: Any) -> list[Any]:
    first = next(o for o in f.ops if o.op == "extension" and o.ext == "callable_default")
    if first.id != op.id:  # one library rule: bound once
        return []
    core = pristine[CORE]
    out: list[Any] = []
    if any(x.form == "object" for _e, o, x in ir_ext.ops_of(f) if o.ext == "callable_default") and any(
            o.op == "help_fragment" and o.slot == "extra" and o.key == "default" for o in f.ops):
        out += _help_unit(f, core, op, Unit)
    out += _call_unit(f, core, op, Unit, Hole)
    return out
