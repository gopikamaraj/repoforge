"""Version eras (Phase 2, Stage 2.1): the target library's version is a spec input.

A spec may carry ``target: {repo, version}``. The *era* is derived from the version deterministically, by an
ordered table that the repository's adapter registers (lowest version first). Each era has a **baseline**: the
rules a library of that era applies to flag activation, the ``default=True`` sentinel, envvar reading and the
normalisation of a ``None`` default. A spec states its feature's *delta* against its era's baseline; a rule it
does not state comes from the baseline.

A spec without a target describes the pin (the latest era, the meaning every Phase 0/1 pin spec has always had).

This module is generic: it names no repository. Tables are registered by adapters
(``repoforge.adapters.<adapter>_bindings.eras``), imported lazily by adapter name the first time a target of that
adapter is resolved.
"""

from __future__ import annotations

import importlib
import re
from dataclasses import asdict, dataclass, field
from typing import Any

# The rule values the interpreter understands (each documented where the interpreter applies it).
UNSET_FLAG_VALUE = ("true", "not_default")
DEFAULT_TRUE_SENTINEL = ("none", "all-flags", "non-bool-flags", "non-bool-truthy")
ENV_RULES = ("bool", "flag_value_if_set", "raw")
UNSET_DEFAULT = ("none", "false")
CONFIG_TRUE = ("value", "flag_value")


@dataclass(frozen=True)
class Baseline:
    """One era's rules. Field names match the spec fields that override them."""

    era: str
    # activate
    unset_flag_value: str = "true"  # a flag without flag_value activates to True, or to `not default`
    default_true_sentinel: str = "non-bool-flags"  # which flags read default=True as "active by default"
    env: str = "bool"  # how a flag reads its envvar
    unset_default: str = "none"  # a non-boolean flag with no declared default: None, or False (typed)
    config_true: str = "value"  # a default_map value True on a non-boolean flag: the value True, or flag_value
    flag_type_from_value: bool = True  # a non-boolean flag converts its values by flag_value's type (library >= 8.0.1)
    # read_source(default)
    none_is_unset: bool = False  # an explicit default of None means "no default declared"
    # help_fragment(extra: default) renderings and settings precedence
    help_render: dict[str, str] = field(default_factory=dict)
    settings_order: tuple[str, ...] = ("option", "context")
    prompt_config: str = "offer"  # a default-map value: skips the prompt, or is the prompt's offered default
    prompt_show_default: str = "string"  # how Option.show_default controls a prompt's default (Stage 5)
    help_names_order: str = "declaration"  # implicit help option names: declaration order, or an unordered set
    help_eager_order: str = "invocation"  # implicit help option among given eager params: invocation order or last
    settings_combine: str = "precedence"  # "precedence": the first setting that is not None; "or": either truthy
    # Phase 3 Stage 6: nargs (an option taking N values, a variadic argument)
    variadic_env: str = "when-empty"  # a variadic argument's envvar: never read | replaces the command line | read
    #                                   only when the command line gives no value
    nargs_unset_default: str = "none"  # nargs > 1 with no default: None ("none"), or a library error ("error")
    nargs_check: bool = True  # a wrong number of values (envvar, default) is an error; False: outside the IR
    nargs_message: str = "takes"  # the count error: BadParameter "Takes N values but K were given." ("takes"), or
    #                               the usage error "Argument 'x' takes N values but K were given." ("argument")
    note: str = ""

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


PIN = Baseline(era="pin")  # what a spec without a target means (unchanged since Phase 0/1)

_TABLES: dict[str, list[tuple[tuple[int, ...], Baseline]]] = {}


def register(adapter: str, table: list[tuple[str, Baseline]]) -> None:
    """``table``: (lowest version of the era, baseline), in increasing version order."""
    rows = [(parse_version(v), b) for v, b in table]
    if [r[0] for r in rows] != sorted(r[0] for r in rows):
        raise ValueError(f"era table for {adapter} is not in increasing version order")
    _TABLES[adapter] = rows


def parse_version(v: str) -> tuple[int, ...]:
    """'8.2.0.dev0' -> (8, 2, 0); '8.1' -> (8, 1, 0). Pre-release tags are ignored: a development version belongs
    to the era of the release it leads to."""
    m = re.match(r"(\d+)(?:\.(\d+))?(?:\.(\d+))?", v.strip())
    if not m:
        raise ValueError(f"not a version: {v!r}")
    return tuple(int(x) if x is not None else 0 for x in m.groups())


def table(adapter: str) -> list[tuple[tuple[int, ...], Baseline]]:
    if adapter not in _TABLES:
        try:
            importlib.import_module(f"repoforge.adapters.{adapter}_bindings.eras")
        except ModuleNotFoundError as exc:
            raise KeyError(f"no era table for adapter {adapter!r}") from exc
    return _TABLES[adapter]


def era_of(adapter: str, version: str) -> Baseline:
    v = parse_version(version)
    rows = table(adapter)
    chosen = None
    for low, b in rows:
        if v >= low:
            chosen = b
    if chosen is None:
        raise KeyError(f"{adapter} {version}: older than every era in the table (lowest {rows[0][0]})")
    return chosen


def baseline(feature: Any) -> Baseline:
    """The baseline a feature's rules default to: its target's era, or the pin when it has no target."""
    t = getattr(feature, "target", None)
    base = PIN if t is None else era_of(t.repo, t.version)
    rules = getattr(feature, "rules", None) or {}
    if rules:  # Phase 3: a spec's explicit delta against any era rule (validated in models.Feature)
        from dataclasses import replace

        base = replace(base, **rules)
    return base


# --- effective values: the spec's explicit value (its delta) or the era baseline -----------------------------


def activate_rule(feature: Any, op: Any, name: str) -> Any:
    v = getattr(op, name, None) if op is not None else None
    return v if v is not None else getattr(baseline(feature), name)


def settings_order(feature: Any, op: Any) -> tuple[str, ...]:
    v = getattr(op, "settings_order", None)
    return tuple(v) if v is not None else tuple(baseline(feature).settings_order)


def settings_combine(feature: Any, op: Any) -> str:
    v = getattr(op, "settings_combine", None)
    return v if v is not None else baseline(feature).settings_combine


def help_render(feature: Any, op: Any) -> dict[str, str]:
    return {**baseline(feature).help_render, **(getattr(op, "render", None) or {})}
