"""click's hooks for intent synthesis (``repoforge.intent``): where the package is and what the library always does."""

from __future__ import annotations

from pathlib import Path

PACKAGE = "click"
IMPLIED_RULES = [  # the spec builder inserts these; the spec lint checks them
    {"id": "param-sources",
     "rule": "Every parameter that has a rule reads the command line, the context's default map (config) and the "
             "declared default; it also reads its environment variable when it declares one.",
     "evidence": "repoforge.adapters.click_bindings.lint"},
    {"id": "standard-precedence",
     "rule": "The first source that supplies a value wins, in the order command line, environment, config, default.",
     "evidence": "repoforge.adapters.click_bindings.bindings.STANDARD"},
]


def package_dir(checkout: Path) -> Path:
    return checkout / "src" / PACKAGE


def sources_of(param: dict) -> list[str]:
    """The sources the library always reads for this parameter (rule ``param-sources``)."""
    return ["cli", *(["env"] if param.get("envvar") else []), "config", "default"]
