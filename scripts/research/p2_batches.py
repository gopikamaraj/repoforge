"""Phase 2 Stage 1.2/1.3: scope marks (from the message and CHANGES entry only), the era-stress batch and the three
blind batches B1, B2, B3.

Scope marks were written by this session after reading only evidence/01/read/<sha8>.txt (modern pool) and
evidence/01/read-era/<sha8>.txt (older pool, read in seeded-shuffle order until 8 in-scope commits were found).
In scope: option, argument, parameter, type, default, envvar or parameter-help behaviour. Out of scope: anything
else (command dispatch, groups, context plumbing, completion, console I/O, packaging).

B1/B2/B3: the in-scope modern commits, sorted by full sha, shuffled with random.Random(20261127), cut into three
batches of equal size floor(n / 3) (at most 10). Commits left over stay blind and unmeasured (reserve).
Writes docs/research/phase2/evidence/batches.json.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EV = ROOT / "docs" / "research" / "phase2" / "evidence"
SEED = 20261127

SCOPE_MODERN = {
    "9f9b149e": (True, "option behaviour: a new --version option decorator whose output comes from a callback"),
    "b4df3b9c": (True, "option/argument declaration: decorators reusable when cls= is passed"),
    "985ca165": (True, "parameter help: an invalid default does not prevent showing help"),
    "83af9bb5": (True, "argument + envvar: nargs=-1 uses the envvar only when no command-line values are given"),
    "21a68bd1": (False, "a decorator passing a key from Context.meta: context plumbing, not a parameter"),
    "1cb86096": (True, "default: TypeError for a non-iterable default of multiple / nargs>1"),
    "6d64ca5d": (True, "type: Path(path_type=pathlib.Path) returns a path object"),
    "05c38db2": (True, "option prompt: the option callback validates a prompted value"),
    "32eec714": (True, "parameter help: a show_default string is shown when default is None"),
    "d314f45b": (True, "option: a non-flag option given without a value uses flag_value or prompts"),
    "25a88794": (True, "default: nargs>1 defaults to None, multiple / nargs=-1 to ()"),
    "e79c2b47": (True, "default: the default is processed like other values (several CHANGES entries)"),
    "94cc293e": (True, "default: default=tuple with multiple=True"),
    "27ec9387": (True, "option parsing: difflib suggestions for an unknown long option"),
    "3f17cd89": (False, "Group accepts a list of commands: command dispatch"),
    "a2b13e9b": (True, "parameter help: a context's show_default defaults to the parent context's"),
    "e389b5ee": (True, "option declaration: suggests renaming 'name' to '--name'"),
    "75b708a1": (True, "type: FloatRange min/max can be exclusive"),
    "89349070": (False, "Context.with_resource / ExitStack: context resources"),
    "c4659126": (False, "Group.command_class / group_class: command dispatch"),
    "dee49e50": (False, "Context.formatter_class / Command.context_class: context plumbing"),
    "ca4e4d96": (False, "Command.context_class: context plumbing"),
    "f1a41de4": (True, "parameter help: boolean flags show the flag name as their default"),
    "3d3ea9c6": (True, "argument/option + envvar: nargs=-1 / nargs>1 from envvar and default"),
    "7de47088": (True, "option declaration: duplicate flag names raise ValueError"),
    "af24c8de": (True, "parameter source: the context records where a parameter's value came from"),
    "5bbe6b49": (False, "repr of Command: not parameter behaviour"),
}
# Older pool, in seeded-shuffle order (random.Random(SEED).shuffle of the older commits sorted by sha), read until
# 8 in-scope commits were found.
SCOPE_OLDER = [
    ("04127558", False, "result callbacks for groups: command dispatch"),
    ("bcf8fece", False, "unicode console support for Python 2: console I/O"),
    ("38b3b415", True, "option parsing: alternative prefix characters"),
    ("639daa4f", False, "short help width of commands: command help formatting"),
    ("1ac1fb35", True, "parameter help: help text for dynamic (callable) default values"),
    ("f7c124ed", True, "type: tuple types"),
    ("b0621f0a", False, "autocompletion on Param: shell completion (out of scope)"),
    ("2be59231", True, "type: FloatRange"),
    ("5381d65d", True, "parameter processing: a defined callback evaluation order"),
    ("8512acdd", False, "object ensuring on the context: context plumbing"),
    ("cbe8b00d", False, "vendoring support: packaging"),
    ("e68766c3", False, "required arguments on command groups (chain mode): command dispatch"),
    ("81930b58", True, "option: count options and int ranges"),
    ("51ebc82f", False, "notes on unicode on Python 3: documentation"),
    ("2e8354a8", True, "argument/option: nargs in other places"),
    ("02ea9ee7", True, "option prompt: the choices are listed in the prompt"),
]


def main() -> int:
    pool = json.loads((EV / "pool.json").read_text(encoding="utf-8"))
    modern = {c["sha"][:8]: c for c in pool["modern"]}
    older = {c["sha"][:8]: c for c in pool["older"]}
    assert set(SCOPE_MODERN) == set(modern), set(SCOPE_MODERN) ^ set(modern)
    in_scope = sorted((modern[s]["sha"] for s, (ok, _) in SCOPE_MODERN.items() if ok))
    rng = random.Random(SEED)
    shuffled = list(in_scope)
    rng.shuffle(shuffled)
    size = min(10, len(shuffled) // 3)
    batches = {f"B{i + 1}": shuffled[i * size:(i + 1) * size] for i in range(3)}
    reserve = shuffled[3 * size:]
    era = [older[s]["sha"] for s, ok, _ in SCOPE_OLDER if ok][:8]

    def row(c: dict, why: str, ok: bool) -> dict:
        return {"sha": c["sha"], "date": c["date"], "subject": c["subject"], "parent_version": c["parent_version"],
                "in_scope": ok, "scope_reason": why}

    doc = {
        "seed": SEED, "filter": pool["filter"], "batch_size": size,
        "scope_rule": "from the commit message and CHANGES entry only (evidence/01/read*, nothing else opened)",
        "modern_scope": [row(modern[s], why, ok) for s, (ok, why) in sorted(SCOPE_MODERN.items())],
        "older_scope_read_in_order": [row(older[s], why, ok) for s, ok, why in SCOPE_OLDER],
        "in_scope_modern": len(in_scope),
        "batches": {k: [{"sha": s, "subject": modern[s[:8]]["subject"], "parent_version": modern[s[:8]]["parent_version"]}
                        for s in v] for k, v in batches.items()},
        "reserve_unmeasured": [{"sha": s, "subject": modern[s[:8]]["subject"]} for s in reserve],
        "era_stress": [{"sha": s, "subject": older[s[:8]]["subject"], "parent_version": older[s[:8]]["parent_version"]}
                       for s in era],
        "status": {"B1": "blind", "B2": "blind", "B3": "blind", "era_stress": "blind", "reserve": "blind"},
    }
    (EV / "batches.json").write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8", newline="\n")
    for k, v in batches.items():
        print(k, [s[:8] for s in v])
    print("reserve", [s[:8] for s in reserve], "era-stress", [s[:8] for s in era])
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
