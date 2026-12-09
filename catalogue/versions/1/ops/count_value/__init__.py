"""``count_value``: the value domain and range help item of ``count=True`` options (Phase 2 Stage 7 extension).

Motivating commit: 3d029e03 of the first adapter's repository ("count help doesn't show default range type"). See PROPOSAL.md.
"""

from __future__ import annotations

from typing import Any

from repoforge.ir.extensions import Extension
from repoforge.ir.extensions.count_value import deriver, mutants, semantics
from repoforge.ir.extensions.count_value.schema import Args


class CountValue(Extension):
    name = "count_value"
    Args = Args
    LIBRARY_RULES = ("range_help", "keyword_effect")
    motivating_commit = "3d029e03eb2a793c64166cb1b690cd63e42461af"

    def convert(self, interp: Any, p: Any, source: str, value: Any, a: Any) -> Any:
        return semantics.convert(p, value)

    def help_items(self, f: Any, p: Any, ctx: Any, a: Any) -> list[tuple[str, str]]:
        return semantics.help_items(p, a)

    def samples(self, d: Any, p: Any, a: Any) -> list[Any] | None:
        return list(deriver.SAMPLES) if p.count else None

    def cli(self, d: Any, p: Any, v: Any, a: Any) -> tuple[str, ...] | None:
        return deriver.cli(p, v)

    def derive(self, d: Any, op: Any, a: Any) -> None:
        deriver.derive(d, op, a)

    def mutations(self, op: dict[str, Any]) -> list[tuple[str, str, dict[str, Any]]]:
        return mutants.mutations(op)

    def rule_line(self, f: Any, op: Any, a: Any, style: Any) -> str | None:
        p = f.param(op.param)
        who = f"`{'` / `'.join(p.decls)}`"
        if a.keyword and a.range_help == "hidden" and a.keyword_effect == "show":
            return (f"**Help ({op.id}).** A count option (`count=True`, such as {who}) declared with "
                    f"`{a.keyword}=True` shows its accepted range in its help record (`get_help_record(ctx)`): the "
                    f"bracketed extra list includes `{semantics.RANGE_TEXT}`, after the default item and before "
                    f"`required`. Without `{a.keyword}` (or with it false) the range stays hidden, as today.")
        state = "includes" if a.range_help == "shown" else "does not include"
        return (f"**Help ({op.id}).** The help record of the count option {who} {state} the range item "
                f"`{semantics.RANGE_TEXT}`.")


EXTENSION = CountValue()
