"""v1.9 regression: every existing task stays byte-identical after a catalogue change (Principle 3).

Three tiers, no model in any of them:

* **spec** (default, no Docker): for every committed IR spec (the counted tasks and reference examples that have one,
  and the 13 set-B tasks) the code derives, again, everything a task is built from: the parsed spec, the cases and the
  interpreter's expected outcome for each, the differential rows, the spec mutants and the wrong-solution candidates,
  the instruction and the rendered test module. Each is hashed. The rendered tests and instruction are also compared
  with the committed contract files.
* **lean** (``--lean``): every committed Lean task module (``lean/RepoForgeIR/Tasks``) is regenerated from its spec,
  tests and evidence and compared with the committed text and certificate list; the set-B modules are regenerated
  too. With ``--kernel`` each module is kernel-checked again (core Lean, standard axioms only) and the checked counts
  must equal the committed ones.
* **packages** (``--packages``, Docker): every package is rebuilt from its contract with ``repoforge task build`` and
  its tree hash compared with the committed package.

The first run with ``--record`` writes the baseline (``scripts/v19/regress-baseline.json``), taken at the v1.8.5 tag
before any v1.9 change. Every later run compares with it and with the committed files.

    python scripts/v19/regress.py [--record] [--lean [--kernel]] [--packages] [--out <json>] [--only <id> ...]

Exit 0 when everything is identical, 1 otherwise.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
BASELINE = ROOT / "scripts" / "v19" / "regress-baseline.json"


def sha(data: str | bytes) -> str:
    return hashlib.sha256(data.encode() if isinstance(data, str) else data).hexdigest()


def tree(pkg: Path) -> str:
    rows = sorted(f"{p.relative_to(pkg).as_posix()} {sha(p.read_bytes())}"
                  for p in pkg.rglob("*") if p.is_file() and p.name != "repoforge-build.json")
    return sha("\n".join(rows))


# --------------------------------------------------------------------------------------------- inventory


def inventory() -> list[dict[str, Any]]:
    """Every shipped or shown task: the 18 counted, the 3 reference examples, the 13 set-B tasks."""
    out = []
    for it in json.loads((ROOT / "tasks" / "set.json").read_text(encoding="utf-8")):
        c = ROOT / it["contract"]
        out.append({"id": it["id"], "group": "counted" if it["counted"] else "reference", "contract": it["contract"],
                    "package": it["package"], "spec": f"{it['contract']}/spec.ir.yaml"
                    if (c / "spec.ir.yaml").is_file() else None, "setb": False})
    for row in json.loads((ROOT / "examples" / "factory-set" / "MANIFEST.json").read_text(encoding="utf-8"))["tasks"]:
        out.append({"id": f"setb-{row['id']}", "group": "set-b", "contract": row["contract"], "package": row["path"],
                    "spec": f"{row['contract']}/spec.ir.yaml", "setb": True})
    return out


# --------------------------------------------------------------------------------------------- spec tier


def _outcome(o: Any) -> Any:
    if o is None:
        return None
    return repr(o)


def _inv(inv: Any) -> Any:
    return [list(inv.argv), sorted(inv.env.items()), sorted((k, repr(v)) for k, v in inv.config.items()),
            sorted((k, repr(v)) for k, v in inv.defaults.items()), list(inv.input)]


def spec_tier(item: dict[str, Any]) -> dict[str, Any]:
    import yaml

    from repoforge.adapters.click_bindings.instruction_style import STYLE
    from repoforge.intent import strength
    from repoforge.ir.models import Feature
    from repoforge.stepper.flows.spec_compiled import load_pipeline
    from repoforge.synth.cases import derive_cases, differential_rows
    from repoforge.synth.instruction import render_instruction
    from repoforge.synth.mutants import mutants

    path = ROOT / item["spec"]
    text = path.read_text(encoding="utf-8")
    f = Feature.model_validate(yaml.safe_load(text))
    rec: dict[str, Any] = {"spec_file": sha(text), "spec_model": sha(json.dumps(f.model_dump(mode="json"),
                                                                                 sort_keys=True))}
    cases = derive_cases(f)
    rec["cases"] = sha(json.dumps([[c.op_id, c.kind, c.label, _inv(c.inv), _outcome(c.outcome), c.plain, c.public,
                                     c.case_id] for c in cases]))
    rec["case_count"] = len(cases)
    rows = differential_rows(f)
    rec["differential"] = sha(json.dumps([[_inv(c.inv), _outcome(c.outcome)] for c in rows]))
    ms = mutants(f)
    rec["mutants"] = sha(json.dumps([[m.id, m.kind, m.node, m.breaks,
                                      sha(json.dumps(m.feature.model_dump(mode="json"), sort_keys=True))] for m in ms]))
    rec["mutant_ids"] = [m.id for m in ms]
    rec["wrong_candidates"] = [m.id for m in strength.wrong_candidates(f)]
    if item["setb"]:
        cases = cases + strength.boundary_cases(f, cases)
    try:
        instruction = render_instruction(f, cases, STYLE)
        rec["instruction"] = sha(instruction)
    except Exception as exc:  # noqa: BLE001 - recorded as data
        instruction, rec["instruction"] = None, f"error: {type(exc).__name__}: {exc}"[:300]
    try:
        tests = load_pipeline().render_module(f, cases, rows)
        rec["tests"] = sha(tests)
    except Exception as exc:  # noqa: BLE001
        tests, rec["tests"] = None, f"error: {type(exc).__name__}: {exc}"[:300]
    cdir = ROOT / item["contract"]
    committed_tests = (cdir / "test_feature.py").read_text(encoding="utf-8") if (cdir / "test_feature.py").is_file() \
        else None
    committed_instr = (cdir / "instruction.md").read_text(encoding="utf-8") if (cdir / "instruction.md").is_file() \
        else None
    rec["tests_equal_committed"] = tests is not None and tests == committed_tests
    rec["instruction_equal_committed"] = instruction is not None and instruction == committed_instr
    return rec


# --------------------------------------------------------------------------------------------- Lean tier


def lean_tier(kernel: bool) -> dict[str, Any]:
    from repoforge.lean import certify as C
    from repoforge.lean import spec_to_lean as S

    out: dict[str, Any] = {}
    for man_path in sorted(C.CERTS.glob("*.json")):
        if man_path.name in ("summary.json", "check-times.json"):
            continue
        task = man_path.stem
        committed = json.loads(man_path.read_text(encoding="utf-8"))
        ts = C.contract_task(task)
        killing, source = C.killing_evidence(ts)
        test_src = (ROOT / ts.tests).read_text(encoding="utf-8") if ts.tests else None
        rec: dict[str, Any] = {}
        try:
            g = S.generate(ts.task, ROOT / ts.spec, test_src, ts.shipped, killing,
                           killing_source="; ".join(f"{k}: {v}" for k, v in sorted(source.items())))
        except S.Unmodelled as exc:
            rec["uncertified"] = str(exc)
            rec["equal_committed"] = committed.get("module") is None and committed.get("uncertified") == str(exc)
            out[task] = rec
            continue
        module_file = C.TASKS_DIR / f"{g.module}.lean"
        rec["module_text"] = sha(g.lean)
        rec["module_equal_committed"] = module_file.is_file() and module_file.read_text(encoding="utf-8") == g.lean
        man = S.manifest(g, ts.spec.as_posix(), ts.source_commit)
        ids = [c["id"] for c in man["certificates"]]
        rec["certificates"] = len(ids)
        rec["certificate_ids_equal_committed"] = ids == [c["id"] for c in committed["certificates"]]
        if kernel:
            res = C.kernel_check(g.lean, g.module, man)
            rec["kernel"] = {k: res.get(k) for k in ("certificates", "checked", "failed", "banned", "compiled", "error")}
            rec["checked_equal_committed"] = res.get("checked") == sum(1 for c in committed["certificates"]
                                                                         if c.get("checked"))
        out[task] = rec
    # set B: modules generated in the run's work folders; regenerate from the shipped contract
    for d in sorted((ROOT / "examples" / "factory-set").glob("*/contract")):
        task = f"setb-{d.parent.name}"
        prov = json.loads((d.parent / "provenance.json").read_text(encoding="utf-8"))
        ct = tomllib.loads((d / "contract.toml").read_text(encoding="utf-8"))
        shipped = [w["id"] for w in ct.get("wrong_patches", [])]
        rec = {}
        try:
            g = S.generate(d.parent.name, d / "spec.ir.yaml", (d / "test_feature.py").read_text(encoding="utf-8"),
                           shipped, None)
        except S.Unmodelled as exc:
            out[task] = {"uncertified": str(exc)}
            continue
        man = S.manifest(g, (d / "spec.ir.yaml").relative_to(ROOT).as_posix(), None)
        rec["module_text"] = sha(g.lean)
        rec["certificates"] = len(man["certificates"])
        if kernel:
            res = C.kernel_check(g.lean, g.module, man)
            rec["kernel"] = {k: res.get(k) for k in ("certificates", "checked", "failed", "banned", "compiled", "error")}
            lean_prov = prov.get("lean") or {}
            rec["committed_lean_status"] = lean_prov.get("status")
        out[task] = rec
    return out


# --------------------------------------------------------------------------------------------- packages tier


def packages_tier(items: list[dict[str, Any]]) -> dict[str, Any]:
    rf = ROOT / ".venv" / ("Scripts/repoforge.exe" if sys.platform == "win32" else "bin/repoforge")
    clone = ROOT / "workspace" / "click-full"
    out: dict[str, Any] = {}
    for it in items:
        pkg = ROOT / it["package"]
        tmp = Path(tempfile.mkdtemp(prefix="v19-regress-"))
        try:
            proc = subprocess.run([str(rf), "task", "build", str(ROOT / it["contract"]), "--out", str(tmp),
                                   "--clone", str(clone)], capture_output=True, text=True, encoding="utf-8",
                                  errors="replace")
            built = [p for p in tmp.iterdir() if (p / "repoforge-build.json").is_file()]
            if proc.returncode != 0 or not built:
                out[it["id"]] = {"built": False, "tail": (proc.stdout + proc.stderr)[-400:]}
                continue
            out[it["id"]] = {"built": True, "tree": tree(built[0]), "committed_tree": tree(pkg),
                             "identical": tree(built[0]) == tree(pkg)}
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return out


# --------------------------------------------------------------------------------------------- compare


def diff(base: Any, now: Any, path: str = "") -> list[str]:
    if isinstance(base, dict) and isinstance(now, dict):
        out = []
        for k in sorted(set(base) | set(now)):
            if k not in now:
                out.append(f"{path}{k}: missing now")
            elif k not in base:
                out.append(f"{path}{k}: new (not in the baseline)")
            else:
                out += diff(base[k], now[k], f"{path}{k}.")
        return out
    return [] if base == now else [f"{path.rstrip('.')}: {str(base)[:80]} -> {str(now)[:80]}"]


def main(argv: list[str]) -> int:
    record = "--record" in argv
    want_lean, kernel, want_pkgs = "--lean" in argv, "--kernel" in argv, "--packages" in argv
    out_path = Path(argv[argv.index("--out") + 1]) if "--out" in argv else None
    only = argv[argv.index("--only") + 1:] if "--only" in argv else []
    items = [i for i in inventory() if not only or i["id"] in only]
    t0 = time.monotonic()
    now: dict[str, Any] = {"spec": {}, "no_spec": []}
    for it in items:
        if it["spec"] is None:
            now["no_spec"].append(it["id"])
            continue
        now["spec"][it["id"]] = spec_tier(it)
    if want_lean:
        now["lean"] = lean_tier(kernel)
    if want_pkgs:
        now["packages"] = packages_tier(items)
    report: dict[str, Any] = {"tasks": len(items), "spec_tasks": len(now["spec"]), "no_spec_tasks": now["no_spec"]}
    if record:
        base = json.loads(BASELINE.read_text(encoding="utf-8")) if BASELINE.is_file() else {}
        base.update({k: v for k, v in now.items() if k != "no_spec"})
        BASELINE.parent.mkdir(parents=True, exist_ok=True)
        BASELINE.write_text(json.dumps(base, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        report["recorded"] = BASELINE.relative_to(ROOT).as_posix()
        differ: list[str] = []
        added: list[str] = []
    else:
        base = json.loads(BASELINE.read_text(encoding="utf-8"))
        differ = []
        for tier in ("spec", "lean"):
            if tier in now:
                b = {k: v for k, v in base.get(tier, {}).items() if k in now[tier]}
                differ += [f"{tier}.{d}" for d in diff(b, now[tier])]
    # a measurement the baseline did not take (the kernel tier: the baseline was recorded without --kernel) is an
    # addition, not a change; every value the baseline holds must still be equal
    added = [d for d in differ if d.endswith(": new (not in the baseline)")]
    differ = [d for d in differ if d not in added]
    committed_mismatch = sorted(k for k, v in now["spec"].items()
                                if not (v["tests_equal_committed"] and v["instruction_equal_committed"]))
    pk = now.get("packages", {})
    report.update({
        "identical_to_baseline": not differ, "differences": differ, "added_measurements": len(added),
        "spec_outputs_compared": sum(len(v) for v in now["spec"].values()),
        "rendered_tests_and_instruction_differ_from_committed_files": committed_mismatch,
        "lean_modules": len(now.get("lean", {})) or None,
        "lean_kernel_checked": kernel or None,
        "packages_rebuilt": len(pk) or None,
        "packages_identical": sum(1 for v in pk.values() if v.get("identical")) if pk else None,
        "packages_differ": sorted(k for k, v in pk.items() if not v.get("identical")) if pk else None,
        "seconds": round(time.monotonic() - t0)})
    if want_lean and kernel:
        kern = {k: v["kernel"] for k, v in now["lean"].items() if v.get("kernel")}
        report["lean_failed"] = sorted(k for k, v in kern.items()
                                       if v.get("failed") or v.get("error") or v.get("banned")
                                       or not v.get("compiled") or v.get("checked") != v.get("certificates"))
        report["lean_certificates_checked"] = sum(v.get("checked", 0) for v in kern.values())
    if out_path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps({"report": report, "results": now}, indent=1, sort_keys=True) + "\n",
                            encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=1))
    ok = not differ and (not pk or report["packages_differ"] == []) and not report.get("lean_failed")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
