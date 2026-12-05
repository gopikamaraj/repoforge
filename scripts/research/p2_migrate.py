"""Phase 2 Stage 2.1: migrate specs to version targets (scripted; no spec is edited by hand).

Usage:
  python scripts/research/p2_migrate.py preserve <spec.ir.yaml>...          # in place
  python scripts/research/p2_migrate.py native <out-dir> <spec.ir.yaml>...  # writes <out-dir>/<name>

Both modes add ``target: {repo: click, version: <click version at the spec's commit>}``; the version is read from
the release the commit ships in: the lowest release tag containing it (P2-D8; fallback: the commit's packaging
metadata).

* ``preserve`` keeps the spec's meaning exactly. Before Phase 2 a rule a spec did not state meant the pin's rule.
  For every flag, every activation rule whose old effective value (explicit, else the pin's) equals the era
  baseline is left out (the era now supplies it); one that differs is stated explicitly on the parameter's
  activate op (created if missing). The same holds for read_source(default).none_is_unset on parameters declared
  with default=None, and for help_fragment settings and renderings. Replays must give the same verdict.
* ``native`` is what the spec would have been under the Phase 2 IR: the target is added and every explicit
  activation value equal to the era baseline is dropped; omitted rules mean the era's (no meaning preservation).

Each migrated spec records ``# migrated by scripts/research/p2_migrate.py (<mode>)`` and the list of explicit deltas
that remain, so the number of per-commit deltas the era model still needs is countable.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from repoforge.ir import eras  # noqa: E402
from repoforge.ir.models import Feature  # noqa: E402
from repoforge.ir.validation import problems  # noqa: E402

CLONE = ROOT / "workspace" / "click-full"
ACT_RULES = ("unset_flag_value", "default_true_sentinel", "env", "unset_default", "config_true")
DROPPED: list[str] = []  # native mode: explicit values that differed from the era (recorded, then dropped)
CREATED: set[str] = set()  # ids of activate ops created by the current migration
CODE_RENDER = {"empty_string": "quoted", "bool_switch": "opt-name", "bool_flag_false": "hidden"}


def git(*a: str) -> str:
    return subprocess.run(["git", "-C", str(CLONE), *a], capture_output=True, text=True, encoding="utf-8",
                          errors="replace").stdout


def version_at(rev: str) -> str:
    m = re.search(r'^version\s*=\s*"([^"]+)"', git("show", f"{rev}:pyproject.toml"), re.M)
    if m:
        return m.group(1)
    for init in ("src/click/__init__.py", "click/__init__.py"):
        m = re.search(r'^__version__\s*=\s*["\']([^"\']+)["\']', git("show", f"{rev}:{init}"), re.M)
        if m:
            return m.group(1)
    for f in ("setup.cfg", "setup.py"):
        m = re.search(r'version\s*=\s*["\']?([0-9][^"\'\s,]*)', git("show", f"{rev}:{f}"))
        if m:
            return m.group(1)
    raise SystemExit(f"no version at {rev}")


RELEASE = re.compile(r"^\d+\.\d+(\.\d+)?((a|b|rc)\d+)?$")


def release_of(commit: str) -> str:
    """P2-D8: the target version of a spec is the release its commit ships in: the lowest release tag that contains
    the commit (history metadata, not content). Fallback: the package version at the commit."""
    tags = [t for t in git("tag", "--contains", commit).split() if RELEASE.match(t)]
    if not tags:
        return version_at(commit)
    return min(tags, key=lambda t: (eras.parse_version(t), t))


def header(path: Path) -> str:
    lines = []
    for ln in path.read_text(encoding="utf-8").splitlines():
        if ln.startswith("#"):
            lines.append(ln)
        else:
            break
    return "\n".join(lines) + ("\n" if lines else "")


def migrate(path: Path, mode: str) -> tuple[dict, list[str]]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    CREATED.clear()
    DROPPED.clear()
    version = release_of(data["repo"]["commit"])
    data["target"] = {"repo": "click", "version": version}
    base = eras.era_of("click", version)
    deltas: list[str] = []
    ops = data["ops"]
    params = {p["name"]: p for p in data["command"]["params"]}
    acts = {o["param"]: o for o in ops if o["op"] == "activate"}
    for name, p in params.items():
        if p.get("kind") != "flag":
            continue
        act = acts.get(name)
        for r in ACT_RULES:
            explicit = act.get(r) if act else None
            old = explicit if explicit is not None else getattr(eras.PIN, r)
            new = getattr(base, r)
            if mode == "native":
                # every explicit activation value of a Phase 1 replay spec names an era's rule; the era supplies it
                if act is not None and explicit is not None:
                    del act[r]
                    if explicit != new:
                        DROPPED.append(f"activate {name}.{r}={explicit} (era {base.era}: {new})")
                continue
            if old == new:
                if act is not None and r in act:
                    del act[r]
            else:
                if act is None:
                    cli = [o["id"] for o in ops if o["op"] == "read_source" and o["param"] == name and o["source"] == "cli"]
                    act = {"id": f"{name}_act"[:41], "op": "activate", "param": name, "after": cli}
                    CREATED.add(act["id"])
                    ops.append(act)
                    acts[name] = act
                act[r] = old
                deltas.append(f"activate {name}.{r}={old}")
    for o in ops:
        if o["op"] == "read_source" and o.get("source") == "default":
            p = params[o["param"]]
            explicit = o.get("none_is_unset")
            old = explicit if explicit is not None else eras.PIN.none_is_unset
            if mode == "preserve" and "default" in p and p["default"] is None and old != base.none_is_unset:
                o["none_is_unset"] = old
                deltas.append(f"read_source {o['id']}.none_is_unset={old}")
            elif explicit is not None and explicit == base.none_is_unset:
                del o["none_is_unset"]
        if o["op"] == "help_fragment":
            if mode == "preserve":
                old_order = tuple(o.get("settings_order") or eras.PIN.settings_order)
                if old_order != tuple(base.settings_order) or base.settings_combine != "precedence":
                    o["settings_order"] = list(old_order)
                    o["settings_combine"] = "precedence"
                    deltas.append(f"help {o['id']}.settings_order={list(old_order)}")
                elif "settings_order" in o:
                    del o["settings_order"]
                render = dict(o.get("render") or {})
                for k, code in CODE_RENDER.items():
                    old = render.get(k, code)
                    new = base.help_render.get(k, code)
                    if old == new:
                        render.pop(k, None)
                    else:
                        render[k] = old
                        deltas.append(f"help {o['id']}.render.{k}={old}")
                if render:
                    o["render"] = render
                else:
                    o.pop("render", None)
            else:
                render = dict(o.get("render") or {})
                for k in list(render):
                    if base.help_render.get(k, CODE_RENDER.get(k)) == render[k]:
                        del render[k]
                    else:
                        deltas.append(f"help {o['id']}.render.{k}={render[k]}")
                if render:
                    o["render"] = render
                else:
                    o.pop("render", None)
    if mode == "preserve" and deltas:
        data, deltas = prune(data, deltas)
    f = Feature.model_validate(data)
    probs = problems(f)
    if probs:
        raise SystemExit(f"{path}: migrated spec is invalid: {probs}")
    return data, deltas


def _without(data: dict, delta: str) -> dict:
    import copy

    d = copy.deepcopy(data)
    kind, rest = delta.split(" ", 1)
    key, _ = rest.split("=", 1)
    if kind == "activate":
        name, rule = key.split(".", 1)
        for o in d["ops"]:
            if o["op"] == "activate" and o["param"] == name:
                o.pop(rule, None)
    elif kind == "read_source":
        oid = key.split(".", 1)[0]
        for o in d["ops"]:
            if o["id"] == oid:
                o.pop("none_is_unset", None)
    else:  # help
        oid, rest2 = key.split(".", 1)
        for o in d["ops"]:
            if o["id"] == oid:
                if rest2 == "settings_order":
                    o.pop("settings_order", None)
                    o.pop("settings_combine", None)
                else:
                    o.get("render", {}).pop(rest2.split(".", 1)[1], None)
    return d


def prune(data: dict, deltas: list[str]) -> tuple[dict, list[str]]:
    """Drop each delta the interpreter cannot observe (the mutant equivalence filter: derived cases, 1000 seeded
    random rows, declaration and help cases), one at a time, keeping the rest."""
    from repoforge.synth.mutants import equivalent

    kept = []
    for dl in deltas:
        cand = _without(data, dl)
        try:
            same = equivalent(Feature.model_validate(data), Feature.model_validate(cand))["equivalent"]
        except Exception:  # noqa: BLE001 - an invalid candidate keeps the delta
            same = False
        if same:
            data = cand
        else:
            kept.append(dl)
    # an activate op this script created and left with no rule is removed (it would only add derived cases)
    data["ops"] = [o for o in data["ops"] if not (o["op"] == "activate" and o["id"] in CREATED
                                                  and not any(r in o for r in ACT_RULES))]
    return data, kept


def main(argv: list[str]) -> int:
    mode = argv[0]
    if mode == "native":
        out_dir, specs = Path(argv[1]), [Path(x) for x in argv[2:]]
        out_dir.mkdir(parents=True, exist_ok=True)
    else:
        out_dir, specs = None, [Path(x) for x in argv[1:]]
    report = {}
    for s in specs:
        data, deltas = migrate(s, mode)
        note = (f"# migrated by scripts/research/p2_migrate.py ({mode}); target era "
                f"{eras.era_of('click', data['target']['version']).era}; explicit deltas left: "
                f"{json.dumps(deltas) if deltas else 'none'}"
                + (f"; dropped era-naming values: {json.dumps(DROPPED)}" if DROPPED else "") + "\n")
        text = header(s) + note + yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=120)
        dst = (out_dir / s.name) if out_dir else s
        dst.write_text(text, encoding="utf-8", newline="\n")
        report[s.name] = {"version": data["target"]["version"],
                          "era": eras.era_of("click", data["target"]["version"]).era, "deltas": deltas}
        print(f"{s.name:<22} {data['target']['version']:<12} era {report[s.name]['era']:<6} deltas {deltas}")
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
