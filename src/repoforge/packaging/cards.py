"""``repoforge variation cards``: one behaviour-level variation card per task, computed by code, beside the strict
code-site gate (which stays the binding measure).

The rules are pre-registered in ``docs/research/variety/PREREGISTER.md`` (M1, M2):

* **card**: repository, task type, API surface, behaviour family (from the IR's operations; for a bugfix task only
  the operations the bug changes), rule and interacting-rule counts, sources, phases, code sites;
* **IR-structure distance**: 1 - Jaccard over (operation kind with its key parameters) and the contract's rule
  kinds. It is **descriptive**: the two-part duplicate measure of specgen round 2 failed its calibration.

``plan`` is the planner's hook: candidates in the least-covered (family, type, repository) cells come first.

Repository names come from each contract's adapter; nothing here names a repository.
"""

from __future__ import annotations

import itertools
import json
import statistics
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable, Sequence

from repoforge.adapters import get_adapter
from repoforge.contracts.loader import LoadedContract, load_contract
from repoforge.ir import load_feature
from repoforge.ir.models import Feature
from repoforge.packaging.variation import jaccard, reference_sites

FAMILY_PRIORITY: tuple[tuple[tuple[str, ...], str], ...] = (
    (("declare_check",), "declaration check"),
    (("help_fragment", "help_option"), "help"),
    (("prompt",), "prompt"),
    (("activate",), "flag activation"),
    (("merge",), "shared-destination merge"),
    (("conflict", "require_together"), "cross-parameter"),
    (("accumulate",), "accumulation"),
    (("validate",), "validation"),
    (("transform",), "transform"),
    (("parse",), "parsing"),
    (("extension",), "extension"),
    (("record_state",), "source reporting"),
    (("resolve_precedence",), "source precedence"),
)
EXTENSION_FAMILY = {"wrap_bulleted_list": "text layout", "callable_default": "computed default",
                    "count_value": "accumulation"}
AREA_FAMILY = {"help-formatting": "text layout", "testing": "diagnostic output", "error-reporting": "error reporting",
               "decorators": "context state", "core-context": "context state", "types": "parsing",
               "core-parsing": "source precedence"}
OWNER_SURFACE = {"Option": "Option", "Argument": "Argument", "Parameter": "Parameter", "Context": "Context",
                 "Command": "Command", "Group": "Command"}
VALUE_PHASE_OPS = frozenset({"read_source", "resolve_precedence", "parse", "transform", "validate", "conflict",
                             "require_together", "accumulate", "record_state", "activate", "merge", "extension"})


@dataclass
class Card:
    id: str
    counted: bool
    repo: str
    task_type: str
    surface: str
    family: str
    family_from: str  # "ir" | "ir (changed ops)" | "declared"
    rules: int | None
    interacting_rules: int | None
    sources: list[str] | None
    phases: list[str] | None
    sites: list[str]
    contract: str
    spec_sha256: str | None = None
    shares_spec_with: list[str] = field(default_factory=list)
    structure: list[str] | None = None  # the M2 element set


# --- from the IR ---------------------------------------------------------------------------------

def _key_params(o: Any) -> str:
    k = o.op
    if k == "read_source":
        return o.source
    if k == "resolve_precedence":
        return ">".join(o.order)
    if k == "validate":
        p = o.predicate
        bounds = [b for b in ("min", "max") if getattr(p, b, None) is not None]
        return p.kind + ("[" + ",".join(bounds) + "]" if bounds else "")
    if k == "transform":
        return o.fn.kind
    if k == "parse":
        return o.grammar.kind
    if k == "accumulate":
        return f"{o.policy}{'+max' if o.max_count is not None else ''}"
    if k == "conflict":
        return "symmetric" if o.symmetric else "one-way"
    if k == "help_fragment":
        return f"{o.slot}:{o.key}"
    if k == "declare_check":
        return ",".join(sorted({t.attr for t in o.when})) or str(o.decls_rule)
    if k == "activate":
        return ",".join(sorted(f for f in ("unset_flag_value", "default_true_sentinel", "env", "config_true",
                                           "unset_default") if getattr(o, f) is not None))
    if k == "merge":
        return f"{o.policy}{'+by-source' if o.by_source else ''}"
    if k == "format_error":
        return o.error_class
    if k == "extension":
        return o.ext
    return ""


def op_elements(f: Feature) -> set[str]:
    return {f"{o.op}({_key_params(o)})" for o in f.ops}


def family_of(f: Feature, op_ids: Iterable[str] | None = None) -> str:
    """The first family in the priority list whose operation is among ``op_ids`` (default: all operations). A
    ``format_error`` belongs to the operation that routes its failure to it."""
    ops = list(f.ops)
    if op_ids is not None:
        wanted = set(op_ids)
        routed = [o for o in ops if getattr(o, "on_error", None) in wanted]
        ops = [o for o in ops if o.id in wanted] + routed
    kinds = {o.op for o in ops}
    for group, name in FAMILY_PRIORITY:
        if kinds & set(group):
            if name == "extension":
                ext = next(o.ext for o in ops if o.op == "extension")
                return EXTENSION_FAMILY.get(ext, ext)
            return name
    return "source precedence"


def changed_ops(original: Feature, mutant: Feature) -> dict[str, str]:
    """Operation id -> kind, for every operation the mutant removes or changes."""
    a = {o.id: o.model_dump(mode="json") for o in original.ops}
    b = {o.id: o.model_dump(mode="json") for o in mutant.ops}
    return {i: a[i]["op"] for i in a if a[i] != b.get(i)}


def _op_params(o: Any) -> set[str]:
    out = set()
    if getattr(o, "param", None):
        out.add(o.param)
    out |= set(getattr(o, "params", ()) or ())
    return out


def rule_counts(f: Feature) -> tuple[int, int]:
    rules = [o for o in f.ops if o.op not in ("read_source", "format_error")]
    interacting = sum(1 for o in rules
                      if any(_op_params(o) & _op_params(p) for p in rules if p.id != o.id))
    return len(rules), interacting


def sources_of(f: Feature) -> list[str]:
    order = ("cli", "env", "config", "default")
    got = {o.source for o in f.ops if o.op == "read_source"}
    return [s for s in order if s in got]


def phases_of(f: Feature) -> list[str]:
    kinds = {o.op for o in f.ops}
    out = []
    if "declare_check" in kinds:
        out.append("declaration")
    if kinds & VALUE_PHASE_OPS:
        out.append("invocation")
    if kinds & {"help_fragment", "help_option"}:
        out.append("help")
    if "prompt" in kinds:
        out.append("prompt")
    return out


# --- API surface ---------------------------------------------------------------------------------

def _surface_of_class(name: str) -> str | None:
    if name in OWNER_SURFACE:
        return OWNER_SURFACE[name]
    return None


def surface_of(f: Feature | None, added: Sequence[str], touched: Sequence[str], adapter: Any) -> str:
    fixed = getattr(adapter, "card_surface", None)
    if fixed:  # a repository whose public additions are all of one kind (e.g. methods on schema classes)
        return fixed
    if f is not None and f.api:
        a = f.api[0]
        if a.kind == "new_type":
            return "type class"
        if a.owner in OWNER_SURFACE:
            return OWNER_SURFACE[a.owner]
        if a.kind == "new_function" and not a.owner[:1].isupper():
            return "function"
        return "type class"
    for source in (added, touched):
        classes: Counter[str] = Counter()
        for site in source:
            qual = site.split("::", 1)[1]
            head = qual.split(".")[0]
            if head.startswith("<"):
                continue
            if _surface_of_class(head):
                classes[_surface_of_class(head)] += 1  # type: ignore[index]
            elif head[:1].isupper():
                classes["type class"] += 1
            else:
                classes["function"] += 1
        if classes:
            return sorted(classes.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
    return "function"


# --- cards ---------------------------------------------------------------------------------------

def card_for(item: dict[str, Any], root: Path, clones: dict[str, Path]) -> Card:
    contract_dir = root / item["contract"]
    loaded: LoadedContract = load_contract(contract_dir)
    c = loaded.contract
    adapter = get_adapter(c.repo.adapter)
    ext = (c.extensions.model_extra or {}) if c.extensions else {}
    spec_path = contract_dir / "spec.ir.yaml"
    feature = load_feature(spec_path) if spec_path.is_file() else None

    recorded = ext.get("repoforge_sites")
    if recorded:  # computed by the adapter's own tooling at build time (non-Python sources)
        touched, added = sorted(recorded["functions"]), sorted(recorded.get("added", []))
    else:
        touched, added = reference_sites(loaded, clones[adapter.name])

    structure: list[str] | None = None
    rules = interacting = None
    sources = phases = None
    spec_sha = None
    bug = ext.get("repoforge_bug")
    if feature is not None:
        import hashlib

        spec_sha = hashlib.sha256(spec_path.read_bytes()).hexdigest()
        rules, interacting = rule_counts(feature)
        sources, phases = sources_of(feature), phases_of(feature)
        elements = op_elements(feature) | {f"rule:{k}" for k in c.task.variation.rule_kinds}
        if bug:
            mutant = load_feature(contract_dir / bug["mutant_spec"])
            changed = changed_ops(feature, mutant)
            family, family_from = family_of(feature, changed), "ir (changed ops)"
            elements |= {f"bug:{bug['mutation']}:{k}" for k in sorted(set(changed.values()))}
        else:
            family, family_from = family_of(feature), "ir"
        structure = sorted(elements)
    else:
        family, family_from = AREA_FAMILY.get(c.task.variation.area, c.task.variation.area), "declared"
    return Card(id=item["id"], counted=bool(item.get("counted")), repo=adapter.name, task_type=c.task.type,
                surface=surface_of(feature if not bug else None, added, touched, adapter), family=family,
                family_from=family_from, rules=rules, interacting_rules=interacting, sources=sources, phases=phases,
                sites=touched, contract=item["contract"], spec_sha256=spec_sha, structure=structure)


def read_sets(paths: Sequence[Path]) -> list[dict[str, Any]]:
    items: dict[str, dict[str, Any]] = {}
    for p in paths:
        for it in json.loads(p.read_text(encoding="utf-8")):
            items[it["id"]] = it
    return list(items.values())


def build_cards(items: list[dict[str, Any]], root: Path, clones: dict[str, Path]) -> list[Card]:
    cards = [card_for(it, root, clones) for it in items]
    for a in cards:
        a.shares_spec_with = sorted(b.id for b in cards
                                    if b is not a and a.spec_sha256 and b.spec_sha256 == a.spec_sha256)
    return cards


# --- measures ------------------------------------------------------------------------------------

def distance(a: Card, b: Card) -> float | None:
    if a.structure is None or b.structure is None:
        return None
    return 1.0 - jaccard(set(a.structure), set(b.structure))


def distance_summary(cards: Sequence[Card]) -> dict[str, Any]:
    counted = [c for c in cards if c.counted]
    with_ir = [c for c in counted if c.structure is not None]

    def summarise(pairs: list[tuple[Card, Card]]) -> dict[str, Any]:
        ds = [(distance(a, b), a.id, b.id) for a, b in pairs]
        if not ds:
            return {"pairs": 0, "min": None, "median": None, "closest": None}
        low = min(ds)
        return {"pairs": len(ds), "min": round(low[0], 3), "median": round(statistics.median(d for d, _, _ in ds), 3),
                "closest": [low[1], low[2]]}

    every = list(itertools.combinations(with_ir, 2))
    cross_shared = [(a, b) for a, b in every if a.repo != b.repo and a.spec_sha256 == b.spec_sha256]
    return {"counted": len(counted), "with_ir": len(with_ir), "without_ir": len(counted) - len(with_ir),
            "all_pairs": summarise(every),
            "without_cross_repo_shared_spec": summarise([p for p in every if p not in cross_shared]),
            "cross_repo_shared_spec_pairs": len(cross_shared)}


def coverage(cards: Sequence[Card]) -> Counter:
    return Counter((c.family, c.task_type, c.repo) for c in cards if c.counted)


def plan(candidates: Sequence[dict[str, Any]], cards: Sequence[Card]) -> list[dict[str, Any]]:
    """The planner hook: ``candidates`` (dicts with ``id``, ``family``, ``task_type``, ``repo``) ordered by how
    little their (family, type, repository) cell, then their family, is covered. Coverage is updated as candidates
    are taken, so a cell chosen once drops behind the other empty cells."""
    cells = coverage(cards)
    families = Counter(c.family for c in cards if c.counted)
    left = sorted(candidates, key=lambda c: c["id"])
    out: list[dict[str, Any]] = []
    while left:
        best = min(left, key=lambda c: (cells[(c["family"], c["task_type"], c["repo"])], families[c["family"]],
                                        c["id"]))
        left.remove(best)
        out.append(best)
        cells[(best["family"], best["task_type"], best["repo"])] += 1
        families[best["family"]] += 1
    return out


# --- report --------------------------------------------------------------------------------------

def _cell(v: Any) -> str:
    if v is None:
        return "n/a"
    if isinstance(v, list):
        return ", ".join(v) or "-"
    return str(v)


def grid_markdown(cards: Sequence[Card]) -> list[str]:
    counted = [c for c in cards if c.counted]
    columns = sorted({(c.repo, c.task_type) for c in counted})
    families = sorted({c.family for c in counted})
    cells = coverage(cards)
    lines = ["| behaviour family | " + " | ".join(f"{r} {t}" for r, t in columns) + " | total |",
             "|---|" + "---|" * (len(columns) + 1)]
    for fam in families:
        row = [cells[(fam, t, r)] for r, t in columns]
        lines.append(f"| {fam} | " + " | ".join(str(n) if n else "." for n in row) + f" | {sum(row)} |")
    totals = [sum(1 for c in counted if (c.repo, c.task_type) == col) for col in columns]
    lines.append("| **total** | " + " | ".join(f"**{n}**" for n in totals) + f" | **{len(counted)}** |")
    return lines


def report_markdown(cards: Sequence[Card], sets: Sequence[str]) -> str:
    counted = [c for c in cards if c.counted]
    summary = distance_summary(cards)
    lines = [
        "# Variation cards", "",
        "Generated by `repoforge variation cards` from " + ", ".join(f"`{s}`" for s in sets) + ". Do not edit.",
        "The rules are pre-registered in `docs/research/variety/PREREGISTER.md`.", "",
        "**What binds counting is the strict code-site gate** (`S_site < 0.5`, `scripts/release/nearest.py`). "
        "Everything on this page is descriptive: specgen round 2's two-part duplicate measure failed its "
        "calibration, so no distance here is used as a gate.", "",
        "## Summary", "",
        f"- counted tasks: **{len(counted)}** ({len(cards) - len(counted)} reference examples are listed, not "
        "counted)",
        f"- repositories: {len({c.repo for c in counted})} ({', '.join(sorted({c.repo for c in counted}))})",
        f"- task types: " + ", ".join(f"{t} {n}" for t, n in sorted(Counter(c.task_type for c in counted).items())),
        f"- behaviour families: {len({c.family for c in counted})}",
        f"- API surfaces: " + ", ".join(f"{t} {n}" for t, n in sorted(Counter(c.surface for c in counted).items())),
        f"- occupied (family, type, repository) cells: {len(coverage(cards))}", "",
        "## IR-structure distance (counted tasks with an IR spec)", "",
        f"{summary['with_ir']} of {summary['counted']} counted tasks have an IR spec; {summary['without_ir']} are "
        "left out of this measure.", "",
        "| pairs | number | minimum | median | closest pair |", "|---|---|---|---|---|",
    ]
    for key, label in (("all_pairs", "all"), ("without_cross_repo_shared_spec",
                                              "without cross-repository pairs sharing one spec")):
        s = summary[key]
        closest = " / ".join(f"`{x}`" for x in s["closest"]) if s["closest"] else "-"
        lines.append(f"| {label} | {s['pairs']} | {_cell(s['min'])} | {_cell(s['median'])} | {closest} |")
    lines += ["", "## Grid: counted tasks by behaviour family × repository × task type", "", *grid_markdown(cards), "",
              "## Cards", "",
              "| task | counted | repo | type | API surface | family | rules (interacting) | sources | phases | "
              "code sites | shares its spec with |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for c in sorted(cards, key=lambda c: (not c.counted, c.repo, c.task_type, c.family, c.id)):
        sites = "<br>".join(f"`{s.split('::', 1)[1]}`" for s in c.sites) or "-"
        family = c.family + (" (declared)" if c.family_from == "declared" else "")
        rules = "n/a" if c.rules is None else f"{c.rules} ({c.interacting_rules})"
        lines.append(f"| `{c.id}` | {'yes' if c.counted else 'no'} | {c.repo} | {c.task_type} | {c.surface} | "
                     f"{family} | {rules} | {_cell(c.sources)} | {_cell(c.phases)} | {sites} | "
                     f"{', '.join(f'`{x}`' for x in c.shares_spec_with) or '-'} |")
    return "\n".join(lines) + "\n"


def write_cards(set_paths: Sequence[Path], root: Path, clones: dict[str, Path], out: Path,
                json_out: Path | None = None) -> list[Card]:
    cards = build_cards(read_sets(set_paths), root, clones)
    out.parent.mkdir(parents=True, exist_ok=True)
    names = [p.relative_to(root).as_posix() if p.is_absolute() else p.as_posix() for p in set_paths]
    out.write_text(report_markdown(cards, names), encoding="utf-8", newline="\n")
    if json_out is not None:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(json.dumps({"cards": [asdict(c) for c in cards], "distance": distance_summary(cards)},
                                       indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    return cards
