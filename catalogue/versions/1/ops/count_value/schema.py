"""IR schema of the ``count_value`` extension (Phase 2 Stage 7; provenance: human-authored)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Args(BaseModel):
    """``extension`` op args for a ``count=True`` parameter (``param``).

    * ``range_help``: does the help record show the count's implicit range item ``x>=0`` (the library's
      ``IntRange(min=0)``)? ``shown``: always; ``hidden``: only when ``keyword`` enables it.
    * ``keyword``: an Option keyword (a ``new_parameter`` API item set through ``api_args``) that shows the range
      of the option that sets it; ``keyword_effect: none`` is the keyword accepted with no effect (a mutant).
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    range_help: Literal["shown", "hidden"]
    keyword: str | None = Field(default=None, pattern=r"^[A-Za-z_][A-Za-z0-9_]*$")
    keyword_effect: Literal["show", "none"] = "show"
