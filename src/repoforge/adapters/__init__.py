"""Per-repository adapters. The factory core asks this registry by name and never imports a repository module itself."""

from __future__ import annotations

from repoforge.adapters.click import CLICK
from repoforge.adapters.python_uv import PythonUvPytestAdapter
from repoforge.adapters.zod import ZOD
from repoforge.core.exceptions import ContractError

Adapter = PythonUvPytestAdapter

# the first entry is the factory's primary repository (stepper.starts.default_adapter)
ADAPTERS: dict[str, Adapter] = {CLICK.name: CLICK, ZOD.name: ZOD}


def get_adapter(name: str) -> Adapter:
    try:
        return ADAPTERS[name]
    except KeyError:
        raise ContractError("Unknown repository adapter", adapter=name, known=sorted(ADAPTERS)) from None
