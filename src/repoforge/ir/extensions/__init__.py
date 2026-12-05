"""Phase 2 (Stage 7): replay-verified extension packages for long-tail ops.

An extension is one package ``repoforge.ir.extensions.<name>`` (its binding lives in the adapter,
``repoforge.adapters.<adapter>_bindings.extensions.<name>``). A feature uses it through the core ``extension`` op
(``ExtensionOp``: ``ext``, ``param``, ``args``). The package supplies:

* ``schema``: the pydantic model its ``args`` must satisfy;
* ``semantics``: interpreter and help-oracle hooks (pure Python; never imports the target library);
* ``deriver``: boundary cases, value samples and command-line tokens for the parameters it governs;
* ``mutants``: its mutation operators (IR mutants of its own args);
* ``laws``: Hypothesis laws over its semantics (run by ``tests/research/test_extensions.py``);
* ``PROPOSAL.md``: what it models, the motivating commit, and why existing ops cannot express it.

Extensions are accepted by their own protocol (provisional: laws, the motivating commit replays encodable, one new
task ACCEPTED; confirmed: a later blind batch replays encodable with the package unchanged), not by the op-family
stopping rule. Each records ``status`` (``provisional`` / ``confirmed``) and its provenance (``human-authored``).

Every hook has a neutral default, so a core module can call them unconditionally.
"""

from __future__ import annotations

import importlib
from typing import Any

from pydantic import BaseModel

NAMES: tuple[str, ...] = ("count_value", "callable_default")


class Extension:
    """Base class. Subclasses set ``name``, ``Args`` and override the hooks they need."""

    name: str = ""
    Args: type[BaseModel] = BaseModel
    status: str = "provisional"
    provenance: str = "human-authored"
    motivating_commit: str = ""
    LIBRARY_RULES: tuple[str, ...] = ()  # args that state one library-wide rule (mutated on every op at once)

    def parse_args(self, args: dict[str, Any]) -> BaseModel:
        return self.Args.model_validate(args)

    # --- interpreter ---------------------------------------------------------------------------------------
    def raw(self, interp: Any, p: Any, source: str, occ: list[Any], inv: Any, a: Any) -> tuple[bool, Any] | None:
        """(has data, raw value) for one source of ``p``, or None to leave it to the core."""
        return None

    def convert(self, interp: Any, p: Any, source: str, value: Any, a: Any) -> Any:
        """The value after the parameter's own type conversion (default: unchanged)."""
        return value

    # --- help oracle ---------------------------------------------------------------------------------------
    def help_items(self, f: Any, p: Any, ctx: Any, a: Any) -> list[tuple[str, str]]:
        """Extra bracketed help items as (slot, text); slot names the library's item order position."""
        return []

    def default_text(self, f: Any, p: Any, ctx: Any, a: Any) -> str | None:
        """The help text of the declared default when the extension owns it (None: the core renders it)."""
        return None

    def owns_default(self, p: Any, a: Any) -> bool:
        """Does the extension supply ``p``'s declared default (the core then has no literal for it)?"""
        return False

    # --- case deriver --------------------------------------------------------------------------------------
    def samples(self, d: Any, p: Any, a: Any) -> list[Any] | None:
        return None

    def cli(self, d: Any, p: Any, v: Any, a: Any) -> tuple[str, ...] | None:
        return None

    def derive(self, d: Any, op: Any, a: Any) -> None:
        return None

    # --- mutation operators --------------------------------------------------------------------------------
    def mutations(self, op: dict[str, Any]) -> list[tuple[str, str, dict[str, Any]]]:
        """(kind, what it breaks, new args) for each IR mutant of this op."""
        return []

    # --- instruction ---------------------------------------------------------------------------------------
    def rule_line(self, f: Any, op: Any, a: Any, style: Any) -> str | None:
        return None


_LOADED: dict[str, Extension] = {}


def get(name: str) -> Extension:
    if name not in NAMES:
        raise ValueError(f"unknown extension {name!r} (registered: {', '.join(NAMES)})")
    if name not in _LOADED:
        _LOADED[name] = importlib.import_module(f"{__name__}.{name}").EXTENSION
    return _LOADED[name]


# --- function-surface ops (tier promotion, ``repoforge.ir.function``) -------------------------------------------
# Extensions that compute an API function's return value. They have no CLI binding (that is Gate B) and are
# accepted by the promotion gates (``repoforge.promote``), not by the commit-replay protocol above.
FUNCTION_NAMES: tuple[str, ...] = ("wrap_bulleted_list",)


class FunctionOp:
    """Base class of a function-surface op: ``evaluate(bound arguments, parsed args) -> value``."""

    name: str = ""
    Args: type[BaseModel] = BaseModel
    status: str = "provisional"
    provenance: dict[str, str] = {}

    def parse_args(self, args: dict[str, Any]) -> BaseModel:
        return self.Args.model_validate(args)

    def evaluate(self, bound: dict[str, Any], a: Any) -> Any:
        raise NotImplementedError


_LOADED_FN: dict[str, FunctionOp] = {}


def get_function_op(name: str) -> FunctionOp:
    if name not in FUNCTION_NAMES:
        raise ValueError(f"unknown function op {name!r} (registered: {', '.join(FUNCTION_NAMES)})")
    if name not in _LOADED_FN:
        _LOADED_FN[name] = importlib.import_module(f"{__name__}.{name}").OP
    return _LOADED_FN[name]


def ops_of(f: Any, p: Any | None = None) -> list[tuple[Extension, Any, Any]]:
    """(extension, op, parsed args) for the feature's extension ops (about ``p`` when given)."""
    out = []
    for o in f.ops:
        if o.op != "extension" or (p is not None and o.param != p.name):
            continue
        ext = get(o.ext)
        out.append((ext, o, ext.parse_args(o.args)))
    return out


def first(f: Any, p: Any, hook: str, *args: Any) -> Any:
    """The first non-None result of ``hook`` over the extension ops about ``p``."""
    for ext, o, a in ops_of(f, p):
        r = getattr(ext, hook)(*args, a) if hook not in ("derive",) else None
        if r is not None:
            return r
    return None
