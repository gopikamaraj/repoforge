"""Stage 1: the structured repo model. Built by code from the pin and existing RepoForge data; deterministic and
cached by the hash of its inputs. No model, no network.

Parts: surfaces (AST of the package where the adapter can read it, else the world engine's candidate symbols), built
behaviour with the implied rules, the capability map and gaps, the coverage grid, and the operation catalogue.
"""

from __future__ import annotations

import ast
import importlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

import yaml

from repoforge.irloop import brief as BR
from repoforge.irloop import common as K

OUT = K.ROOT / "docs" / "research" / "intent"
VERSION = "intent-repo-model/1"
TOKEN_BUDGET = 24_000


def hooks(adapter: str) -> Any:
    """The adapter's intent hooks (surfaces, implied rules, rule menu), or None when it has none."""
    try:
        return importlib.import_module(f"repoforge.adapters.{adapter}_bindings.intent")
    except ModuleNotFoundError as exc:
        if exc.name and exc.name.startswith("repoforge.adapters"):
            return None
        raise


# --- surfaces ----------------------------------------------------------------------------------------------------


def _keywords(fn: ast.FunctionDef) -> list[str]:
    a = fn.args
    return [x.arg for x in [*a.posonlyargs, *a.args, *a.kwonlyargs] if x.arg not in ("self", "cls")]


def _attributes(cls: ast.ClassDef) -> list[str]:
    out: set[str] = set()
    for n in ast.walk(cls):
        targets = n.targets if isinstance(n, ast.Assign) else ([n.target] if isinstance(n, ast.AnnAssign) else [])
        for t in (e for x in targets for e in (x.elts if isinstance(x, ast.Tuple) else [x])):
            if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id == "self":
                out.add(t.attr)
    return sorted(out)


def ast_surfaces(package_dir: Path) -> list[dict[str, Any]]:
    """Every class and function the package exports from its ``__init__``."""
    init = ast.parse((package_dir / "__init__.py").read_text(encoding="utf-8"))
    exported: dict[str, str] = {}
    for n in init.body:
        if isinstance(n, ast.ImportFrom) and n.level == 1 and n.module:
            for a in n.names:
                exported[a.asname or a.name] = n.module
    trees: dict[str, ast.Module] = {}
    out = []
    for name, module in sorted(exported.items()):
        path = package_dir / f"{module}.py"
        if not path.is_file():
            continue
        tree = trees.setdefault(module, ast.parse(path.read_text(encoding="utf-8")))
        node = next((n for n in tree.body if isinstance(n, (ast.ClassDef, ast.FunctionDef)) and n.name == name), None)
        if node is None or name.startswith("_"):
            continue
        row: dict[str, Any] = {"name": name, "module": module, "kind": "class" if isinstance(node, ast.ClassDef)
                               else "function"}
        if isinstance(node, ast.ClassDef):
            row["bases"] = [ast.unparse(b) for b in node.bases]
            init_fn = next((m for m in node.body if isinstance(m, ast.FunctionDef) and m.name == "__init__"), None)
            row["keywords"] = _keywords(init_fn) if init_fn else []
            row["attributes"] = _attributes(node)
            row["methods"] = sorted({m.name for m in node.body if isinstance(m, ast.FunctionDef)
                                     and not m.name.startswith("_")})
        else:
            row["keywords"] = _keywords(node)
        out.append(row)
    return out


def fit_surfaces(conf: dict[str, Any]) -> list[dict[str, Any]]:
    """Where the adapter cannot read the AST: the symbols the world engine listed as candidates."""
    seen: dict[str, dict[str, Any]] = {}
    for m in K.read_json(conf["fit"])["map"]:
        for c in m.get("candidates") or []:
            path, _, symbol = c.partition("::")
            if symbol:
                seen.setdefault(c, {"name": symbol, "module": path, "kind": "symbol"})
    return [seen[k] for k in sorted(seen)]


def binding_evidence() -> dict[str, list[str]]:
    """Owners the code ladder has placed code on before: the API items of specs that have a reference patch."""
    out: dict[str, set[str]] = {}
    for spec in sorted(K.ROOT.glob("contracts/**/spec.ir.yaml")):
        if not (spec.parent / "reference.diff").is_file():
            continue
        d = yaml.safe_load(spec.read_text(encoding="utf-8")) or {}
        for a in d.get("api") or []:
            owner = a.get("owner") if a.get("kind") != "new_type" else "new_type"
            out.setdefault(str(owner), set()).add(spec.parent.name)
    return {k: sorted(v) for k, v in sorted(out.items())}


def surfaces(conf: dict[str, Any]) -> list[dict[str, Any]]:
    h = hooks(conf["adapter"])
    rows = ast_surfaces(h.package_dir(K.ROOT / conf["checkout"])) if h else fit_surfaces(conf)
    bound = binding_evidence() if h else {}
    for r in rows:
        r["bound_by"] = bound.get(r["name"], [])
        r["binding"] = bool(r["bound_by"])
    return rows


# --- catalogue with slot domains ----------------------------------------------------------------------------------


def slot_domains() -> dict[str, dict[str, list[str]]]:
    """Per op, the slots whose values are a finite set (read from the IR's types)."""
    from repoforge.ir import models as M

    schema = M.Feature.model_json_schema()
    out: dict[str, dict[str, list[str]]] = {}

    def enum_of(s: dict[str, Any]) -> list[str] | None:
        if "$ref" in s:
            s = schema["$defs"][s["$ref"].rsplit("/", 1)[-1]]
        if "enum" in s:
            return [str(v) for v in s["enum"]]
        if s.get("type") == "boolean":
            return ["true", "false"]
        if s.get("type") == "array" and "items" in s:
            return enum_of(s["items"])
        for key in ("oneOf", "anyOf"):
            if key in s:
                kinds = []
                for x in s[key]:
                    d = schema["$defs"].get(x.get("$ref", "").rsplit("/", 1)[-1], {})
                    k = d.get("properties", {}).get("kind", {}).get("const")
                    if k:
                        kinds.append(k)
                return kinds or None
        return None

    for name, d in schema["$defs"].items():
        op = d.get("properties", {}).get("op", {}).get("const")
        if not op:
            continue
        out[op] = {k: v for k, v in ((k, enum_of(p)) for k, p in d["properties"].items()
                                     if k not in ("op", "id", "after", "on_error", "note")) if v}
    return out


def catalogue() -> list[dict[str, Any]]:
    domains = slot_domains()
    return [{**o, "slot_domains": domains.get(o["op"], {})} for o in BR.catalogue()]


# --- the model ----------------------------------------------------------------------------------------------------


def built(conf: dict[str, Any]) -> dict[str, Any]:
    rows, skipped, nospec = BR.built_rows(conf)
    return {"specs": rows, "unloadable": skipped, "counted_without_spec": nospec}


def cells(conf: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, Any]:
    occupied: dict[str, list[str]] = {}
    for r in rows:
        if r["origin"] == "counted":
            occupied.setdefault(f"{r['family']} x {r['interacting']}", []).append(r["id"])
    return {"grid": BR.grid(rows), "counted_cells": {k: sorted(v) for k, v in sorted(occupied.items())}}


def input_hash(conf: dict[str, Any]) -> str:
    counted, dev, nospec = BR.spec_paths(conf)
    files = [K.ROOT / conf[k] for k in ("fit", "gaps")]
    files += [K.ROOT / "world" / "graph" / n for n in ("capabilities.json", "edges.json")]
    files += [K.ROOT / "world" / "families.json", Path(__file__), Path(BR.__file__)]
    files += [p for _, p in counted + dev]
    h = hooks(conf["adapter"])
    if h:
        files += [Path(h.__file__), *sorted(h.package_dir(K.ROOT / conf["checkout"]).glob("*.py"))]
        files += sorted(K.ROOT.glob("contracts/**/spec.ir.yaml"))
    return K.sha(json.dumps([VERSION, conf["pin"], nospec] + [[p.name, K.sha(p.read_bytes().replace(b"\r\n", b"\n"))]
                                                              for p in files]))


def compact(m: dict[str, Any], level: int = 0) -> str:
    """The brief for prompts. ``level`` 1 drops capabilities already full to names, 2 also cuts scenarios."""
    L = [f"# Repository model: {m['library']} at {m['pin'][:12]}", "", "## What the repository always does"]
    L += [f"- {r['id']}: {r['rule']}" for r in m["implied_rules"]] or ["- (none recorded)"]
    L += ["", "## Gaps (peer libraries have these; this repository lacks or only partly has them)"]
    for g in m["gaps"]:
        sc = g["scenario"] if level < 2 else g["scenario"][:160]
        L.append(f"- gap_id={g['gap_id']} family={g['family']} peers={','.join(g['peers'])} "
                 f"ev={','.join(g['evidence'])} :: {g['name']}. {sc}")
    L += ["", "## Capabilities (status | family | peers | name | evidence)"]
    for c in m["capabilities"]:
        if c["status"] == "full" and level >= 1:
            continue
        L.append(f"- {c['status']} | {c['family']} | {','.join(c['peers'])} | {c['name']} | {','.join(c['evidence'])}")
    L += ["", "## Surfaces a feature can attach to (* = code has been placed there before)"]
    for s in m["surfaces"]:
        if s["kind"] == "class" or s["binding"]:
            kw = ",".join((s.get("keywords") or [])[:14])
            L.append(f"- {'*' if s['binding'] else ' '} {s['name']}({kw})")
    L += ["", "## Already built (family x interacting rules :: operations). Do not propose variants of these."]
    for r in m["built"]["specs"]:
        L.append(f"- {r['id']} [{r['family']} x {r['interacting']}] {r['graph']}")
    L += ["", "## Coverage grid (built features per family; columns 1,2,3,4+ interacting rules)"]
    for f, row in m["coverage"]["grid"].items():
        L.append(f"- {f}: " + " ".join(str(row[n]) for n in ("1", "2", "3", "4+")))
    L += ["", "## Operations"]
    for o in m["catalogue"]:
        L.append(f"- {o['op']}: {', '.join(o['params'])}")
    return "\n".join(L) + "\n"


def build(repo: str, force: bool = False) -> dict[str, Any]:
    conf = K.repo_conf(repo)
    out = OUT / "model" / repo
    key = input_hash(conf)
    meta_path = out / "meta.json"
    if not force and meta_path.is_file():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if meta["inputs_sha256"] == key and K.sha((out / "repo-model.json").read_text(encoding="utf-8")) == meta["model_sha256"]:
            return {**meta, "cached": True}
    b = built(conf)
    m = {"schema": VERSION, "repo": repo, "adapter": conf["adapter"], "library": conf["library"], "pin": conf["pin"],
         "implied_rules": hooks(conf["adapter"]).IMPLIED_RULES if hooks(conf["adapter"]) else [],
         "surfaces": surfaces(conf), "built": b, "capabilities": BR.capability_map(conf), "gaps": BR.gap_list(conf),
         "coverage": cells(conf, b["specs"]), "catalogue": catalogue()}
    level, notes = 0, []
    text = compact(m, level)
    while len(text) / BR.CHARS_PER_TOKEN > TOKEN_BUDGET and level < 2:
        level += 1
        notes.append({1: "capabilities already full left out", 2: "gap scenarios cut at 160 chars"}[level])
        text = compact(m, level)
    tokens = int(len(text) / BR.CHARS_PER_TOKEN) + 1
    if tokens > TOKEN_BUDGET:
        raise SystemExit(f"brief does not fit: about {tokens} tokens")
    body = K.dumps(m)
    K.write(out / "repo-model.json", body)
    K.write(out / "brief.txt", text)
    meta = {"repo": repo, "inputs_sha256": key, "model_sha256": K.sha(body), "brief_sha256": K.sha(text),
            "brief_chars": len(text), "brief_tokens_estimate": tokens, "compression": notes,
            "surfaces": len(m["surfaces"]), "bound_surfaces": sum(s["binding"] for s in m["surfaces"]),
            "gaps": len(m["gaps"]), "capabilities": dict(Counter(c["status"] for c in m["capabilities"])),
            "built": dict(Counter(r["origin"] for r in b["specs"])), "catalogue_ops": len(m["catalogue"]),
            "counted_cells": len(m["coverage"]["counted_cells"])}
    K.write(meta_path, K.dumps(meta))
    return {**meta, "cached": False}


def load(repo: str) -> dict[str, Any]:
    build(repo)
    return json.loads((OUT / "model" / repo / "repo-model.json").read_text(encoding="utf-8"))
