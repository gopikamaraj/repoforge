"""Generate, check and record the Lean certificates of tasks (``repoforge lean gen|check|certify``).

* ``gen``: spec -> ``lean/RepoForgeIR/Tasks/<Module>.lean`` and ``lean/certificates/<task>.json`` (manifest with
  ``checked: null``). Byte-identical on regeneration.
* ``check``: compiles the task module with Lean's kernel deciding every certificate, prints the axioms of every
  certificate (``#print axioms``) and records, per certificate, whether it checked and which axioms it uses. A
  certificate is *checked* only if it compiled without error and uses no axiom beyond Lean's standard three.
* ``certify``: gen + check + manifest.

Lean must be installed (elan); without it ``check`` reports that and changes nothing.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from repoforge.core.fs import portable_path
from repoforge.lean import spec_to_lean as S

ROOT = Path(__file__).resolve().parents[3]
LEAN = ROOT / "lean"
TASKS_DIR = LEAN / "RepoForgeIR" / "Tasks"
CERTS = LEAN / "certificates"
STANDARD_AXIOMS = {"propext", "Quot.sound", "Classical.choice"}
NL = chr(10)
BANNED = re.compile(r"\b(sorry|admit|native_decide)\b|^\s*axiom\s|\bpartial\s+def\b", re.M)


def lake() -> str | None:
    """The lake executable, or None when Lean is not installed (or REPOFORGE_LEAN=off)."""
    if os.environ.get("REPOFORGE_LEAN", "").lower() == "off":
        return None
    found = shutil.which("lake")
    if found:
        return found
    cand = Path.home() / ".elan" / "bin" / ("lake.exe" if os.name == "nt" else "lake")
    return str(cand) if cand.exists() else None


# --------------------------------------------------------------------------------------------- tasks and evidence


@dataclass
class TaskSource:
    task: str
    contract_dir: Path  # relative to ROOT
    spec: Path
    tests: Path | None
    shipped: list[str]
    source_commit: str | None = None


def contract_task(path_or_name: str) -> TaskSource:
    p = Path(path_or_name)
    if p.suffix == ".yaml":
        cdir = p.parent
    elif (ROOT / p).is_dir():
        cdir = p
    elif (CERTS / f"{path_or_name}.json").is_file():  # a task already generated: its recorded spec path
        cdir = Path(json.loads((CERTS / f"{path_or_name}.json").read_text(encoding="utf-8"))["spec"]).parent
    else:
        cdir = Path("contracts/research-ir") / path_or_name
    full = ROOT / cdir
    contract = full / "contract.toml"
    shipped = []
    if contract.is_file():
        shipped = [w["id"] for w in tomllib.loads(contract.read_text(encoding="utf-8")).get("wrong_patches", [])]
    tests = full / "test_feature.py"
    src = full / "source.json"
    commit = json.loads(src.read_text(encoding="utf-8")).get("commit") if src.is_file() else None
    return TaskSource(task=cdir.name, contract_dir=cdir, spec=cdir / "spec.ir.yaml",
                      tests=cdir / "test_feature.py" if tests.is_file() else None, shipped=shipped,
                      source_commit=commit)


def _strip_ansi(s: str) -> str:
    return re.sub(r"\x1b\[[0-9;]*m", "", s)


def _junit_failing(path: Path) -> list[str]:
    import xml.etree.ElementTree as ET

    out = []
    for tc in ET.parse(path).getroot().iter("testcase"):
        if any(ch.tag in ("failure", "error") for ch in tc):
            out.append(tc.get("name"))
    return sorted(out)


def killing_evidence(ts: TaskSource) -> tuple[dict[str, list[str]], dict[str, str]]:
    """Per wrong patch: the tests that failed for it, and where that came from.

    Harbor per-test results are used where they exist in the repository (``harbor_per_test`` entries in
    ``lean/evidence-sources.json``); otherwise the pipeline's Docker runs of the patched repository
    (``mutants/<id>/junit.xml`` or ``failing`` in the ``pipeline.json`` that wrote this contract)."""
    killing: dict[str, list[str]] = {}
    source: dict[str, str] = {}
    committed_tests = (ROOT / ts.tests).read_text(encoding="utf-8") if ts.tests else None
    own = ROOT / ts.contract_dir / "evidence" / "pipeline.json"
    for pj in ([own] if own.is_file() else []) + sorted((ROOT / "docs").rglob("pipeline.json")):
        try:
            d = json.loads(pj.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        c = d.get("contract") or {}
        if Path(str(c.get("dir", ""))).name != ts.task:
            continue
        if sorted(c.get("wrong_patches") or []) != sorted(ts.shipped):
            continue
        sib = pj.parent / "test_feature.py"
        if committed_tests is not None and sib.is_file() and sib.read_text(encoding="utf-8") != committed_tests:
            continue
        for m in d.get("mutants") or []:
            if m.get("id") in ts.shipped and m.get("id") not in killing and m.get("failing") is not None:
                killing[m["id"]] = sorted(m["failing"])
                origin = pj.relative_to(ROOT).as_posix()
                if pj == own and (ROOT / ts.contract_dir / "source.json").is_file():
                    origin = json.loads((ROOT / ts.contract_dir / "source.json").read_text(encoding="utf-8"))["evidence"]
                source[m["id"]] = f"pipeline Docker run: {origin}"
        break
    extra = LEAN / "evidence-sources.json"
    if extra.is_file():
        for e in json.loads(extra.read_text(encoding="utf-8")).get(ts.task, []):
            for mid, tests in e.get("failing", {}).items():
                if mid in ts.shipped:
                    killing[mid] = sorted(tests)
                    source[mid] = e["source"]
    return killing, source


# --------------------------------------------------------------------------------------------- gen / check


def gen(ts: TaskSource) -> tuple[S.TaskGen | None, dict[str, Any]]:
    killing, source = killing_evidence(ts)
    test_src = (ROOT / ts.tests).read_text(encoding="utf-8") if ts.tests else None
    CERTS.mkdir(parents=True, exist_ok=True)
    try:
        g = S.generate(ts.task, ROOT / ts.spec, test_src, ts.shipped, killing,
                       killing_source="; ".join(f"{k}: {v}" for k, v in sorted(source.items())))
    except S.Unmodelled as exc:  # the spec itself is outside the model: no module, an uncertified manifest
        stale = TASKS_DIR / f"{S.module_name(ts.task)}.lean"
        if stale.exists():
            stale.unlink()
        man = {"task": ts.task, "module": None, "spec": ts.spec.as_posix(), "source_commit": ts.source_commit,
               "uncertified": str(exc), "certificates": [], "counts": {}, "unmodelled": [], "crosscheck": [],
               "interpreter_vs_tests": [], "covered_by_other_certificates": []}
        (CERTS / f"{ts.task}.json").write_text(S.dumps(man), encoding="utf-8", newline="\n")
        return None, man
    # the generator records each mutant's evidence source as a whole string; split it per mutant
    for row in g.crosscheck:
        row["evidence"] = source.get(row["mutant"], "")
    TASKS_DIR.mkdir(parents=True, exist_ok=True)
    CERTS.mkdir(parents=True, exist_ok=True)
    (TASKS_DIR / f"{g.module}.lean").write_text(g.lean, encoding="utf-8", newline="\n")
    man = S.manifest(g, ts.spec.as_posix(), ts.source_commit)
    (CERTS / f"{ts.task}.json").write_text(S.dumps(man), encoding="utf-8", newline="\n")
    return g, man


def _run(cmd: list[str], timeout: int = 7200) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=LEAN, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=timeout, check=False)


def kernel_check(src: str, module: str, man: dict[str, Any]) -> dict[str, Any]:
    """Compile a task module's text with Lean's kernel deciding every certificate, print the axioms of each, and
    fill ``man``'s ``checked`` and ``axioms``. A certificate is checked only if it compiled and uses no axiom
    beyond Lean's standard three."""
    exe = lake()
    if exe is None:
        return {"error": "Lean (lake) is not installed"}
    ns = f"RF.Tasks.{module}"
    names = re.findall(r"^theorem (\w+)", src, re.M)
    probe = LEAN / ".lake" / "axcheck" / f"{module}.lean"
    probe.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"#print axioms {ns}.{n}" for n in names]
    probe.write_text(src + NL + NL.join(lines) + NL, encoding="utf-8", newline=NL)
    t0 = time.monotonic()
    dep = _run([exe, "build", "RepoForgeIR.Eval", "RepoForgeIR.Ops.Declare", "RepoForgeIR.Ops.Help"])
    if dep.returncode != 0:
        return {"error": "the Lean semantics do not build", "log": _strip_ansi(dep.stdout)[-2000:]}
    r = _run([exe, "env", "lean", str(probe.relative_to(LEAN))])
    secs = time.monotonic() - t0
    out = _strip_ansi(r.stdout + r.stderr)
    flat = re.sub(r"\s+", " ", out)
    axioms: dict[str, list[str]] = {}
    for m in re.finditer(r"'([\w.]+)' (?:depends on axioms: \[([^\]]*)\]|does not depend on any axioms)", flat):
        name = m.group(1).rsplit(".", 1)[-1]
        axioms[name] = sorted(x.strip() for x in (m.group(2) or "").split(",") if x.strip())
    errors = [ln for ln in out.splitlines() if ": error" in ln]
    banned = [m.group(0).strip() for m in BANNED.finditer(src)]
    for c in man["certificates"]:
        ax = axioms.get(c["id"])
        c["axioms"] = ax
        c["checked"] = bool(ax is not None and set(ax) <= STANDARD_AXIOMS and not banned)
    return {"certificates": len(man["certificates"]), "checked": sum(1 for c in man["certificates"] if c["checked"]),
            "failed": [c["id"] for c in man["certificates"] if not c["checked"]], "errors": errors[:20],
            "banned": banned, "seconds": round(secs), "compiled": r.returncode == 0 and not errors}


def check(task: str) -> dict[str, Any]:
    """Kernel-check one generated task module; fill its manifest's ``checked`` and ``axioms``."""
    man_path = CERTS / f"{task}.json"
    man = json.loads(man_path.read_text(encoding="utf-8"))
    if man.get("module") is None:
        return {"task": task, "uncertified": man.get("uncertified")}
    module = man["module"].rsplit(".", 1)[-1]
    res = kernel_check((TASKS_DIR / f"{module}.lean").read_text(encoding="utf-8"), module, man)
    if "error" in res:
        return {"task": task, **res}
    man_path.write_text(S.dumps(man), encoding="utf-8", newline=NL)
    build_ok = False
    if res["compiled"]:
        build_ok = _run([lake(), "build", f"RepoForgeIR.Tasks.{module}"]).returncode == 0
    record_time(task, res["seconds"])
    return {"task": task, **{k: v for k, v in res.items() if k != "compiled"}, "module_built": build_ok}


def certify_into(task: str, spec_path: Path, test_src: str, wrong: list[str], killing: dict[str, list[str]] | None,
                 out_dir: Path, killing_source: str = "") -> dict[str, Any]:
    """Generate and kernel-check one task's certificates into ``out_dir`` (a session's evidence folder): the Lean
    module and its manifest. Nothing outside ``out_dir`` changes except Lean's build cache."""
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        g = S.generate(task, spec_path, test_src, wrong, killing, killing_source=killing_source)
    except S.Unmodelled as exc:
        man = {"task": task, "module": None, "uncertified": str(exc), "certificates": []}
        (out_dir / "manifest.json").write_text(S.dumps(man), encoding="utf-8", newline=NL)
        return {"status": "uncertified", "why": str(exc), "manifest": portable_path(out_dir / "manifest.json")}
    (out_dir / f"{g.module}.lean").write_text(g.lean, encoding="utf-8", newline=NL)
    man = S.manifest(g, portable_path(spec_path), None)  # relative inside the checkout: never a home path
    res = kernel_check(g.lean, g.module, man)
    (out_dir / "manifest.json").write_text(S.dumps(man), encoding="utf-8", newline=NL)
    status = "error" if "error" in res else ("certified" if not res["failed"] and not g.unmodelled and not g.partial
                                              else "partial")
    return {"status": status, **res, "unmodelled": len(g.unmodelled), "module": f"{g.module}.lean",
            "manifest": portable_path(out_dir / "manifest.json"),
            "crosscheck_mismatches": [r["mutant"] for r in g.crosscheck if r["only_in_evidence"] or r["only_predicted"]]}


def scan_banned() -> list[str]:
    """Banned constructs anywhere in the committed Lean sources."""
    hits = []
    for f in sorted((LEAN / "RepoForgeIR").rglob("*.lean")):
        text = re.sub(r"/-.*?-/", "", f.read_text(encoding="utf-8"), flags=re.S)
        text = re.sub(r"--[^\n]*", "", text)
        for m in BANNED.finditer(text):
            hits.append(f"{f.relative_to(LEAN).as_posix()}: {m.group(0).strip()}")
    return hits


# --------------------------------------------------------------------------------------------- summary

LAWS = {  # catalogue op -> the laws proved for it (lean/RepoForgeIR/Laws)
    "conflict": ["L1 conflict_symmetric"],
    "resolve_precedence": ["L2 precedence_first_with_data", "L2 precedence_falls_back_to_default"],
    "accumulate": ["L3 accumulate_never_above_max", "L3 accumulate_exclusive_below_max"],
    "require_together": ["L4 requireTogether_all_or_none"],
    "merge": ["L5 merge_unset_identity", "L5 merge_bySource_monotone"],
    "parse": ["L6 keyValue_round_trip"],
    "validate": ["L7 validate_idempotent"],
}
TIMES = CERTS / "check-times.json"
STANDARD = sorted(STANDARD_AXIOMS)


def record_time(task: str, seconds: int) -> None:
    times = json.loads(TIMES.read_text(encoding="utf-8")) if TIMES.is_file() else {}
    times[task] = seconds
    TIMES.write_text(json.dumps(dict(sorted(times.items())), indent=1) + "\n", encoding="utf-8", newline="\n")


def summary() -> dict[str, Any]:
    """``lean/certificates/summary.json``: per task status, counts, laws, axioms, cross-check and check time."""
    import yaml

    from repoforge.ir.models import Feature
    from repoforge.lean import testcases as TC

    times = json.loads(TIMES.read_text(encoding="utf-8")) if TIMES.is_file() else {}
    tasks = []
    for mp in sorted(CERTS.glob("*.json")):
        if mp.stem in ("summary", "check-times"):
            continue
        m = json.loads(mp.read_text(encoding="utf-8"))
        ts = contract_task(m["task"])
        f = Feature.model_validate(yaml.safe_load((ROOT / ts.spec).read_text(encoding="utf-8")))
        tm = TC.parse((ROOT / ts.tests).read_text(encoding="utf-8")) if ts.tests else None
        total_cases = (len(tm.invocations) + len(tm.rows) + len(tm.decls) + sum(1 for h in tm.help if not h.direct)
                       if tm else 0)
        certs = m["certificates"]
        ok = lambda kinds: sum(1 for c in certs if c["kind"] in kinds and c["checked"])  # noqa: E731
        cases = ok({"case", "guard", "row", "decl", "help"})
        mutants = ok({"mutant"})
        reasons = []
        if m.get("module") is None:
            status = "uncertified"
            reasons.append(f"outside the Lean model: {m.get('uncertified')}")
        else:
            if m.get("partial_extension_ops"):
                reasons.append("extension ops out of scope: " + ", ".join(m["partial_extension_ops"]))
            if cases < total_cases:
                reasons.append(f"{total_cases - cases} test case(s) not certified")
            if mutants < len(ts.shipped):
                reasons.append(f"{len(ts.shipped) - mutants} wrong patch(es) not certified")
            if any(not c["checked"] for c in certs):
                reasons.append("a certificate did not check")
            status = "certified" if not reasons else "partial"
        xc = LEAN / "crosscheck" / f"{m['task']}.json"
        cross = None
        if xc.is_file():
            x = json.loads(xc.read_text(encoding="utf-8"))
            cross = {"compared": x["compared"], "disagreements": len(x["disagreements"]), "seed": x["seed"]}
        axioms = sorted({a for c in certs for a in (c["axioms"] or [])})
        ops = sorted({o.op for o in f.ops})
        tasks.append({
            "task": m["task"], "status": status, "reasons": reasons, "module": m.get("module"),
            "source_commit": m.get("source_commit"),
            "cases": {"certified": cases, "total": total_cases},
            "mutants": {"certified": mutants, "total": len(ts.shipped)},
            "equivalent_mutants_bounded": ok({"equiv-bounded"}),
            "reachable_rules": ok({"reachability"}),
            "laws": sorted({law for op in ops for law in LAWS.get(op, [])}),
            "axioms": {"used": axioms, "standard_only": set(axioms) <= STANDARD_AXIOMS,
                       "all_checked": bool(certs) and all(c["checked"] for c in certs)},
            "crosscheck": cross,
            "wrong_patch_evidence_mismatches": [r["mutant"] for r in m.get("crosscheck", [])
                                                if r["only_in_evidence"] or r["only_predicted"]],
            "check_seconds": times.get(m["task"]),
        })
    out = {"schema": "repoforge-lean-summary/1", "lean_toolchain": (LEAN / "lean-toolchain").read_text().strip(),
           "standard_axioms": STANDARD, "tasks": tasks,
           "totals": {s: sum(1 for t in tasks if t["status"] == s) for s in ("certified", "partial", "uncertified")}}
    (CERTS / "summary.json").write_text(S.dumps(out), encoding="utf-8", newline="\n")
    return out
