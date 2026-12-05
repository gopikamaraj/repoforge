"""A second IR surface: a pure API function whose return value is computed by one extension op.

The CLI surface (``models.Feature``) specifies parameters of a command and is run on invocations. Some demand is a
plain library function (arguments in, a value out). A ``FunctionSpec`` declares the function's signature and names
the extension op that computes its return value; ``call`` binds arguments with Python's rules and evaluates the op.

Pure: no target-library import, no I/O. Extension packages that serve this surface implement ``evaluate``.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

_PY = r"^[A-Za-z_][A-Za-z0-9_]*$"


class Unsupported(Exception):
    """The call is outside what the spec models (for example an argument of the wrong type)."""


class BindError(Exception):
    """The arguments do not bind to the signature (Python would raise TypeError)."""


class FnParam(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=_PY)
    type: Literal["str", "int", "bool", "list[str]"]
    default: Any = Field(default=None, description="Used when has_default is true")
    has_default: bool = False


class FnOp(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(pattern=_PY)
    op: Literal["extension"] = "extension"
    ext: str
    args: dict[str, Any]


class FunctionSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    kind: Literal["function"] = "function"
    owner: str = Field(min_length=1, description="Module that exports the function (dotted)")
    name: str = Field(pattern=_PY)
    summary: str = ""
    params: tuple[FnParam, ...]
    ops: tuple[FnOp, ...] = Field(min_length=1)
    returns: str = Field(description="id of the op whose value the function returns")

    def op(self, op_id: str) -> FnOp:
        for o in self.ops:
            if o.id == op_id:
                return o
        raise KeyError(op_id)

    def signature(self) -> str:
        parts = []
        for p in self.params:
            parts.append(f"{p.name}: {p.type}" + (f" = {p.default!r}" if p.has_default else ""))
        return f"def {self.name}({', '.join(parts)})"


_TYPES = {"str": str, "int": int, "bool": bool}


def _check_type(p: FnParam, v: Any) -> None:
    if p.type == "list[str]":
        ok = isinstance(v, (list, tuple)) and all(isinstance(x, str) for x in v)
    elif p.type == "int":
        ok = isinstance(v, int) and not isinstance(v, bool)
    else:
        ok = isinstance(v, _TYPES[p.type])
    if not ok:
        raise Unsupported(f"argument {p.name}={v!r} is not {p.type}")


def bind(spec: FunctionSpec, args: tuple[Any, ...] = (), kwargs: dict[str, Any] | None = None) -> dict[str, Any]:
    """Python's binding rules for positional-or-keyword parameters."""
    kwargs = dict(kwargs or {})
    if len(args) > len(spec.params):
        raise BindError(f"{spec.name}() takes {len(spec.params)} positional arguments but {len(args)} were given")
    bound: dict[str, Any] = {}
    for p, v in zip(spec.params, args, strict=False):
        bound[p.name] = v
    for k, v in kwargs.items():
        if k not in {p.name for p in spec.params}:
            raise BindError(f"{spec.name}() got an unexpected keyword argument {k!r}")
        if k in bound:
            raise BindError(f"{spec.name}() got multiple values for argument {k!r}")
        bound[k] = v
    for p in spec.params:
        if p.name not in bound:
            if not p.has_default:
                raise BindError(f"{spec.name}() missing required argument {p.name!r}")
            bound[p.name] = p.default
        _check_type(p, bound[p.name])
    return bound


def call(spec: FunctionSpec, args: tuple[Any, ...] = (), kwargs: dict[str, Any] | None = None) -> Any:
    from repoforge.ir.extensions import get_function_op

    bound = bind(spec, args, kwargs)
    o = spec.op(spec.returns)
    ext = get_function_op(o.ext)
    return ext.evaluate(bound, ext.parse_args(o.args))
