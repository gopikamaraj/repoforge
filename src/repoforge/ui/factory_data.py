"""Code Factory data: the task sets, task cards, task detail (with the kill matrix), the Harbor matrix and variation.

Everything is read from committed files (``sources.py``), never typed in. The task sets themselves are configured in
``content/submission.yaml`` (``task_sets``): where each set's contracts, packages and Harbor evidence live, and which
tasks are excluded and why.
"""

from __future__ import annotations

import re
import tomllib
import xml.etree.ElementTree as ET
from functools import lru_cache
from typing import Any

from repoforge.ui import content, mdparse
from repoforge.ui import sources as S

RUNGS = ("code", "search", "advisor", "writer", "human")
RUNG_LABEL = {"code": "Code (bindings)", "search": "Search", "advisor": "Advisor (model chooses, code edits)",
              "writer": "Model writer", "human": "Human"}
ARTEFACTS = ("spec", "reference", "tests", "instruction", "wrong_patches")


# ---------------------------------------------------------------- configuration

def config() -> dict[str, Any]:
    return content.load("submission.yaml") or {}


def task_sets(cfg: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    cfg = cfg if cfg is not None else config()
    out = []
    for s in cfg.get("task_sets") or []:
        ref = s.get("ref") or None
        if ref and not S.branch_exists(ref):
            out.append({**s, "missing": f"branch {ref} is not in this clone"})
            continue
        out.append(s)
    return out


# ---------------------------------------------------------------- provenance

def rung_of(value: Any) -> list[str]:
    vals = value if isinstance(value, list) else [value]
    out: list[str] = []
    for v in vals:
        v = str(v or "").lower()
        if not v:
            continue
        if "bundle" in v or "advisor" in v:
            r = "advisor"
        elif "llm" in v or "model" in v or "writer" in v or "drafted" in v:
            r = "writer"
        elif "search" in v:
            r = "search"
        elif "deterministic" in v or v == "code":
            r = "code"
        else:
            r = "human"
        if r not in out:
            out.append(r)
    return out


def _toml(src: str) -> dict[str, Any]:
    t = S.read_text(src)
    if t is None:
        return {}
    try:
        return tomllib.loads(t)
    except tomllib.TOMLDecodeError:
        return {}


# ---------------------------------------------------------------- evidence lookups

@lru_cache(maxsize=64)
def _pipeline_paths(ref: str | None) -> tuple[str, ...]:
    return tuple(p for p in S.tree(ref, "docs/research") if p.endswith("/pipeline.json"))


def _pipeline_rank(path: str) -> tuple:
    m = re.search(r"phase(\d+)", path)
    retry = re.search(r"retry(\d+)", path)
    return (int(m.group(1)) if m else -1, "regression" in path, int(retry.group(1)) if retry else 0, path)


def pipeline_for(feature: str, refs: list[str | None]) -> dict[str, Any] | None:
    """The newest pipeline run of ``feature`` that has per-test results: {ref, dir, data}."""
    cands = []
    for ref in refs:
        for p in _pipeline_paths(ref):
            parts = p.split("/")
            if len(parts) >= 2 and parts[-2] == feature:
                d = p.rsplit("/", 1)[0]
                has = S.read_bytes(S.src_of(ref, d + "/run-reference/junit.xml")) is not None
                cands.append((has, _pipeline_rank(p), ref, d))
    if not cands:
        return None
    has, _rank, ref, d = max(cands, key=lambda c: (c[0], c[1]))
    return {"ref": ref, "dir": d, "src": S.src_of(ref, d + "/pipeline.json"), "has_junit": has,
            "data": S.read_json(S.src_of(ref, d + "/pipeline.json")) or {}}


def junit(src: str) -> dict[str, bool] | None:
    """test name -> passed, from a JUnit file."""
    b = S.read_bytes(src)
    if b is None:
        return None
    try:
        root = ET.fromstring(b)
    except ET.ParseError:
        return None
    out = {}
    for tc in root.iter("testcase"):
        name = tc.get("name") or ""
        bad = any(ch.tag in ("failure", "error") for ch in tc)
        skipped = any(ch.tag == "skipped" for ch in tc)
        out[name] = not bad and not skipped
    return out


def tags_for(tags: dict[str, list[dict[str, str]]], name: str) -> list[dict[str, str]]:
    """The rule tags of one test; a parametrised run (``test_x[3]``) carries the tags of ``test_x``."""
    return tags.get(name) or tags.get(name.split("[", 1)[0], [])


def rule_tags(test_src: str | None) -> dict[str, list[dict[str, str]]]:
    """test name -> [{op, kind, case}] from the generated tests' ``@rule(op, kind, case)`` tags."""
    out: dict[str, list[dict[str, str]]] = {}
    if not test_src:
        return out
    pending: list[dict[str, str]] = []
    for ln in test_src.split("\n"):
        m = re.match(r"^@rule\('([^']*)', '([^']*)', '([^']*)'\)", ln.strip())
        if m:
            pending.append({"op": m.group(1), "kind": m.group(2), "case": m.group(3)})
            continue
        m = re.match(r"^def (test_\w+)\(", ln)
        if m:
            out[m.group(1)] = pending
            pending = []
        elif ln.strip() and not ln.strip().startswith("@"):
            pending = [] if not ln.startswith(" ") and not ln.startswith("@") else pending
    return out


def test_names(test_src: str | None) -> list[str]:
    return re.findall(r"^def (test_\w+)\(", test_src or "", re.M)


# ---------------------------------------------------------------- Harbor results per set

@lru_cache(maxsize=64)
def _report_rows(src: str) -> tuple[tuple[str, tuple[tuple[str, str], ...]], ...]:
    """A factory report's main table: contract -> {column: cell}."""
    text = S.read_text(src)
    if not text:
        return ()
    for t in mdparse.tables(text):
        if t["header"] and t["header"][0] == "Contract" and "Verdict" in t["header"]:
            rows = []
            for d in mdparse.as_dicts(t):
                rows.append((mdparse.plain(d.get("Contract", "")), tuple((k, v) for k, v in d.items())))
            return tuple(rows)
    return ()


def _reward(cell: str) -> int | None:
    m = re.match(r"\s*\**\s*(-?\d)", cell or "")
    return int(m.group(1)) if m else None


def _harbor_from_report(feature: str, reports: list[str]) -> dict[str, Any] | None:
    """The newest report row for ``feature``; a later report in the list overrides an earlier one."""
    found = None
    for src in reports:
        for name, cells in _report_rows(src):
            if name == feature:
                d = dict(cells)
                wr = [x.strip() for x in (d.get("Wrong-patch rewards") or "").split(",") if x.strip()]
                found = {
                    "source": src, "kind": "report",
                    "verdict": mdparse.plain(d.get("Verdict", "")),
                    "oracle": _reward(d.get("Oracle", "")), "oracle_text": mdparse.plain(d.get("Oracle", "")),
                    "nop": _reward(d.get("Nop", "")), "nop_text": mdparse.plain(d.get("Nop", "")),
                    "wrong": [None if x in ("-", "") else int(x) for x in wr],
                    "repeat": _reward(d.get("Oracle repeat", "")),
                    "repeat_text": mdparse.plain(d.get("Oracle repeat", "")),
                    "validate_seconds": d.get("Validate s"),
                }
    return found


def _validation_json(pkg: str, globs: list[str], ref: str | None) -> tuple[str, dict[str, Any]] | None:
    """The newest validation.json for ``pkg`` under the configured evidence folders."""
    best = None
    for root in globs:
        shared = "{pkg}" not in root  # a folder that holds every package's evidence (the release's evidence/validation)
        root = root.format(pkg=pkg)
        for p in S.tree(ref, root):
            if shared and (f"/{pkg}/" not in p or "/build2/" in p):  # this package's, and the shipped build's
                continue
            if p.endswith("/validation.json"):
                if best is None or p > best:
                    best = p
    if best is None:
        return None
    d = S.read_json(S.src_of(ref, best))
    return (S.src_of(ref, best), d) if d else None


def _harbor_from_validation(src: str, d: dict[str, Any]) -> dict[str, Any]:
    runs = d.get("runs") or []

    def last(label: str) -> dict[str, Any] | None:
        rs = [r for r in runs if r.get("label") == label]
        return rs[-1] if rs else None

    def rw(r: dict[str, Any] | None) -> int | None:
        return None if not r else (r.get("reward") or {}).get("reward")

    wrong = [r for r in runs if str(r.get("label", "")).startswith("wrong-")]
    seen: dict[str, dict[str, Any]] = {}
    for r in wrong:
        seen[r["label"]] = r
    o, n, rep = last("oracle"), last("nop"), last("oracle-repeat")

    def counts(r: dict[str, Any] | None) -> str:
        if not r:
            return ""
        g = f", guards {r.get('guards_passed')}/{r.get('guards_total')} pass" if r.get("guards_total") else ", no guards"
        return f"behaviour {r.get('behaviour_passed')}/{r.get('behaviour_total')} pass{g}"

    return {"source": src, "kind": "validation", "verdict": d.get("verdict"), "oracle": rw(o), "oracle_text": counts(o),
            "nop": rw(n), "nop_text": counts(n), "wrong": [rw(r) for r in seen.values()],
            "wrong_ids": [k[len("wrong-"):] for k in seen], "repeat": rw(rep), "repeat_text": counts(rep),
            "regression_passed": ((o or {}).get("reward") or {}).get("regression_passed"),
            "validate_seconds": d.get("total_wall_seconds")}


# ---------------------------------------------------------------- the task list

def _desc(contract: dict[str, Any]) -> str:
    t = contract.get("task") or {}
    d = str(t.get("description") or t.get("title") or "").strip()
    m = re.match(r"^(.+?[.!?])(\s|$)", d)
    return (m.group(1) if m else d)[:240]


@lru_cache(maxsize=8)
def _d7(src: str) -> dict[str, Any]:
    d = S.read_json(src) or {}
    return d


def _nearest(task_id: str, d7src: str | None, among: set[str] | None = None) -> dict[str, Any] | None:
    """The highest score on each duplicate measure against the other tasks (``among``: only those)."""
    if not d7src:
        return None
    d = _d7(d7src)
    best_f = best_l = None
    for p in d.get("pairs") or []:
        if task_id not in (p.get("a"), p.get("b")):
            continue
        other = p["b"] if p["a"] == task_id else p["a"]
        if among is not None and other not in among:
            continue
        if best_f is None or p["function"] > best_f[0]:
            best_f = (p["function"], other)
        if best_l is None or p["line"] > best_l[0]:
            best_l = (p["line"], other)
    if best_f is None:
        return None
    return {"function": best_f[0], "function_with": best_f[1], "line": best_l[0], "line_with": best_l[1],
            "threshold": d.get("threshold"), "source": d7src}


def _set_tasks(s: dict[str, Any]) -> list[dict[str, Any]]:
    ref = s.get("ref") or None
    out = []
    feats: list[str] = list(s.get("include") or [])
    if not feats:
        seen = set()
        for p in S.tree(ref, s["contracts"]):
            parts = p[len(s["contracts"]) + 1:].split("/")
            if len(parts) == 2 and parts[1] == "contract.toml":
                seen.add(parts[0])
        feats = sorted(seen)
    for f in feats:
        out.append({"feature": f, "excluded": (s.get("exclude") or {}).get(f)})
    for f, why in (s.get("exclude") or {}).items():
        if f not in feats:
            out.append({"feature": f, "excluded": why})
    return out


def _adapter(c: dict[str, Any]) -> str:
    """The repository adapter a contract names (package ids and clone folders are named after it)."""
    a = (c.get("repo") or {}).get("adapter")
    if a:
        return str(a)
    from repoforge.stepper.starts import default_adapter

    return default_adapter()


def pkg_id(s: dict[str, Any], feature: str) -> str:
    """The package id of ``feature`` in set ``s``: ``<adapter>-<feature>`` unless the set names a prefix."""
    if s.get("prefix") is not None:
        return f"{s['prefix']}{feature}"
    c = _toml(S.src_of(s.get("ref") or None, f"{s['contracts']}/{feature}/contract.toml"))
    return f"{_adapter(c)}-{feature}"


def card(s: dict[str, Any], feature: str, excluded: Any = None) -> dict[str, Any]:
    ref = s.get("ref") or None
    cdir = f"{s['contracts']}/{feature}"
    pkg = pkg_id(s, feature)
    csrc = S.src_of(ref, cdir + "/contract.toml")
    c = _toml(csrc)
    t = c.get("task") or {}
    var = t.get("variation") or {}
    ext = (c.get("extensions") or {}).get("repoforge_ir") or {}
    prov = []
    if ext:
        pipe = pipeline_for(feature, [ref] if ref else [None])
        for a in ARTEFACTS:
            rungs = rung_of(ext.get(f"{a}_provenance"))
            if a == "reference" and rungs == ["search"] and "deterministic" in str(ext.get("reference_provenance")):
                holes = ((pipe or {}).get("data") or {}).get("reference", {}).get("holes") or []
                if holes and all(h.get("rung") == "deterministic" for h in holes):
                    rungs = ["code"]
            prov.append({"artefact": a, "rungs": rungs, "raw": ext.get(f"{a}_provenance")})
    else:
        who = s.get("authored_by", "human")
        for a in ARTEFACTS:
            prov.append({"artefact": a, "rungs": rung_of(who) if who != "human" else ["human"], "raw": who})
    harbor = None
    if s.get("harbor_reports"):
        harbor = _harbor_from_report(feature, [S.src_of(ref, r) if ":" not in r else r for r in s["harbor_reports"]])
    if harbor is None and s.get("validations"):
        vj = _validation_json(pkg, s["validations"], ref)
        if vj:
            harbor = _harbor_from_validation(*vj)
    rc = var.get("rule_count")
    kinds = var.get("rule_kinds") or []
    return {
        "id": pkg, "feature": feature, "set": s["id"], "set_label": s.get("label"), "phase": s.get("phase"),
        "title": t.get("title") or feature, "behaviour": _desc(c), "type": t.get("type"),
        "cell": {"type": t.get("type"), "area": var.get("area"), "surface": var.get("api_surface"),
                 "rule_kinds": kinds, "rules": rc if isinstance(rc, int) else len(kinds)},
        "repo": c.get("repo") or {}, "contract": csrc, "provenance": prov,
        "verdict": (harbor or {}).get("verdict"), "harbor": harbor,
        "nearest": _nearest(pkg, s.get("d7")),
        "excluded": excluded, "ref": ref,
    }


_CACHE: dict[str, Any] = {}


def clear() -> None:
    _CACHE.clear()
    _pipeline_paths.cache_clear()
    _report_rows.cache_clear()
    _d7.cache_clear()


def tasks(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """The task list (cached for the default configuration: the evidence is committed and static while serving)."""
    if cfg is None and "tasks" in _CACHE:
        return _CACHE["tasks"]
    out = _tasks(cfg)
    if cfg is None:
        _CACHE["tasks"] = out
    return out


def _tasks(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    sets = task_sets(cfg)
    cards, excl = [], []
    for s in sets:
        if s.get("missing"):
            continue
        for t in _set_tasks(s):
            c = card(s, t["feature"], t["excluded"])
            (excl if t["excluded"] else cards).append(c)
    counted = {c["id"] for c in cards}
    for c in cards + excl:
        s_ = next(x for x in sets if x["id"] == c["set"])
        c["nearest"] = _nearest(c["id"], s_.get("d7"), counted - {c["id"]})
        if c["nearest"]:
            c["nearest"]["among"] = "counted tasks in the submission set"
    return {"sets": [{k: s.get(k) for k in ("id", "label", "phase", "ref", "missing", "note")} for s in sets],
            "tasks": cards, "excluded": excl, "rungs": RUNGS, "rung_labels": RUNG_LABEL}


def find(task_id: str, cfg: dict[str, Any] | None = None) -> tuple[dict[str, Any], str, Any]:
    for s in task_sets(cfg):
        if s.get("missing"):
            continue
        for t in _set_tasks(s):
            if pkg_id(s, t["feature"]) == task_id:
                return s, t["feature"], t["excluded"]
    raise ValueError("no such task")


# ---------------------------------------------------------------- task detail

def _diff_files(diff: str | None) -> list[str]:
    return re.findall(r"^\+\+\+ b/(.+)$", diff or "", re.M)


def spec_graph(spec_text: str | None) -> dict[str, Any] | None:
    """Nodes and edges of the IR's ops (``after:`` lists and error references), for the layered drawing."""
    if not spec_text:
        return None
    import yaml

    try:  # read the spec as data: block-style and flow-style entries both count (a text match saw only the flow ones)
        raw = (yaml.safe_load(spec_text) or {}).get("ops") or []
    except yaml.YAMLError:
        raw = []
    ops = [{"id": o["id"], "op": o["op"], "param": o.get("param"), "after": [str(x) for x in o.get("after") or []],
            "error": o.get("on_error")} for o in raw if isinstance(o, dict) and o.get("id") and o.get("op")]
    if not ops:
        return None
    ids = {o["id"] for o in ops}
    edges = [{"from": a, "to": o["id"], "kind": "after"} for o in ops for a in o["after"] if a in ids]
    edges += [{"from": o["id"], "to": o["error"], "kind": "error"} for o in ops if o["error"] in ids]
    return {"nodes": ops, "edges": edges}


def derived_cases(ref: str | None, spec_src: str, tests: dict[str, list[dict[str, str]]]) -> dict[str, Any]:
    """The derived cases table: from the repository's own case deriver when the spec loads on this branch's IR,
    else from the tests' rule tags (public/hidden and outcome then 'not measured yet')."""
    rows: list[dict[str, Any]] = []
    how = "tags"
    try:
        if ref is None:
            from repoforge.ir.validation import load_feature
            from repoforge.synth.cases import derive_cases

            feat = load_feature(S.REPO / S.split(spec_src)[1])
            for c in derive_cases(feat):
                out = c.outcome
                if out is None:
                    kind, detail = "", ""
                elif getattr(out, "error", None) is not None:
                    kind, detail = f"error ({out.error.error_class})", out.error.message
                elif getattr(out, "exit", None) is not None:
                    kind, detail = "exit", str(out.exit)
                else:
                    kind = "ok"
                    detail = ", ".join(f"{k}={v!r}" for k, v in (out.values or {}).items())
                rows.append({"case": c.case_id, "rule": c.op_id, "kind": c.kind, "public": bool(c.public),
                             "guard": bool(c.plain), "outcome": kind, "detail": str(detail or "")[:160],
                             "label": c.label})
            how = "deriver"
    except Exception:  # noqa: BLE001 - fall back to the tags; say which
        rows = []
        how = "tags"
    if not rows:
        seen = set()
        for name, tags in tests.items():
            for tg in tags:
                key = (tg["case"], tg["op"], tg["kind"])
                if key in seen:
                    continue
                seen.add(key)
                rows.append({"case": tg["case"], "rule": tg["op"], "kind": tg["kind"], "public": None,
                             "guard": name.startswith("test_guard"), "outcome": None, "detail": None, "label": name})
    return {"rows": rows, "how": how}


def kill_matrix(s: dict[str, Any], feature: str, pkg: str, c: dict[str, Any], test_src: str | None,
                harbor: dict[str, Any] | None) -> dict[str, Any]:
    """Rows are tests (behaviour / guard), columns are runs; cells pass/fail per test.

    Preferred source: Harbor's validation.json (per test). Otherwise the pipeline's Docker runs (pin, reference,
    each spec mutant), labelled as such. Wrong patches shipped in the contract are marked."""
    ref = s.get("ref") or None
    tags = rule_tags(test_src)
    names = test_names(test_src)
    shipped = {w.get("id"): w for w in c.get("wrong_patches") or []}
    cols: list[dict[str, Any]] = []
    source = None
    vj = _validation_json(pkg, s.get("validations") or [], ref) if s.get("validations") else None
    if vj:
        src, d = vj
        source = {"kind": "harbor", "src": src}
        beh, grd = d.get("behaviour_feature_tests") or [], d.get("guard_feature_tests") or []
        names = list(beh) + [g for g in grd if g not in beh]
        runs = d.get("runs") or []
        latest: dict[str, dict[str, Any]] = {}
        for r in runs:
            latest[r["label"]] = r
        order = ["oracle", "nop"] + [k for k in latest if k.startswith("wrong-")] + ["oracle-repeat"]
        for lab in order:
            r = latest.get(lab)
            if not r:
                continue
            bad = set(r.get("feature_not_passed") or [])
            wid = lab[len("wrong-"):] if lab.startswith("wrong-") else None
            cols.append({"id": lab, "label": {"oracle": "Reference", "nop": "No patch", "oracle-repeat": "Repeat"}
                         .get(lab, wid), "kind": "wrong" if wid else lab, "reward": (r.get("reward") or {}).get("reward"),
                         "breaks": (shipped.get(wid) or {}).get("breaks") or (d.get("wrong_patches") or {}).get(wid, {}).get("breaks"),
                         "shipped": bool(wid), "regression_passed": (r.get("reward") or {}).get("regression_passed"),
                         "cells": {n: (n not in bad) for n in names}})
        guard = set(grd)
    else:
        pipe = pipeline_for(feature, [ref] if ref else [None])
        guard = {n for n in names if n.startswith("test_guard")}
        if pipe and pipe["has_junit"]:
            base = pipe["dir"]
            source = {"kind": "pipeline", "src": pipe["src"]}
            pin = junit(S.src_of(pipe["ref"], base + "/run-pin/junit.xml"))
            refr = junit(S.src_of(pipe["ref"], base + "/run-reference/junit.xml"))
            if refr:
                names = list(refr.keys()) or names
                cols.append({"id": "reference", "label": "Reference", "kind": "oracle", "cells": refr})
            if pin:
                cols.append({"id": "pin", "label": "No patch", "kind": "nop", "cells": pin})
            for m in (pipe["data"].get("mutants") or []):
                if not m.get("compiled"):
                    continue
                j = junit(S.src_of(pipe["ref"], f"{base}/mutants/{m['id']}/junit.xml"))
                if j is None:
                    continue
                cols.append({"id": m["id"], "label": m["id"], "kind": "wrong", "breaks": m.get("breaks"),
                             "shipped": m["id"] in shipped, "cells": j})
    for col in cols:
        if col["kind"] == "wrong":
            col["caught_by"] = [n for n in names if col["cells"].get(n) is False]
            col["killed"] = bool(col["caught_by"])
    rows = [{"test": n, "group": "guard" if n in guard else "behaviour", "rules": tags_for(tags, n)} for n in names]
    baseline = None
    bj = S.read_json(S.src_of(ref, f"{s.get('packages', '')}/{pkg}/repoforge-build.json")) if s.get("packages") else None
    if bj:
        br = (bj.get("calibration") or {}).get("baseline_regression") or {}
        baseline = {"passed": br.get("passed"), "skipped_or_xfail": br.get("skipped_or_xfail"),
                    "src": S.src_of(ref, f"{s['packages']}/{pkg}/repoforge-build.json")}
    return {"source": source, "rows": rows, "columns": cols, "baseline": baseline}


def build_twice(s: dict[str, Any], feature: str) -> dict[str, Any] | None:
    src = s.get("build_twice")
    if not src:
        return None
    d = S.read_json(src) or {}
    c = (d.get("contracts") or {}).get(feature)
    if not c:
        return None
    imgs = c.get("b_images") or {}
    out = {"source": src, "files_differ": c.get("a_files_differ"), "build_json_fields_differ": c.get("a_build_json_fields_differ"),
           "images": {k: {"identical": v.get("identical"), "entries": v.get("entries"), "tree_sha256": v.get("tree_sha256")}
                      for k, v in imgs.items()}}
    for k, v in c.items():
        if "tree" in k and isinstance(v, (list, str)):
            out["package_tree_sha256"] = v
        if k.startswith("a_") and isinstance(v, dict):
            for k2, v2 in v.items():
                if "sha" in k2:
                    out.setdefault("package", {})[k2] = v2
    hb = c.get("c_harbor") or {}
    out["harbor_same"] = {k: v for k, v in hb.items() if not isinstance(v, dict)}
    out["volatile_fields"] = d.get("volatile_fields") or d.get("volatile")
    return out


# ---------------------------------------------------------------- process flow: who made Plan, Idea and Spec (IR)

FLOW_DEV = "Claude Code (dev)"
FLOW_STEPS = ("plan", "idea", "spec")
SET_B_DIR = "examples/factory-set"
# Set A, by set: who made the plan, the idea and the IR spec. DISCLOSURE.md, "Who made it" table.
SET_A_FLOW: dict[str, tuple[tuple[str, str, str], str]] = {
    "research-ir": ((FLOW_DEV,) * 3, "IR spec authored by Claude Code in a session, not generated by the pipeline"),
    "phase5": ((FLOW_DEV,) * 3, "IR spec authored by Claude Code in a session, not generated by the pipeline"),
    "step2": ((FLOW_DEV,) * 3, "contract authored by Claude Code in a session; AI drafting inside RepoForge was off"),
    "specgen": (("code (enumerated)", "model (gemma4:26b)", "model (gemma4:26b)"),
                "code enumerates, the model picks (ids from code lists); replayable from the decision log"),
}
# Step 3 drafted the whole contract with a model; which one is recorded per task.
STEP3_MODEL = {"format-test-result": "model (Gemini)", "missing-prerequisite-error": "model (Gemini)",
               "pass-meta-key-factory": "model (claude-cli)", "format-help-list": "model (Ollama, local flow)"}


def _chose(value: Any, model: Any) -> str:
    """A set-B decision as the viewer reads it: the model that chose, or code (the heuristic is code)."""
    if str(value) == "model":
        return f"model ({model})" if model and model != "none" else "model"
    return "code (heuristic)" if str(value) == "heuristic" else "code"


def flow(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Who made the Plan, Idea and Spec (IR) step of every counted task (set A) and every set-B task.

    Set A reads the set's recorded authorship (DISCLOSURE.md). Set B reads each task's provenance record, which
    holds the decision log's per-decision chooser: Plan is the gap decision, Idea the rules decision, Spec (IR)
    the specification decision. Nothing is "human" unless a record says a person wrote it.
    """
    rows: list[dict[str, Any]] = []
    for c in _tasks(cfg)["tasks"]:
        who, note = SET_A_FLOW.get(c["set"], (None, ""))
        src = "DISCLOSURE.md"
        if c["set"] == "generated":
            who = (STEP3_MODEL.get(c["feature"], "model"),) * 3
            note = "the whole contract was drafted by a model, then checked by code"
        if who is None:
            continue
        rows.append({"id": c["id"], "set": "A", "set_label": c["set_label"], "counted": c["set"] != "step2",
                     "plan": who[0], "idea": who[1], "spec": who[2], "note": note, "source": src})
    listed = S.read_json(f"{SET_B_DIR}/set.json") or []
    for t in sorted(listed, key=lambda x: str(x.get("id"))):
        psrc = f"{SET_B_DIR}/{t['id']}/provenance.json"
        d = (S.read_json(psrc) or {}).get("decisions") or {}
        model = t.get("model")
        rows.append({"id": t["id"], "set": "B", "set_label": "Made by the factory (shown, not counted)", "counted": False,
                     "plan": _chose(d.get("gap", t.get("chooser")), model), "idea": _chose(d.get("rules", t.get("chooser")), model),
                     "spec": _chose(d.get("specification", "code"), model),
                     "note": f"chooser: {t.get('chooser')}; decisions recorded per step in the task's provenance record",
                     "source": psrc})
    return {"tasks": rows, "steps": list(FLOW_STEPS)}


def task(task_id: str, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """One task's detail (cached for the default configuration, like the task list)."""
    key = "task:" + task_id
    if cfg is None and key in _CACHE:
        return _CACHE[key]
    out = _task(task_id, cfg)
    if cfg is None:
        _CACHE[key] = out
    return out


def _task(task_id: str, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    s, feature, excluded = find(task_id, cfg)
    ref = s.get("ref") or None
    cdir = f"{s['contracts']}/{feature}"
    c = _toml(S.src_of(ref, cdir + "/contract.toml"))
    base = card(s, feature, excluded)
    instr = S.read_text(S.src_of(ref, cdir + "/" + str(c.get("instruction") or "instruction.md")))
    diff = S.read_text(S.src_of(ref, cdir + "/" + str(c.get("reference_patch") or "reference.diff")))
    tests = S.read_text(S.src_of(ref, cdir + "/" + str(c.get("feature_tests") or "test_feature.py")))
    spec_rel = ((c.get("extensions") or {}).get("repoforge_ir") or {}).get("path")
    spec_src = S.src_of(ref, f"{cdir}/{spec_rel}") if spec_rel else None
    spec_text = S.read_text(spec_src) if spec_src else None
    wrong = []
    for w in c.get("wrong_patches") or []:
        p = w.get("path")
        node = re.search(r"node ([\w\-]+)\)", w.get("breaks") or "")
        kind = re.search(r"Spec mutant \(([\w\-]+)", w.get("breaks") or "")
        wrong.append({"id": w.get("id"), "breaks": w.get("breaks"), "node": node.group(1) if node else None,
                      "mutation": kind.group(1) if kind else None, "expect_failing": w.get("expect_failing") or [],
                      "diff": S.read_text(S.src_of(ref, f"{cdir}/{p}")) if p else None,
                      "path": S.src_of(ref, f"{cdir}/{p}") if p else None})
    tags = rule_tags(tests)
    pkg = base["id"]
    prov_src = S.src_of(ref, cdir + "/contract.toml")
    ext = (c.get("extensions") or {}).get("repoforge_ir") or {}
    cli = []
    if ext:
        cli.append(f"python scripts/research/pipeline.py {S.split(spec_src)[1] if spec_src else cdir + '/spec.ir.yaml'}")
    out_dir = s.get("packages") or "tasks/out"
    clone = f"workspace/{_adapter(c)}"
    cli.append(f"repoforge task build {cdir} --out {out_dir} --clone {clone}")
    cli.append(f"repoforge task validate {out_dir}/{pkg} --evidence-dir docs/evidence/runs")
    if ext:
        cli.append("repoforge variation report --contracts " + s["contracts"] + " --clone " + clone + " --out variation.md")
    logs = []
    h = base.get("harbor")
    if h:
        logs.append({"label": "Harbor validation", "src": h["source"]})
    pipe = pipeline_for(feature, [ref] if ref else [None])
    if pipe:
        logs.append({"label": "Pipeline run (pipeline.json)", "src": pipe["src"]})
    return {**base, "instruction": instr, "reference_diff": diff, "reference_files": _diff_files(diff),
            "tests_source": S.src_of(ref, cdir + "/test_feature.py"), "test_count": len(test_names(tests)),
            "spec": spec_src, "spec_text": spec_text, "spec_graph": spec_graph(spec_text),
            "cases": derived_cases(ref, spec_src, tags) if spec_src else {"rows": [], "how": "none"},
            "wrong_patches": wrong, "kill_matrix": kill_matrix(s, feature, pkg, c, tests, h),
            "build_twice": build_twice(s, feature), "provenance_source": prov_src,
            "provenance_extra": {k: v for k, v in ext.items() if k.startswith("llm_") or k in ("determinism_ratio",)},
            "pipeline": {"src": pipe["src"], "holes": (pipe["data"].get("reference") or {}).get("holes"),
                         "mutant_kill_rate": pipe["data"].get("mutant_kill_rate")} if pipe else None,
            "cli": cli, "logs": logs, "guard_note": (c.get("task") or {}).get("guard_note")}


# ---------------------------------------------------------------- validation and variation

def validation(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    t = tasks(cfg)
    rows = []
    killed = total = repeat_ok = repeat_n = 0
    for c in t["tasks"]:
        h = c.get("harbor") or {}
        ws = [w for w in h.get("wrong") or [] if w is not None]
        killed += sum(1 for w in ws if w < 1)  # rule 6: a wrong solution scores below 1.0
        total += len(ws)
        if h.get("repeat") is not None and h.get("oracle") is not None:
            repeat_n += 1
            repeat_ok += int(h["repeat"] == h["oracle"] == 1)
        base, base_src = h.get("regression_passed"), h.get("source")
        if base is None:
            st = next((x for x in task_sets(cfg) if x["id"] == c["set"]), {})
            if st.get("packages"):
                bsrc = S.src_of(c.get("ref"), f"{st['packages']}/{c['id']}/repoforge-build.json")
                bj = S.read_json(bsrc) or {}
                base = ((bj.get("calibration") or {}).get("baseline_regression") or {}).get("passed")
                base_src = bsrc if base is not None else None
        rows.append({"id": c["id"], "set": c["set"], "verdict": h.get("verdict"), "oracle": h.get("oracle"),
                     "nop": h.get("nop"), "wrong": h.get("wrong") or [], "repeat": h.get("repeat"),
                     "baseline": base, "baseline_source": base_src, "source": h.get("source"),
                     "oracle_text": h.get("oracle_text"), "nop_text": h.get("nop_text")})
    width = max((len(r["wrong"]) for r in rows), default=0)
    return {"rows": rows, "wrong_columns": width, "killed": killed, "wrong_total": total,
            "repeat_ok": repeat_ok, "repeat_n": repeat_n,
            "accepted": sum(1 for r in rows if (r["verdict"] or "").upper() == "ACCEPTED"), "n": len(rows)}


def variation(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    t = tasks(cfg)
    allc = t["tasks"] + t["excluded"]
    grid: dict[str, dict[str, list[str]]] = {}
    for c in t["tasks"]:
        a = c["cell"].get("area") or "?"
        sfc = c["cell"].get("surface") or "?"
        grid.setdefault(a, {}).setdefault(sfc, []).append(c["id"])
    d7src = next((s.get("d7") for s in task_sets(cfg) if s.get("d7")), None)
    d = _d7(d7src) if d7src else {}
    ids = [c["id"] for c in allc]
    pairs = {}
    for p in d.get("pairs") or []:
        if p["a"] in ids and p["b"] in ids:
            pairs[f"{p['a']}|{p['b']}"] = {"function": p["function"], "line": p["line"]}
    kinds: dict[str, int] = {}
    for c in t["tasks"]:
        for k in c["cell"].get("rule_kinds") or []:
            kinds[k] = kinds.get(k, 0) + 1
    return {"grid": grid, "areas": sorted(grid), "surfaces": sorted({s for a in grid.values() for s in a}),
            "matrix_ids": ids, "pairs": pairs, "threshold": d.get("threshold"), "d7_source": d7src,
            "measures": d.get("measures"), "excluded": [{"id": c["id"], "why": c["excluded"], "nearest": c["nearest"]}
                                                        for c in t["excluded"]],
            "rule_kinds": kinds, "types": sorted({c["cell"].get("type") or "?" for c in t["tasks"]})}
