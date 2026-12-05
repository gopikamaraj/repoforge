"""Step 3c structured cases: the model writes a call pattern with slots (C3a) and fills JSON values (C3b);
code renders the Python. A non-literal expected value or a call case without an expression cannot happen:
the expected value is a JSON value rendered with ``repr`` and the expression comes from the pattern.

Rendering produces the existing ``CaseItem``, so D, E, F and arbitration are unchanged.
"""

from __future__ import annotations

import ast
import re
from typing import Any

from repoforge.drafting.local_flow.models import (CallPattern, CaseItem, CaseValues, CliResult, Expect, Raises,
                                                   ReturnsBytes, ReturnsValue)
from repoforge.drafting.local_flow.render import Case, case_problems
from repoforge.drafting.local_flow.spec import mock_problems

SLOT_REF = re.compile(r"\{([a-z_][a-z0-9_]{0,30})\}")
DUMMY = 0  # what a slot holds when a pattern is checked on its own


def unquote(v: Any) -> Any:
    """A JSON string that is itself one quoted Python string ("'abc'") means that string: local models
    often write the Python literal inside the JSON string (seen in the Step 3c shakedown)."""
    if isinstance(v, str) and len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
        try:
            inner = ast.literal_eval(v)
        except (ValueError, SyntaxError):
            return v
        if isinstance(inner, str):
            return inner
    return v


def py_value(v: Any) -> str:
    """Python source for a JSON slot value; ``{"py": "<expr>"}`` passes an expression through."""
    if isinstance(v, dict) and set(v) == {"py"} and isinstance(v["py"], str):
        return v["py"].strip()
    return repr(unquote(v))


def _fill(text: str | None, values: dict[str, str]) -> str | None:
    if text is None:
        return None
    return SLOT_REF.sub(lambda m: values.get(m.group(1), m.group(0)), text)


def slot_refs(p: CallPattern) -> set[str]:
    text = "\n".join([p.setup, p.expr or "", p.command or "", *(p.args or [])])
    return set(SLOT_REF.findall(text))


def expect_of(e: Any) -> Expect:
    if isinstance(e, ReturnsValue):
        return Expect(value=repr(unquote(e.value)))
    if isinstance(e, ReturnsBytes):
        return Expect(value=repr(e.text.encode("utf-8")))
    if isinstance(e, Raises):
        return Expect(raises=e.exception.strip(), match=e.message_fragment.strip() or None)
    assert isinstance(e, CliResult)
    return Expect(exit_code=e.exit_code, output_contains=[e.output_fragment] if e.output_fragment.strip() else None)


QUOTED_SLOT = re.compile(r"""(['"])\{([a-z_][a-z0-9_]{0,30})\}\1""")


def _fill_code(text: str | None, slots: dict[str, Any]) -> str | None:
    """Code slots get Python source; a slot the model wrote inside quotes ('{name}') becomes one string
    literal of the value's text, not a quoted repr."""
    if text is None:
        return None

    def quoted(m: re.Match[str]) -> str:
        if m.group(2) not in slots:
            return m.group(0)
        v = slots[m.group(2)]
        return repr(v if isinstance(v, str) else (v["py"] if isinstance(v, dict) and set(v) == {"py"} else str(v)))

    text = QUOTED_SLOT.sub(quoted, text)
    return _fill(text, {k: py_value(v) for k, v in slots.items()})


def render_item(p: CallPattern, cv: CaseValues) -> CaseItem:
    text = {k: (v["py"] if isinstance(v, dict) and set(v) == {"py"} else str(unquote(v))) for k, v in cv.slots.items()}
    if p.type == "call":
        return CaseItem(kind=cv.kind, type="call", setup=_fill_code(p.setup, cv.slots) or "",
                        expr=_fill_code(p.expr, cv.slots),
                        expect=expect_of(cv.expected), why=cv.why)
    args = [_fill(a, text) or "" for a in (p.args or [])]
    stdin = text.get(p.input_slot) if p.input_slot else None
    return CaseItem(kind=cv.kind, type="cli", setup=_fill_code(p.setup, cv.slots) or "",
                    command=_fill_code(p.command, cv.slots),
                    args=args, input=stdin, expect=expect_of(cv.expected), why=cv.why)


def pattern_problems(p: CallPattern, rule_id: str, adapter: Any, pkg: str, importable: dict[str, list[str]],
                     new_names: list[str], pin_names: dict[str, set[str]], targets: list[str]) -> list[str]:
    """C3a: the pattern parses, uses only known names, declares exactly the slots it uses, and does not
    mock the code under test. Checked by rendering it with a placeholder value in every slot."""
    out: list[str] = []
    declared = [s.name for s in p.slots]
    if len(set(declared)) != len(declared):
        out.append("slot names must be unique")
    used = slot_refs(p)
    if used - set(declared):
        out.append(f"the pattern uses undeclared slots {sorted(used - set(declared))}; declare them in 'slots'")
    if set(declared) - used:
        out.append(f"declared slots {sorted(set(declared) - used)} are not used in the pattern")
    if p.type == "call" and not (p.expr or "").strip():
        out.append("a call pattern needs 'expr', ONE expression that exercises the rule")
    if p.type == "cli" and not (p.command or "").strip():
        out.append("a cli pattern needs 'command', code that defines a command named cli")
    if p.input_slot and p.input_slot not in declared:
        out.append(f"input_slot {p.input_slot!r} is not a declared slot")
    if out:
        return out
    probe = CaseValues(kind="normal", slots={s: DUMMY for s in declared},
                       expected={"kind": "returns", "value": 1} if p.type == "call" else {"kind": "cli", "exit_code": 0})
    item = render_item(p, probe)
    out += [x.replace("case R", "pattern R", 1) for x in case_problems(Case(f"{rule_id}-normal-1", rule_id, "normal",
                                                                             "hidden", item), adapter, pkg, importable,
                                                                        new_names, pin_names, adapter.test_import_roots)
            if "expect" not in x]
    out += mock_problems([item], targets)
    return out


def values_problems(cases: list[CaseValues], p: CallPattern, rule_id: str, kinds: list[str], adapter: Any, pkg: str,
                    importable: dict[str, list[str]], new_names: list[str], pin_names: dict[str, set[str]],
                    targets: list[str], *, exact_kinds: bool = True) -> list[str]:
    """C3b: every case fills exactly the pattern's slots, the kinds are right, and the rendered case passes
    the same static checks as a free-form case (names, exceptions, the pin-also-raises rule)."""
    out: list[str] = []
    declared = {s.name for s in p.slots}
    have = {c.kind for c in cases}
    if exact_kinds:
        missing = [k for k in kinds if k not in have]
        if missing:
            out.append(f"cover every required kind for {rule_id}: missing {missing}")
    extra = sorted(have - set(kinds))
    if extra:
        out.append(f"only these kinds are allowed for {rule_id}: {kinds}; remove {extra}")
    for i, cv in enumerate(cases, 1):
        if set(cv.slots) != declared:
            out.append(f"case {i}: fill exactly the slots {sorted(declared)} (got {sorted(cv.slots)})")
            continue
        if p.type == "call" and isinstance(cv.expected, CliResult):
            out.append(f"case {i}: a call pattern expects 'returns', 'returns_bytes' or 'raises', not 'cli'")
            continue
        if p.type == "cli" and not isinstance(cv.expected, CliResult):
            out.append(f"case {i}: a cli pattern expects kind 'cli' (exit_code and output_fragment)")
            continue
        item = render_item(p, cv)
        guards = rule_id == "*"
        probs = case_problems(Case(f"{rule_id}-{cv.kind}-{i}", rule_id, cv.kind, "hidden", item), adapter, pkg,
                              importable, [] if guards else new_names, pin_names, adapter.test_import_roots)
        out += [re.sub(r"^case \S+:", f"case {i}:", x) for x in probs]
        out += [x.replace("case 1:", f"case {i}:") for x in mock_problems([item], targets)]
    return out


def input_key(cv: CaseValues) -> str:
    return repr(sorted((k, py_value(v)) for k, v in cv.slots.items()))


def dedupe(cases: list[CaseValues]) -> tuple[list[CaseValues], list[int]]:
    """Code drops exact duplicate inputs itself (Stage 2); returns the kept cases and the dropped indexes."""
    seen: set[str] = set()
    kept, dropped = [], []
    for i, cv in enumerate(cases):
        k = input_key(cv)
        if k in seen:
            dropped.append(i)
            continue
        seen.add(k)
        kept.append(cv)
    return kept, dropped


NUM = re.compile(r"(?<![\w.])-?\d+(?![\w.])")


def boundary_inputs(normal: CaseValues, rule_text: str, existing: list[CaseValues], limit: int = 3) -> list[dict[str, Any]]:
    """Boundary inputs code can derive from a normal case (Stage 1.3): for an integer slot whose value the
    rule states, n-1 and n+1 (first); for a list slot, the empty list and its first item alone. Inputs
    already present are skipped. Expected results are not invented here: the caller asks the model
    (C3b-fill), since a rule rarely states the result for an input next to the one it names."""
    stated = {int(x) for x in NUM.findall(rule_text)}
    have = {input_key(c) for c in existing}
    numeric: list[tuple[str, Any]] = []
    lists: list[tuple[str, Any]] = []
    for name, v in normal.slots.items():
        if isinstance(v, int) and not isinstance(v, bool) and v in stated:
            numeric += [(name, v - 1), (name, v + 1)]
        elif isinstance(v, list) and v:
            lists += [(name, [])] + ([(name, v[:1])] if len(v) > 1 else [])
    out: list[dict[str, Any]] = []
    for name, nv in numeric + lists:
        slots = {**normal.slots, name: nv}
        probe = CaseValues(kind="boundary", slots=slots, expected={"kind": "returns", "value": None})
        if input_key(probe) not in have:
            have.add(input_key(probe))
            out.append(slots)
        if len(out) >= limit:
            break
    return out
