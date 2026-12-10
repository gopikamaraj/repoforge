"""Effect tags per catalogue operation, in the world engine's tag vocabulary (``world/effects.json``).

The single source for the brief a model reads (``repoforge.irloop.brief``) and for the guardrails
(``repoforge.world.guard``). The operations are read from the catalogue's own ``Operation`` union, so an operation
without tags fails loudly, naming itself (V20-D36). The tags live here, not in ``models.py``: the operations
catalogue's version 1 pins the core IR files by hash (``repoforge.catalogue.check_port``).
"""

from __future__ import annotations

import typing

from repoforge.ir import models as M

#: ``read_source`` is tagged per source
READ_SOURCE_EFFECTS: dict[str, tuple[str, ...]] = {
    "cli": ("reads-input",), "env": ("reads-env",), "config": ("reads-config",), "default": ("pure",),
}
OP_EFFECTS: dict[str, tuple[str, ...]] = {
    "resolve_precedence": ("pure",), "activate": ("pure",), "parse": ("pure", "raises-error"),
    "transform": ("pure",), "validate": ("pure", "raises-error"), "accumulate": ("pure", "raises-error"),
    "conflict": ("pure", "raises-error"), "require_together": ("pure", "raises-error"),
    "merge": ("pure", "raises-error"), "record_state": ("pure",), "format_error": ("raises-error", "writes-output"),
    "declare_check": ("raises-error",), "help_fragment": ("writes-output",), "help_option": ("writes-output",),
    "prompt": ("reads-input", "writes-output"), "extension": ("pure",), "config_lookup": ("reads-config",),
    "default_rule": ("pure",),
}


class CatalogueError(ValueError):
    """The catalogue is inconsistent: an operation lacks an entry it needs."""


def catalogue_kinds() -> tuple[str, ...]:
    """The op kind of every operation class in the ``Operation`` union, in union order (the active catalogue)."""
    union = typing.get_args(typing.get_args(M.Operation)[0])
    return tuple(typing.get_args(c.model_fields["op"].annotation)[0] for c in union)


def op_effects(kind: str) -> tuple[str, ...]:
    """The effect tags of one catalogue operation (``read_source``: the tags of all its sources)."""
    if kind == "read_source":
        return tuple(dict.fromkeys(t for tags in READ_SOURCE_EFFECTS.values() for t in tags))
    if kind not in OP_EFFECTS:
        raise CatalogueError(f"catalogue operation {kind!r} has no effect tags: add it to OP_EFFECTS in "
                             "repoforge/ir/effects.py")
    return OP_EFFECTS[kind]
