"""``wrap_bulleted_list``: render a list of text items as wrapped, bulleted text (function-surface op).

Demand: the local flow's two Harbor-ACCEPTED ``format-help-list`` tasks (tier promotion, Stage 1). See PROPOSAL.md.
"""

from __future__ import annotations

from typing import Any

from repoforge.ir.extensions import FunctionOp
from repoforge.ir.extensions.wrap_bulleted_list import semantics
from repoforge.ir.extensions.wrap_bulleted_list.schema import Args

PROVENANCE = {
    "interface (parameters, wrapping rule)": "model-drafted (gemma4:31b, promote/op-draft.json)",
    "schema.py": "human-authored, from the model's draft",
    "semantics.py": "human-authored, from the model's draft",
    "deriver.py": "human-authored",
    "mutants.py": "human-authored",
    "laws.py": "human-authored",
    "PROPOSAL.md": "human-authored",
}


class WrapBulletedList(FunctionOp):
    name = "wrap_bulleted_list"
    Args = Args
    provenance = PROVENANCE

    def evaluate(self, bound: dict[str, Any], a: Any) -> Any:
        return semantics.evaluate(bound, a)


OP = WrapBulletedList()
