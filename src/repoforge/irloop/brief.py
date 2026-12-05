"""Stage 1: the structured brief of a repository. Deterministic, no model, no network.

Parts: the capability map (world engine), the operation catalogue and IR schema, what is built (op graphs), the
coverage grid (family x number of interacting rules) and the gap list. Cached by the hash of its inputs.
"""

from __future__ import annotations

import json
import typing
from collections import Counter
from pathlib import Path
from typing import Any

from repoforge.ir import models as M
from repoforge.irloop import common as K

TOKEN_BUDGET = 24_000
CHARS_PER_TOKEN = 3.0  # conservative: the model's own count is recorded at the first live call
VERSION = "irloop-brief/1"

EFFECTS = {  # effect tags per operation, from the world engine's tag vocabulary
    "read_source": ["reads-input", "reads-env", "reads-config"], "resolve_precedence": ["pure"],
    "parse": ["pure", "raises-error"], "validate": ["pure", "raises-error"], "conflict": ["pure", "raises-error"],
    "require_together": ["pure", "raises-error"], "accumulate": ["pure", "raises-error"], "transform": ["pure"],
    "format_error": ["raises-error", "writes-output"], "record_state": ["pure"], "activate": ["pure"],
    "merge": ["pure", "raises-error"], "declare_check": ["raises-error"], "help_fragment": ["writes-output"],
    "help_option": ["writes-output"], "prompt": ["reads-input", "writes-output"], "extension": ["pure"],
}

CHECKER_RULES = """Rules the checker enforces (a spec that breaks one is rejected):
- ids are lower_snake_case; the feature id is lower-case-with-dashes; every op id is unique.
- command.params is the fixture command that exercises the feature. An option has kind "option" and decls like ["--name"]; an argument has kind "argument" and no decls. A param that reads env needs envvar.
- api lists the NEW public API the feature adds (at least one item), e.g. {"kind":"new_parameter","owner":"Option","name":"max_total","value_type":"int","signature":"Option(..., max_total=None)","doc":"..."}. A new_parameter must be set on a fixture param through api_args (or command.api_args). Its name must not already exist in the library.
- every param has one read_source op per source it reads (cli, env, config, default); resolve_precedence lists exactly those sources in "order" and consumes them in "after".
- transform and validate consume (after) a resolve_precedence, parse, transform or validate op of the same param.
- validate, parse, conflict, require_together, merge and a capped accumulate need on_error naming a format_error op; every format_error is used. The placeholders of its template equal the keys of "fields"; field values come from the field list below.
- use only values that make the rule observable: some input must pass and some must fail."""


def _type(s: dict[str, Any]) -> str:
    if "$ref" in s:
        return s["$ref"].rsplit("/", 1)[-1]
    if "const" in s:
        return json.dumps(s["const"])
    if "enum" in s:
        return "|".join(json.dumps(v) for v in s["enum"])
    for k in ("anyOf", "oneOf"):
        if k in s:
            return "|".join(_type(x) for x in s[k])
    t = s.get("type")
    if t == "array":
        if "prefixItems" in s:
            return "[" + ",".join(_type(x) for x in s["prefixItems"]) + "]"
        return "list[" + _type(s.get("items") or {}) + "]"
    if t == "object":
        return "object"
    return t or "any"


def strip_schema(s: Any) -> Any:
    """A JSON schema without titles, descriptions and defaults (they cost tokens and constrain nothing)."""
    if isinstance(s, dict):
        return {k: ({n: strip_schema(v) for n, v in val.items()} if k in ("properties", "$defs") else strip_schema(val))
                for k, val in s.items() for val in [val] if k not in ("title", "description", "default")}
    if isinstance(s, list):
        return [strip_schema(x) for x in s]
    return s


def feature_schema() -> dict[str, Any]:
    return strip_schema(M.Feature.model_json_schema())


def catalogue() -> list[dict[str, Any]]:
    from repoforge.ir import extensions

    schema = M.Feature.model_json_schema()
    out = []
    union = typing.get_args(typing.get_args(M.Operation)[0])
    for cls in union:
        s = schema["$defs"][cls.__name__]
        kind = s["properties"]["op"]["const"]
        req = set(s.get("required") or [])
        params = {n: _type(p) + ("" if n in req else "?") for n, p in s["properties"].items()
                  if n not in ("op", "id", "after", "on_error", "note")}
        out.append({"op": kind, "params": params, "consumes": sorted(M.INPUT_KINDS[kind]),
                    "produces": M.OUTPUT_KIND[kind], "can_fail": kind in M.CAN_FAIL, "effects": EFFECTS[kind]})
    ext = sorted(getattr(extensions, "REGISTRY", {}) or {})
    if ext:
        out[-1]["extensions"] = ext
    return out


# --- the capability map ------------------------------------------------------------------------------------------


def capability_map(conf: dict[str, Any]) -> list[dict[str, Any]]:
    fit = K.read_json(conf["fit"])
    caps = {c["id"]: c for c in K.read_json("world/graph/capabilities.json")}
    edges = K.read_json("world/graph/edges.json")
    own = set(fit.get("self_apps") or [])
    peers: dict[str, set[str]] = {}
    evid: dict[str, set[str]] = {}
    for e in edges:
        if e.get("kind") == "has" and e["application"] not in own:
            if e.get("status") == "full":
                peers.setdefault(e["capability"], set()).add(e["application"])
            evid.setdefault(e["capability"], set()).update(e.get("evidence_ids") or [])
    out = []
    for m in fit["map"]:
        c = caps.get(m["capability"], {})
        out.append({"id": m["capability"], "name": m.get("name") or c.get("name"), "status": m["status"],
                    "family": m.get("family") or c.get("family"),
                    "peers": sorted(p.split(":", 1)[1] for p in peers.get(m["capability"], ())),
                    "evidence": sorted(evid.get(m["capability"], ()))[:3]})
    return sorted(out, key=lambda r: ({"absent": 0, "partial": 1, "undetermined": 2, "full": 3}.get(r["status"], 4),
                                      r["id"]))


def gap_list(conf: dict[str, Any]) -> list[dict[str, Any]]:
    g = K.read_json(conf["gaps"])
    out = []
    for x in g["gaps"]:
        if x.get("rejected"):
            continue
        sc = x.get("scenario") or {}
        out.append({"gap_id": sc.get("id") or x["capability"], "capability_id": x["capability"], "name": x["name"],
                    "family": x["family"], "status": x.get("status"), "rank": x.get("rank"),
                    "peers": sorted(p.split(":", 1)[1] for p in x.get("peers") or []),
                    "evidence": sorted(sc.get("evidence_ids") or []),
                    "scenario": (sc.get("text") or "").split(" [ev:")[0]})
    return out


# --- what is built ----------------------------------------------------------------------------------------------


def spec_paths(conf: dict[str, Any]) -> tuple[list[tuple[str, Path]], list[tuple[str, Path]], list[str]]:
    """(counted specs, dev specs, counted tasks with no IR spec)."""
    counted, nospec = [], []
    built = conf["built"]
    if "counted_from" in built:
        for r in K.read_json(built["counted_from"]):
            if r.get("counted"):
                p = K.ROOT / r["contract"] / "spec.ir.yaml"
                counted.append((r["task"], p)) if p.is_file() else nospec.append(r["task"])
    else:
        counted = [(p.parent.name, p) for p in sorted(K.ROOT.glob(built["specs"]))]
    dev = []
    for pattern in conf["dev_specs"]:
        dev += [(p.name.removesuffix(".ir.yaml"), p) for p in sorted(K.ROOT.glob(pattern))]
    return counted, dev, nospec


def interacting_rules(f: Any) -> int:
    """Size of the largest group of rule nodes that change each other's effect on some derived input (1: rules
    that do not interact; 0: no rule node)."""
    from repoforge.specgen import filters as F

    nodes = F.rule_nodes(f)
    if len(nodes) < 2:
        return len(nodes)
    spec = f.model_dump(mode="json", by_alias=True)
    try:
        invs = F._inputs(f)
        full = F._observations(f, invs)
        minus = {n: F._observations(F._without(spec, [n]), invs) for n in nodes
                 if F._without(spec, [n]) is not None}
        group = {n: {n} for n in nodes}
        for i, a in enumerate(nodes):
            for b in nodes[i + 1:]:
                g = F._without(spec, [a, b])
                if g is None or a not in minus or b not in minus:
                    continue
                both = F._observations(g, invs)
                for k in range(len(invs)):
                    b_irr = full[k] == minus[b][k] and minus[a][k] == both[k]
                    a_irr = full[k] == minus[a][k] and minus[b][k] == both[k]
                    if not b_irr and not a_irr:
                        merged = group[a] | group[b]
                        for n in merged:
                            group[n] = merged
                        break
        return max(len(s) for s in group.values())
    except Exception:  # noqa: BLE001  (a spec the interpreter cannot run: its interaction is unknown)
        return 1


def family(f: Any) -> str:
    from repoforge.world.extract import family_of

    fam = K.read_json("world/families.json")
    text = " ".join([f.title, f.summary] + [a.doc for a in f.api])
    return family_of(text, fam)


def cell_of(f: Any) -> tuple[str, str]:
    n = interacting_rules(f)
    return family(f), ("4+" if n >= 4 else str(max(n, 1)))


def op_graph(f: Any) -> str:
    """One line: per parameter its rule ops in data order, by type and kind (no names or values)."""
    from repoforge.ir.validation import topo_order
    from repoforge.specgen import similarity as SIM

    ids = {o.id for o in SIM.rule_nodes(f)}
    per: dict[str, list[str]] = {}
    for i in topo_order(f):
        o = f.op(i)
        if i in ids:
            ps = getattr(o, "params", None) or ([o.param] if getattr(o, "param", None) else [])
            per.setdefault("+".join(ps) or "-", []).append(SIM.label(o))
    params = {p.name: SIM.param_label(p, SIM.new_types(f)).removeprefix("param:") for p in f.command.params}
    return "; ".join(f"{'+'.join(params.get(x, x) for x in k.split('+'))}: {'>'.join(v)}" for k, v in per.items())


def built_rows(conf: dict[str, Any]) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    from repoforge.ir.validation import load_feature

    counted, dev, nospec = spec_paths(conf)
    rows, skipped, seen = [], [], set()
    for origin, items in (("counted", counted), ("dev", dev)):
        for name, p in items:
            try:
                f = load_feature(p)
            except Exception:  # noqa: BLE001
                skipped.append(p.relative_to(K.ROOT).as_posix())
                continue
            graph = op_graph(f)
            key = (graph, tuple(a.name for a in f.api))
            if key in seen:
                continue
            seen.add(key)
            fam, n = cell_of(f)
            rows.append({"id": name, "origin": origin, "family": fam, "interacting": n,
                         "api": [f"{a.owner}.{a.name}" for a in f.api], "graph": graph,
                         "path": p.relative_to(K.ROOT).as_posix()})
    return rows, sorted(skipped), sorted(nospec)


def grid(rows: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    fam = [f[0] for f in K.read_json("world/families.json")["families"]] + \
        [K.read_json("world/families.json")["default"]]
    c = Counter((r["family"], r["interacting"]) for r in rows)
    return {f: {n: c[(f, n)] for n in ("1", "2", "3", "4+")} for f in fam}


# --- rendering and caching ----------------------------------------------------------------------------------------


def render(b: dict[str, Any], compress: int = 0) -> str:
    L = [f"# Repository brief: {b['library']} at commit {b['pin'][:12]}", "",
         "## Gaps: capabilities peer libraries offer that this repo lacks or only partly has (cite gap_id)"]
    for g in b["gaps"]:
        sc = g["scenario"] if compress < 2 else g["scenario"][:160]
        L.append(f"- gap_id={g['gap_id']} capability={g['capability_id']} family={g['family']} "
                 f"peers={','.join(g['peers'])} ev={','.join(g['evidence'])} :: {g['name']}. {sc}")
    L += ["", "## Capability map (status in this repo | family | peers | name | evidence ids)"]
    for c in b["capabilities"]:
        if c["status"] == "full" and compress >= 1:
            continue
        L.append(f"- {c['status']} | {c['family']} | {','.join(c['peers'])} | {c['name']} | {','.join(c['evidence'])}")
    if compress >= 1:
        L.append("- already full (names only): " + "; ".join(c["name"] for c in b["capabilities"]
                                                              if c["status"] == "full"))
    L += ["", "## Already built (do not propose variants of these)"]
    for r in b["built"]:
        L.append(f"- {r['id']} [{r['family']} x {r['interacting']}] api={','.join(r['api'])} :: {r['graph']}")
    if b["tasks_without_spec"]:
        L.append("- also built, no IR spec: " + ", ".join(b["tasks_without_spec"]))
    L += ["", "## Coverage grid: built features per family x number of interacting rules (1,2,3,4+)"]
    for f, row in b["grid"].items():
        L.append(f"- {f}: " + " ".join(str(row[n]) for n in ("1", "2", "3", "4+")))
    L += ["", "## Operation catalogue (the only operations that exist; ? = optional)"]
    for o in b["catalogue"]:
        L.append(f"- {o['op']}({', '.join(f'{k}: {v}' for k, v in o['params'].items())}) "
                 f"consumes {'/'.join(o['consumes']) or 'nothing'} -> {o['produces']}"
                 f"{' ; can fail' if o['can_fail'] else ''} ; effects {','.join(o['effects'])}")
    L += ["", "Format-error field library: " + "; ".join(f"{k} = {v}" for k, v in M.FIELD_LIBRARY.items())]
    L += ["Fields available per failing op: " + "; ".join(f"{k}: {','.join(sorted(v))}"
                                                           for k, v in M.FIELDS_BY_OP.items())]
    L += ["", CHECKER_RULES, "", "## IR JSON schema", json.dumps(b["ir_schema"], separators=(",", ":"))]
    L += ["", "## One complete example spec (already built; do not copy it)",
          json.dumps(b["example_spec"], separators=(",", ":"))]
    return "\n".join(L) + "\n"


def input_hash(conf: dict[str, Any]) -> str:
    counted, dev, nospec = spec_paths(conf)
    files = [K.ROOT / conf[k] for k in ("fit", "gaps", "example_spec")]
    files += [K.ROOT / "world" / "graph" / n for n in ("capabilities.json", "edges.json")]
    files += [K.ROOT / "world" / "families.json", Path(__file__), Path(M.__file__)]
    files += [p for _, p in counted + dev]
    return K.sha(json.dumps([VERSION, nospec] + [[p.relative_to(K.ROOT).as_posix(),
                                                  K.sha(p.read_bytes())] for p in files]))


def build(repo: str, force: bool = False) -> dict[str, Any]:
    import yaml

    conf = K.repo_conf(repo)
    out = K.RESEARCH / "brief" / repo
    key = input_hash(conf)
    meta_path = out / "meta.json"
    if not force and meta_path.is_file():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if meta["inputs_sha256"] == key and K.sha((out / "brief.txt").read_bytes()) == meta["sha256"]:
            return {**meta, "cached": True}
    rows, skipped, nospec = built_rows(conf)
    ex = yaml.safe_load((K.ROOT / conf["example_spec"]).read_text(encoding="utf-8"))
    for k in ("repo", "provenance", "schema_version", "unexpressed"):
        ex.pop(k, None)
    b = {"schema": VERSION, "repo": repo, "library": conf["library"], "pin": conf["pin"],
         "gaps": gap_list(conf), "capabilities": capability_map(conf), "catalogue": catalogue(),
         "ir_schema": feature_schema(), "built": rows, "tasks_without_spec": nospec, "grid": grid(rows),
         "example_spec": ex}
    compress, notes = 0, []
    text = render(b, compress)
    while len(text) / CHARS_PER_TOKEN > TOKEN_BUDGET and compress < 2:
        compress += 1
        notes.append({1: "capabilities already full listed by name only", 2: "gap scenarios cut at 160 chars"}[compress])
        text = render(b, compress)
    tokens = int(len(text) / CHARS_PER_TOKEN) + 1
    if tokens > TOKEN_BUDGET:
        raise SystemExit(f"brief does not fit: about {tokens} tokens > {TOKEN_BUDGET}")
    K.write(out / "brief.txt", text)
    K.write(out / "brief.json", K.dumps(b))
    meta = {"repo": repo, "inputs_sha256": key, "sha256": K.sha(text), "chars": len(text), "tokens_estimate": tokens,
            "token_budget": TOKEN_BUDGET, "compression": notes, "gaps": len(b["gaps"]),
            "capabilities": dict(Counter(c["status"] for c in b["capabilities"])), "catalogue_ops": len(b["catalogue"]),
            "built": dict(Counter(r["origin"] for r in rows)), "unloadable_specs": skipped,
            "occupied_cells": sum(1 for row in b["grid"].values() for v in row.values() if v)}
    K.write(meta_path, K.dumps(meta))
    return {**meta, "cached": False}
