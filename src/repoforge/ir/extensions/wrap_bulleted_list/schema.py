"""IR schema of ``wrap_bulleted_list`` (function surface; provenance: model-drafted interface (PR-D6), human-authored
code).

Each parameter's value is a literal or a reference to one of the function's arguments (``{"arg": "<name>"}``).
A text parameter may also be a concatenation of literals and argument references (``{"concat": [{"arg": "bullet"},
" "]}``): fix F1, forced by Stage 3 calibration (docs/research/promote/evidence/03-gate-a.md).
"""

from __future__ import annotations

from typing import Union

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr


class ArgRef(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    arg: str = Field(pattern=r"^[A-Za-z_][A-Za-z0-9_]*$")


class Concat(BaseModel):
    """F1: the text of each part, joined with nothing between."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    concat: tuple[Union[StrictStr, ArgRef], ...] = Field(min_length=1)


StrValue = Union[StrictStr, ArgRef, Concat]
IntValue = Union[StrictInt, ArgRef]
ListValue = Union[tuple[StrictStr, ...], ArgRef]


class Args(BaseModel):
    """* ``items``: the text items to render (one bulleted entry each);
    * ``max_width``: the maximum number of characters per line, prefixes included;
    * ``bullet_prefix``: the text that starts the first line of each item;
    * ``indent_prefix``: the text that starts every continuation line of an item."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    items: ListValue
    max_width: IntValue
    bullet_prefix: StrValue
    indent_prefix: StrValue
