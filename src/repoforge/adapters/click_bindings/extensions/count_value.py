"""Click binding of the ``count_value`` extension (Phase 2 Stage 7; provenance: human-authored).

The value domain is click's own (a count option's type is ``IntRange(min=0)``), so it needs no edit. The range
item is decided by the ``_NumberRangeBase`` test in the Option help method (``get_help_record`` before the
``get_help_extra`` split, ``get_help_extra`` after it). Three states of that test:

* ``open``: ``isinstance(self.type, types._NumberRangeBase)`` alone: every count option shows ``x>=0``;
* ``skip``: ``... and not (self.count and self.type.min == 0 and self.type.max is None)``: none does;
* ``keyword``: the skip test also requires ``not self.<keyword>``: the options that set the keyword show it.

The binding edits the test from the parent's state to the spec's (one anchor; no unit when they agree). The keyword
itself is added and stored by the generic ``api:<name>`` unit.
"""

from __future__ import annotations

from typing import Any

from repoforge.adapters.click_bindings.bindings import CORE, Unbindable
from repoforge.adapters.click_bindings.edits import ReplaceExpression, method_source

RANGE_TEST = "isinstance(self.type, types._NumberRangeBase)"
SKIP = "not (self.count and self.type.min == 0 and self.type.max is None)"


def _skip_with(keyword: str) -> str:
    return f"not (self.count and self.type.min == 0 and self.type.max is None and not self.{keyword})"


def _help_method(core: str) -> str:
    for meth in ("get_help_extra", "get_help_record"):
        if RANGE_TEST.replace(" ", "") in method_source(core, "Option", meth).replace(" ", ""):
            return meth
    raise Unbindable("no _NumberRangeBase test in the Option help methods at this commit")


def units(f: Any, pristine: dict[str, str], checkout: Any, op: Any, a: Any, Unit: Any, Hole: Any) -> list[Any]:
    from repoforge.ir import extensions as ir_ext

    mine = [(o, x) for _e, o, x in ir_ext.ops_of(f) if o.ext == "count_value"]
    if mine[0][0].id != op.id:  # one library rule: bound once, by the first op
        return []
    if len({(x.range_help, x.keyword, x.keyword_effect) for _o, x in mine}) != 1:
        raise Unbindable("count_value ops disagree on the range rule; the library has one rule")
    core = pristine[CORE]
    meth = _help_method(core)
    src = " ".join(method_source(core, "Option", meth).split())
    has_skip = " ".join(SKIP.split()) in src
    if a.range_help == "shown":
        want = "open"
    elif a.keyword and a.keyword_effect == "show":
        want = "keyword"
    else:
        want = "skip"
    have = "skip" if has_skip else "open"
    if want == have:
        return []
    if have == "open":
        old, new = RANGE_TEST, f"{RANGE_TEST} and {SKIP if want == 'skip' else _skip_with(a.keyword)}"
    else:  # have skip
        old, new = SKIP, (_skip_with(a.keyword) if want == "keyword" else "True")
    why = {"open": "every count option shows its range", "skip": "count options hide their default range",
           "keyword": f"a count option shows its range only with {a.keyword}"}[want]
    return [Unit(name=f"extension:count_value:{want}", ops=[o.id for o, _x in mine], anchors=(f"Option.{meth}",),
                 render=lambda _v: [ReplaceExpression(CORE, why, cls="Option", meth=meth, old=old, new=new)])]
