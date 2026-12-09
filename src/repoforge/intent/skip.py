"""v1.9 (V19-D4): the committed factory tasks every new run must skip.

``setb.previous_tasks`` reads earlier runs under ``docs/research/factory-set/runs/``. The release does not ship those
folders, so a fresh run had an empty skip list and re-created set-B tasks. This module reads the committed tasks
themselves:

* ``examples/factory-set/<id>/`` (set B: provenance records the rule set, attach point, cell and type name);
* ``examples/factory-run/<repo>/<run>/<id>/`` (the earlier ``factory run`` packages: their rule sets are read back from
  their specs by code, :func:`rules_of`).

For each it returns the same record ``previous_tasks`` returns (rules, target, cell, type name, spec, and the
reference's changed functions and line elements for the code-site gate).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from repoforge.irloop import common as K

SET_B = K.ROOT / "examples" / "factory-set"
FACTORY_RUN = K.ROOT / "examples" / "factory-run"
V19 = K.ROOT / "examples" / "v19"  # the accepted v1.9 tasks (scripts/v19/collect.py), not counted


def rules_of(f: Any) -> list[str]:
    """The menu rule ids a spec's ops state (code reads them back; no model)."""
    out: set[str] = set()
    choice_params = {p.name for p in f.command.params if p.type == "Choice"}
    for o in f.ops:
        k = o.op
        if k == "validate":
            pr = o.predicate
            if pr.kind == "regex":
                out.add("pattern")
            elif pr.kind == "one_of" and o.param not in choice_params:
                out.add("one-of")
            elif pr.kind in ("length", "range"):
                for side in ("min", "max"):
                    if getattr(pr, side) is not None:
                        out.add(f"{pr.kind}-{side}")
        elif k == "transform":
            out.add({"lower": "lower", "strip": "strip", "clamp": "clamp-max"}[o.fn.kind])
        elif k == "parse":
            out.add({"number_with_units": "units", "key_value": "key-value",
                     "list_with_separator": "split-env"}.get(o.grammar.kind, o.grammar.kind))
        elif k == "accumulate" and o.max_count is not None:
            out.add("max-uses")
        elif k == "resolve_precedence" and list(o.order)[:1] == ["env"]:
            out.add("env-first")
        elif k == "record_state":
            out.add("report-source")
        elif k == "conflict":
            out.add("conflicts-with")
        elif k == "require_together":
            out.add("group-together" if f.command.api_args else "needs-with")
        elif k == "help_fragment" and o.slot == "extra" and o.key == "attr":
            out.add("help-show")
    return sorted(out)


def _target_of(f: Any) -> str:
    """The attach point a factory-run spec uses (its first parameter and whether it is a new type)."""
    p = f.command.params[0]
    new_types = {a.name for a in f.api if a.kind == "new_type"}
    if p.type in new_types:
        return "type-multi" if p.multiple else ("type-arg" if p.kind == "argument" else "type-opt")
    return "opt-text"


def committed_tasks(conf: dict[str, Any]) -> list[dict[str, Any]]:
    """Every committed factory task of the repository ``conf`` names (set B and the factory-run packages)."""
    from repoforge.ir.validation import load_feature
    from repoforge.irloop import stages as ST

    out: list[dict[str, Any]] = []
    rows: list[tuple[str, Path, dict[str, Any]]] = []
    for d in sorted(SET_B.glob("*/provenance.json")):  # set B tasks of this repository's pin
        spec = d.parent / "contract" / "spec.ir.yaml"
        if spec.is_file() and load_feature(spec).repo.commit == conf["pin"]:
            rows.append(("set-b", d.parent, json.loads(d.read_text(encoding="utf-8"))))
    for d in sorted((FACTORY_RUN / conf["name"]).glob("*/*/provenance.json")):
        rows.append((f"factory-run/{d.parent.parent.name}", d.parent, json.loads(d.read_text(encoding="utf-8"))))
    for origin, task_dir, prov in rows:
        spec = task_dir / "contract" / "spec.ir.yaml"
        if not spec.is_file():
            continue
        f = load_feature(spec)
        patch = (task_dir / "contract" / "reference.diff").read_bytes().decode("utf-8")
        fns, lines = ST.diff_elements(patch, conf)
        type_name = prov.get("type_name") or next((a.name for a in f.api if a.kind == "new_type"), "")
        out.append({"run": origin, "pid": f"{origin}/{task_dir.name}",
                    "rules": sorted(prov.get("rules") or rules_of(f)),
                    "target": prov.get("attach_point") or prov.get("surface") or _target_of(f),
                    "cell": prov["cell"], "type_name": type_name,
                    "spec": spec.relative_to(K.ROOT).as_posix(),
                    "functions": sorted(fns), "lines": sorted(lines)})
    return out


def committed_v19(conf: dict[str, Any]) -> list[dict[str, Any]]:
    """The committed v1.9 tasks of this repository's pin, in ``committed_tasks``' shape. Used only by page-made runs
    (``setb.APART``), so the runs that were made before these tasks were committed replay unchanged."""
    from repoforge.ir.validation import load_feature
    from repoforge.irloop import stages as ST

    out: list[dict[str, Any]] = []
    for d in sorted(V19.glob("*/provenance.json")):
        spec = d.parent / "contract" / "spec.ir.yaml"
        if not spec.is_file():
            continue
        f = load_feature(spec)
        if f.repo.commit != conf["pin"]:
            continue
        prov = json.loads(d.read_text(encoding="utf-8"))
        patch = (d.parent / "contract" / "reference.diff").read_bytes().decode("utf-8")
        fns, lines = ST.diff_elements(patch, conf)
        out.append({"run": "v1.9", "pid": f"v1.9/{d.parent.name}", "rules": sorted(prov["rules"]),
                    "target": prov["attach_point"], "cell": prov["cell"], "type_name": prov["type_name"],
                    "spec": spec.relative_to(K.ROOT).as_posix(), "functions": sorted(fns), "lines": sorted(lines)})
    return out


def committed_words() -> set[str]:
    """Identifiers in the committed factory tasks' instructions and task files (they are not new names)."""
    import re

    words: set[str] = set()
    for root in (SET_B, FACTORY_RUN):
        for p in root.rglob("*"):
            if p.is_file() and p.name in ("instruction.md", "task.toml"):
                words.update(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", p.read_text(encoding="utf-8", errors="replace")))
    return words
