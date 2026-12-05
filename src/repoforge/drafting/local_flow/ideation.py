"""B. Feature ideation: the model proposes small ideas (best-of-8); code filters and ranks them.

Filters (each failure is fed back verbatim on a retry):
* the idea's tags equal the brief's cell;
* its anchors are anchors of the context pack;
* its names fit the API surface; new names are absent at the pin and in upstream history after it
  (novelty + contamination, ``generation.novelty``); owners of new parameters/members exist; names
  whose behaviour changes exist;
* it is not a near-duplicate of an existing task (same new name, or a near-identical name *and* an
  anchor that task already touches: the function-overlap rule of ``docs/variation.md``);
* it is small (estimated changed lines).

Ranking (deterministic, lower is better): anchors already touched by existing tasks, estimated size,
number of new names, candidate order.
"""

from __future__ import annotations

import difflib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from repoforge.drafting.local_flow.grounding import ContextPack
from repoforge.drafting.local_flow.models import Idea
from repoforge.generation import checks, novelty
from repoforge.packaging.factory import find_contracts

MAX_IDEA_LINES = 80


@dataclass
class ExistingTask:
    id: str
    title: str
    new_names: list[str]
    functions: set[str]


def existing_tasks(contract_roots: list[Path], clone: Path) -> list[ExistingTask]:
    from repoforge.packaging.variation import measure

    dirs = [d for r in contract_roots if r.is_dir() for d in find_contracts(r)]
    rows = {r.loaded.contract.task.id: r for r in measure(dirs, clone)} if dirs else {}
    out = []
    for d in dirs:
        import tomllib

        task = tomllib.loads((d / "contract.toml").read_text(encoding="utf-8"))["task"]
        gen = d / "generation.json"
        names = json.loads(gen.read_text(encoding="utf-8")).get("new_public_names", []) if gen.is_file() else []
        row = rows.get(task["id"])
        out.append(ExistingTask(task["id"], task["title"], names, set(row.functions) if row else set()))
    return out


def _exists(dotted: str, module: str, pin_names: dict[str, set[str]]) -> bool:
    parts = dotted.strip().partition("(")[0].split(".")
    return bool(parts) and parts[0] == module and checks._resolve(parts[1:], module, pin_names, set(), {}) is None


def normalise_idea(idea: Idea, study: dict[str, Any]) -> list[str]:
    """Mechanical fixes code can make itself; returns what changed (for the step log).

    'pkg.mod.new_func(a=, b=)' for a function that does not exist at the pin is the new function
    'pkg.mod.new_func' (its parameters belong in the C1 signature); only an existing callable may carry
    '(param=)', which means a new parameter."""
    pkg = study["module"]
    pin = checks.pin_import_names(study)
    fixed, out = [], []
    for n in idea.new_names:
        head, paren, _ = n.partition("(")
        if paren and not _exists(head, pkg, pin):
            fixed.append(f"{n!r} -> {head!r}")
            n = head
        out.append(n)
    idea.new_names = out
    return fixed


def idea_problems(idea: Idea, brief: dict[str, Any], pack: ContextPack, study: dict[str, Any], clone: Path,
                  upstream_ref: str, existing: list[ExistingTask]) -> list[str]:
    cell = brief["cell"]
    pkg = study["module"]
    pin = checks.pin_import_names(study)
    p: list[str] = []
    tags = idea.tags.model_dump()
    wrong = {k: (tags[k], cell[k]) for k in ("task_type", "area", "rule_kind", "api_surface", "rule_count")
             if tags[k] != cell[k]}
    if wrong:
        p.append("tags must equal the brief exactly; wrong: " + ", ".join(f"{k}={a!r} (brief: {b!r})"
                                                                         for k, (a, b) in wrong.items()))
    ids = {a.id for a in pack.anchors}
    bad = [a for a in idea.anchors if a not in ids]
    if bad:
        p.append(f"anchors {bad} are not anchor ids from <anchors>; use ids exactly as listed: {sorted(ids)}")
    surface = cell["api_surface"]
    if surface == "changed-behaviour":
        if idea.new_names:
            p.append("api_surface 'changed-behaviour' adds no public names: new_names must be empty")
        if not idea.changed_names:
            p.append("api_surface 'changed-behaviour' needs changed_names: the existing names whose behaviour changes")
    else:
        if not idea.new_names:
            p.append(f"api_surface {surface!r} needs new_names")
        if surface == "new-parameter" and not any(n.strip().endswith("=)") for n in idea.new_names):
            p.append(f"api_surface 'new-parameter' needs a name of the form '{pkg}.mod.func(param=)'")
        if surface == "new-type" and not any("(" not in n and n.split(".")[-1][:1].isupper() for n in idea.new_names):
            p.append(f"api_surface 'new-type' needs a new class name, e.g. '{pkg}.NewType'")
        if surface == "new-function" and not any("(" not in n for n in idea.new_names):
            p.append(f"api_surface 'new-function' needs a new function or method name, e.g. '{pkg}.mod.new_func'")
    for n in idea.new_names:
        if not n.startswith(pkg + "."):
            p.append(f"new name {n!r} must start with {pkg}.")
    for n in idea.changed_names:
        if not _exists(n, pkg, pin):
            p.append(f"changed name {n!r} does not exist at the pin (see the API facts for where names live)")
    if idea.new_names:
        p += checks.owner_problems(idea.new_names, pkg, pin)
        nov = novelty.check(idea.new_names, study, clone, upstream_ref)
        p += nov.problems
        p += [f"{u['identifier']!r} appears in upstream history after the pin: the real project already did this; "
              "choose a different idea" for u in nov.upstream_later]
    taken = {n.strip() for t in existing for n in t.new_names}
    p += [f"{n!r} is already the new API of an existing task" for n in idea.new_names if n.strip() in taken]
    for t in existing:
        similar = difflib.SequenceMatcher(a=idea.name, b=t.id).ratio() >= 0.75
        if similar and set(idea.anchors) & t.functions:
            p.append(f"near-duplicate of existing task {t.id!r} (similar name and the same anchor); choose another idea")
    if idea.estimated_changed_lines > MAX_IDEA_LINES:
        p.append(f"too big: estimated_changed_lines must be at most {MAX_IDEA_LINES}")
    return p


def idea_score(idea: Idea, existing: list[ExistingTask]) -> tuple[int, int, int]:
    touched = {f for t in existing for f in t.functions}
    return (sum(1 for a in idea.anchors if a in touched), idea.estimated_changed_lines, len(idea.new_names))


FILTERS = ("tags", "anchors", "api surface", "names exist", "owners", "novelty (pin)", "contamination (upstream)",
           "near-duplicate", "size")


def filter_verdicts(problems: list[str]) -> dict[str, Any]:
    """Each filter of :func:`idea_problems` -> "pass" or the findings it produced (for the capture record)."""
    def which(p: str) -> str:
        if p.startswith("tags "):
            return "tags"
        if p.startswith("anchors "):
            return "anchors"
        if p.startswith("api_surface") or "must start with" in p:
            return "api surface"
        if p.startswith("changed name"):
            return "names exist"
        if "upstream history" in p:
            return "contamination (upstream)"
        if "already the new API" in p or "near-duplicate" in p:
            return "near-duplicate"
        if p.startswith("too big"):
            return "size"
        if "owner" in p:
            return "owners"
        return "novelty (pin)"
    out: dict[str, Any] = {f: "pass" for f in FILTERS}
    for p in problems:
        k = which(p)
        out[k] = ([] if out[k] == "pass" else out[k]) + [p]
    return out
