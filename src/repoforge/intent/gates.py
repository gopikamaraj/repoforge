"""The code checks a set-B task must pass before Docker (gates 1, 2, 4 and 7). Each returns the problems found."""

from __future__ import annotations

import re
from typing import Any

from repoforge.intent import builder as B
from repoforge.intent import menu as MN
from repoforge.intent import naming, space

CHECKS = frozenset({"pattern", "one-of", "key-value", "units"})
#: which behaviour answers which world-engine gap (matched on the gap's name). A gap not listed here fits no rule
#: the factory can build, so no set-B task may cite it. Written for this run; see DECISIONS FS-D5.
GAP_FIT: dict[str, str] = {"restrict values to custom enums": "enum",
                           "combine multiple argument validation rules": "combine",
                           # v1.9 (docs/v19/DESIGN.md §1): one entry per gap a new operation answers
                           "inheriting arguments from parent parsers": "config",
                           "support foreign enum values": "map",
                           "flag value file completion with extensions": "suffix",
                           "setting default values for processed options": "default"}
#: v1.9: what each new kind of gap needs among the chosen rules
GAP_NEEDS: dict[str, frozenset[str]] = {"config": frozenset({"config-key", "config-section"}),
                                        "map": frozenset({"value-map"}), "suffix": frozenset({"extensions"}),
                                        "default": frozenset({"default-extend"})}
#: every kind of gap and the rules that can answer it (the gap coverage on the World engine's Gaps page reads this)
GAP_ANSWERS: dict[str, frozenset[str]] = {"enum": frozenset({"one-of", "value-map"}), "combine": CHECKS, **GAP_NEEDS}


def rule_set(choice: dict[str, Any]) -> frozenset[str]:
    return frozenset(r["rule"] for r in choice.get("rules") or [])


def fit_problem(gap_name: str, rules: frozenset[str]) -> str | None:
    kind = GAP_FIT.get(gap_name.strip().lower())
    if kind is None:
        return "the factory has no rule that answers this gap"
    if kind == "enum" and not rules & GAP_ANSWERS["enum"]:  # v1.9 E5: the mapping half of the gap
        return "a custom-enum gap needs the one-of rule"
    if kind == "combine" and not (len(rules) >= 2 and rules & CHECKS):
        return "this gap needs at least two rules, at least one of them a check"
    if kind in GAP_NEEDS and not rules & GAP_NEEDS[kind]:
        return f"this gap needs one of {', '.join(sorted(GAP_NEEDS[kind]))}"
    if "default-extend" in rules and kind != "default":  # v1.9 E3 (V19-D24): a new operation cites its own gap
        return "default-extend answers only the gap about default values for processed options"
    return None


def default_problems(spec: dict[str, Any]) -> list[str]:
    """v1.9 E3 (V19-D24): with a default_rule, the declared default must pass the option's own rules, else nothing
    given is an error and the extension states nothing."""
    if not any(o.get("op") == "default_rule" for o in spec.get("ops") or []):
        return []
    from repoforge.ir.interpreter import Interpreter, Invocation, Unsupported
    from repoforge.ir.models import Feature

    try:
        out = Interpreter(Feature.model_validate(spec)).run(Invocation())
    except Unsupported as exc:
        return [f"the declared default cannot be modelled: {exc}"]
    return [f"the declared default is rejected by the option's own rules: {out.error.message}"] if out.error else []


def open_gaps(model: dict[str, Any]) -> list[dict[str, Any]]:
    return [g for g in model["gaps"] if g["evidence"] and g["name"].strip().lower() in GAP_FIT]


def pure_problems(spec: dict[str, Any], choice: dict[str, Any], pin: dict[str, str]) -> list[str]:
    """Gate 1: every string of the spec comes from code templates and the enumerated choice. The spec is rebuilt from
    the choice and must be equal, so no free text can have entered it."""
    again, _ = MN.assemble(choice, pin)
    again, _ = B.complete(again, pin["adapter"])
    again["provenance"] = spec.get("provenance")
    return [] if again == spec else [f"spec differs from the code assembly in: "
                                     f"{sorted(k for k in set(again) | set(spec) if again.get(k) != spec.get(k))}"]


def instruction_problems(f: Any, instruction: str) -> list[str]:
    """Gate 1: every behavioural op has its numbered rule line."""
    section = instruction.split("## Rules", 1)[-1].split("## Errors", 1)[0]
    out = []
    for o in f.ops:
        if o.op in ("read_source", "format_error") or (o.op == "help_fragment" and o.slot != "extra"):
            continue
        if f"({o.id})" not in section:
            out.append(f"no rule line for {o.op} {o.id}")
    return out


def name_problems(f: Any, choice: dict[str, Any], is_new: Any) -> list[str]:
    """Gate 2: the type and parameter names are the ones code derives from the rules, and nothing else."""
    out = []
    if MN.TARGETS[choice["target"]]["domain"] == "typed":
        want = space.finish(choice, is_new)
        names = [a.name for a in f.api if a.kind == "new_type"]
        if names != [want["type_name"]]:
            out.append(f"type name {names} is not the derived {want['type_name']}")
        if not want["type_name"].startswith("".join(naming.type_words(choice))):
            out.append("type name does not spell the rules")
    if choice["param_name"] != naming.param_name(choice["target"], choice):
        out.append("parameter name is not the derived one")
    return out


FORBIDDEN = [re.compile(p) for p in (
    r"\b(import|from)\s+(socket|subprocess|urllib|http|requests|ftplib|smtplib|ctypes|pickle|multiprocessing)\b",
    r"(?<![\w.])(eval|exec|compile|__import__)\s*\(", r"os\.(system|popen|remove|unlink|rmdir|exec|spawn)",
    r"\bshutil\.(rmtree|move)\b", r"\bopen\s*\(")]


def _added(patch: str) -> list[str]:
    return [ln[1:] for ln in patch.splitlines() if ln.startswith("+") and not ln.startswith("+++")]


def code_problems(patches: dict[str, str], tests: str) -> list[str]:
    """Gate 7: no network, subprocess, eval, deletion or file access in the solution, wrong patches or tests."""
    out = []
    for name, lines in [(n, _added(p)) for n, p in patches.items()] + [("tests", tests.splitlines())]:
        for ln in lines:
            hit = next((r.pattern for r in FORBIDDEN if r.search(ln)), None)
            if hit:
                out.append(f"{name}: {ln.strip()[:80]}")
                break
    return out
