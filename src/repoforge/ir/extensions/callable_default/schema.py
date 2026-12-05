"""IR schema of the ``callable_default`` extension (Phase 2 Stage 7; provenance: human-authored)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, model_validator


class Args(BaseModel):
    """``extension`` op args: the declared default of ``param`` is a callable.

    The callable:
    * ``form``: a plain function, or an object with ``__call__`` and ``__str__``;
    * ``params``: how many optional positional parameters it accepts (0, 1 or 2);
    * ``returns``: its value when called without arguments; ``returns_ctx``: its value when called with the
      context;
    * ``text``: the object's ``__str__``.

    The library's rules (the feature's delta; omitted: the pin's rule):
    * ``help_object``: how a shown default renders an *object* callable. ``dynamic`` is ``(dynamic)``, as for a
      function; ``str`` is its ``__str__`` (the pin).
    * ``pass_ctx``: when the library calls the callable with the context. ``never`` (the pin); ``one-param``
      (exactly one parameter); ``one-param-functions`` (exactly one, functions only); ``any-param`` (one or more).
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    form: Literal["function", "object"] = "function"
    params: Literal[0, 1, 2] = 0
    returns: Any
    returns_ctx: Any = None
    text: str | None = None
    help_object: Literal["dynamic", "str"] | None = None
    pass_ctx: Literal["never", "one-param", "one-param-functions", "any-param"] | None = None

    @model_validator(mode="after")
    def _consistent(self) -> "Args":
        if self.form == "object" and self.text is None:
            raise ValueError("an object callable needs its __str__ text")
        if self.params and self.returns_ctx is None:
            raise ValueError("a callable that accepts the context needs returns_ctx")
        return self
