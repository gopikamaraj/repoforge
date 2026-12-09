"""Names derived by code from the rules a choice states (gate 2: a name cannot contradict the behaviour).

Neither a model nor a person picks a type or parameter name: the type name is a concatenation of one fixed word per
rule (and slot value), and the parameter name follows the kind of value. The same choice always gives the same name.
"""

from __future__ import annotations

from typing import Any, Callable

PATTERN_WORDS = {"[a-z]+": "Letters", "[0-9]+": "Digits", "[a-z0-9]+": "Alnum", "[A-Z]+": "Capitals"}
UNIT_WORDS = {"duration": "Duration", "bytes": "ByteSize", "count": "Quantity"}
#: rule -> word, in the order the words are written (normalise, check, shape)
ORDER = ("strip", "lower", "pattern", "range-min", "range-max", "units", "one-of", "key-value", "split-env",
         "value-map", "extensions")
TABLE_WORDS = {"levels": "Level", "sizes": "Size", "speeds": "Speed"}  # v1.9 E5
SUFFIX_WORDS = {"data": "DataFile", "text": "TextFile", "archive": "ArchiveFile"}  # v1.9 E6


def _rules(choice: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {r["rule"]: r for r in choice.get("rules") or []}


def type_words(choice: dict[str, Any]) -> list[str]:
    r = _rules(choice)
    words: list[str] = []
    for rid in ORDER:
        if rid not in r:
            continue
        if rid == "strip":
            words.append("Trimmed")
        elif rid == "lower":
            words.append("Lowercased")
        elif rid == "pattern":
            words.append(PATTERN_WORDS[r[rid]["pattern"]])
        elif rid == "range-min":
            words.append(f"AtLeast{int(r[rid]['limit'])}")
        elif rid == "range-max":
            words.append(f"AtMost{int(r[rid]['limit'])}")
        elif rid == "units":
            words.append(UNIT_WORDS[r[rid]["unit"]])
        elif rid == "one-of":
            words.append("Color")  # menu.ONE_OF_SETS["c1"]: red, green, blue
        elif rid == "key-value":
            words.append("Pair")
        elif rid == "split-env":
            words.append("EnvList")
        elif rid == "value-map":
            words.append(TABLE_WORDS[r[rid].get("table") or "levels"] + "Scale")
        elif rid == "extensions":
            words.append(SUFFIX_WORDS[r[rid].get("suffixes") or "data"] + "Name")
    if "value-map" in r or "extensions" in r:
        return words
    if not {"units", "one-of", "key-value"} & set(r):
        words.append("Text")
    elif "one-of" in r:
        words.append("Name")
    return words


def type_name(choice: dict[str, Any], is_new: Callable[[str], bool]) -> str:
    """The derived name, with a fixed suffix when the repository or a counted task already uses it."""
    base = "".join(type_words(choice))
    for suffix in ("", "Type", "Param", "Value"):
        if is_new(base + suffix):
            return base + suffix
    raise ValueError(f"no free name for {base}")


def keyword_name(rule_id: str, is_new: Callable[[str], bool]) -> str:
    """v1.9: the keyword name of an Option-keyword rule: the first of its stems (then qualified variants) that is
    new in the repository."""
    from repoforge.intent import menu as MN

    names = MN.free_names(MN.RULES[rule_id], is_new)
    if not names:
        raise ValueError(f"no free keyword name for {rule_id}")
    return names[0]


def param_name(target: str, choice: dict[str, Any]) -> str:
    r = _rules(choice)
    if target == "pair":
        return "source"
    if target in ("arg-text", "arg-var"):
        return "label"
    if target == "opt-int":  # v1.9: plain options with configuration keywords
        return "level"
    if target == "opt-text":
        return "region"
    if "units" in r:
        return "amount"
    if "key-value" in r:
        return "setting"
    if "one-of" in r:
        return "color"
    return "text"
