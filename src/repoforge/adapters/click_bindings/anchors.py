"""Version-aware anchors (Phase 2, Stage 2.3).

An anchor rule is an ordered list of alternatives. At the target parent each alternative is tried in order; the first
whose anchor exists resolves, and the binding records which one. Alternatives are not guessed: each names the needle
it looks for, and ``scripts/research/p2_anchor_history.py`` derives from the full clone (``git log -S`` over the old
and new paths of the file, i.e. rename tracking across the ``click/`` -> ``src/click/`` move, plus ``git grep`` at
every release tag) where in history each needle exists. Evidence: docs/research/phase2/evidence/02/anchors.md.
"""

from __future__ import annotations

from dataclasses import dataclass

from repoforge.adapters.click_bindings.edits import if_test_exists, method_source, top_level_statements

CORE = "src/click/core.py"


@dataclass(frozen=True)
class Alt:
    name: str
    cls: str
    meth: str
    needles: tuple[str, ...]
    kind: str  # "if_test": an if-test of cls.meth contains every needle; "statement": a top-level statement does
    path: str = CORE

    def exists(self, pristine: dict[str, str]) -> bool:
        code = pristine.get(self.path, "")
        if self.kind == "if_test":
            return if_test_exists(code, self.cls, self.meth, self.needles)
        if not method_source(code, self.cls, self.meth):
            return False
        return any(all(n in s for n in self.needles) for s in top_level_statements(code, self.cls, self.meth))


# rule name -> ordered alternatives (the first is the newest form)
RULES: dict[str, tuple[Alt, ...]] = {
    # where the default=True sentinel of a flag is decided
    "flag-default-sentinel": (
        Alt("get_default-if-test", "Option", "get_default", ("value is True", "is_flag"), "if_test"),
        Alt("init-after-flag-default", "Option", "__init__", ("self.default = False",), "statement"),
    ),
    # where an option's help record shows its default (Option.show_default vs Context.show_default)
    "help-show-default": (
        Alt("get_help_extra-or", "Option", "get_help_extra", ("self.show_default", "ctx.show_default"), "statement"),
        Alt("get_help_record-or", "Option", "get_help_record", ("self.show_default", "ctx.show_default"),
            "statement"),
    ),
}


def resolve(rule: str, pristine: dict[str, str]) -> tuple[int, Alt] | None:
    for i, alt in enumerate(RULES[rule]):
        if alt.exists(pristine):
            return i, alt
    return None
