"""``callable_default``: callable declared defaults, their value and their help text (Phase 2 Stage 7 extension).

Motivating commit: 28082793 of the first adapter's repository ("Allow a callable default to have its own string representation"). See
PROPOSAL.md.
"""

from __future__ import annotations

from typing import Any

from repoforge.ir.extensions import Extension
from repoforge.ir.extensions.callable_default import deriver, mutants, semantics
from repoforge.ir.extensions.callable_default.schema import Args


class CallableDefault(Extension):
    name = "callable_default"
    Args = Args
    LIBRARY_RULES = ("help_object", "pass_ctx")
    motivating_commit = "280827938a505b2a380ee96b16d2f431605bad83"

    def raw(self, interp: Any, p: Any, source: str, occ: list[Any], inv: Any, a: Any) -> tuple[bool, Any] | None:
        return semantics.raw(p, source, inv, a)

    def owns_default(self, p: Any, a: Any) -> bool:
        return True

    def default_text(self, f: Any, p: Any, ctx: Any, a: Any) -> str | None:
        return semantics.default_text(a)

    def derive(self, d: Any, op: Any, a: Any) -> None:
        deriver.derive(d, op, a)

    def mutations(self, op: dict[str, Any]) -> list[tuple[str, str, dict[str, Any]]]:
        return mutants.mutations(op)

    def rule_line(self, f: Any, op: Any, a: Any, style: Any) -> str | None:
        p = f.param(op.param)
        who = f"`{'` / `'.join(p.decls)}`"
        rule = semantics.pass_rule(a)
        if rule == "never":
            if a.form != "object":
                return None
            shown = "its `__str__`" if semantics.help_rule(a) == "str" else "`(dynamic)`"
            return (f"**Help ({op.id}).** When the default of {who} is shown, the callable object it declares is "
                    f"rendered as {shown}.")
        first = next(o for o in f.ops if o.op == "extension" and o.ext == self.name
                     and semantics.pass_rule(self.parse_args(o.args)) != "never")
        if first.id != op.id:  # one library rule: worded once
            return None
        cond = {"one-param": "accepts exactly one positional parameter",
                "one-param-functions": "is a plain function that accepts exactly one positional parameter",
                "any-param": "accepts at least one positional parameter"}[rule]
        return (f"**Callable defaults ({op.id}).** When an option's default is a callable that {cond} (as "
                f"`inspect.signature` reports it, optional parameters included), {style.library} calls it with the "
                f"current `{style.context_api}` as that argument. Any other callable default is still called with no "
                "arguments.")


EXTENSION = CallableDefault()
