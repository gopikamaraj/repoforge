"""The Docker half of a set-B candidate: tests at the pin and with the reference, every kept wrong solution, Lean,
the contract, two byte-identical builds, the official Harbor validation. One job at a time; no model."""

from __future__ import annotations

import os
import shutil
import time
from typing import Any

from repoforge.intent import gates as G
from repoforge.intent import strength
from repoforge.irloop import common as K


def build(fac: Any, rec: dict[str, Any]) -> dict[str, Any]:
    """Build and validate one candidate. ``--validate quick`` runs the sanity and wrong-solution tests with local pytest
    and Harbor once (nop, oracle); the default is the full matrix."""
    from repoforge.stepper.flows.spec_compiled import load_pipeline

    quick = (fac.settings.get("validate") or "full") == "quick"
    pipe = load_pipeline()
    original = pipe.run_tests
    if quick:
        from repoforge.intent import quick as Q

        checkout = K.ROOT / fac.env.conf["checkout"]
        pipe.run_tests = lambda tests, patch, keep=None, **kw: Q.run_tests(tests, patch, checkout=checkout, keep=keep)
    try:
        return _build(fac, rec, quick)
    finally:
        pipe.run_tests = original


def _build(fac: Any, rec: dict[str, Any], quick: bool) -> dict[str, Any]:
    from repoforge.irloop import stages as ST
    from repoforge.lean import certify as LEAN
    from repoforge.packaging.builder import build_package
    from repoforge.packaging.validate import validate_package
    from repoforge.stepper.flows.spec_compiled import load_pipeline
    from repoforge.synth.compile import CompileResult

    from repoforge.intent.setb import tasks_dir

    if os.environ.get("REPOFORGE_ENV_FILE"):
        raise SystemExit("build runs without the model: unset REPOFORGE_ENV_FILE")
    ST._env_for_pipeline()
    run, pid = fac.out, rec["pid"]
    work = run / "work" / pid / "build"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    out: dict[str, Any] = {"pid": pid, "task": rec["task"], "accepted": False, "stop": None,
                           "validation": "quick" if quick else "full"}
    t0 = time.monotonic()
    waits = run / "docker-waits.log"
    volatile: dict[str, Any] = {}

    def done(reason: str | None) -> dict[str, Any]:
        out["stop"], out["accepted"] = reason, reason is None
        K.write(run / "code" / pid / "build.json", K.dumps(out))
        K.write(run / "code" / pid / "timings.json", K.dumps({"build_seconds": round(time.monotonic() - t0),
                                                              **volatile}))
        return out

    pipe = load_pipeline()
    st: dict[str, Any] = {"argv": [str(run / "specs" / f"{pid}.ir.yaml"), "--advisor", "heuristic"],
                          "evidence_root": str(work / "pipeline"), "contracts_root": str(work / "contracts")}
    pipe.s_spec(st, None)
    f = st["feature"]
    patch = (run / "code" / pid / "reference.diff").read_bytes().decode("utf-8")
    ref = CompileResult(feature_id=f.id, rung=rec["code"]["rung"], holes=rec["code"]["holes"], unresolved=[],
                        patch=patch)
    st["ref"] = ref
    st["record"]["reference"] = {"produced": True, "rung": ref.rung, "determinism": ref.determinism}
    pipe.s_cases(st)
    st["cases"] = st["cases"] + strength.boundary_cases(f, st["cases"])
    pipe.s_tests(st)
    if K.sha(st["tests"]) != rec["tests"]["sha256"]:
        return done("tests_differ_from_the_gated_tests")
    if not quick:
        ST.wait_for_docker(waits)
    pipe.s_sanity(st)
    d = st["record"]["docker"]
    out["sanity"] = {"pin": d["pin"], "reference": d["reference"], "reference_failing": d["reference_failing"][:8]}
    if d["reference_failing"]:
        return done("reference_fails_tests_in_docker")

    kept, rows = [], []
    for w in rec["wrong"]:
        if not w["kept"]:
            continue
        wrong = (run / "code" / pid / "wrong" / f"{w['id']}.diff").read_bytes().decode("utf-8")
        m = next(x for x in strength.wrong_candidates(f) if x.id == w["id"])
        if not quick:
            ST.wait_for_docker(waits)
        result = pipe.run_tests({"test_feature.py": st["tests"]}, wrong, keep=st["ev"] / "mutants" / m.id)
        failing = sorted(k for k, v in result.outcomes.items() if v != "passed")
        count = strength.feature_failing(failing)
        rows.append({"id": m.id, "kind": m.kind, "feature_tests_failing": count})
        if result.applied and count >= strength.MIN_FAILING:
            kept.append({"id": m.id, "kind": m.kind, "node": m.node, "breaks": m.breaks, "failing": failing,
                         "patch": wrong, "rung": "deterministic+search"})
    out["wrong_solutions"] = rows
    st["kept"] = kept
    st["record"]["mutant_kill_rate"] = {"compiled_and_different": len(rows), "killed": len(kept)}
    if len(kept) < 2:
        return done("fewer_than_2_strong_wrong_solutions")
    pipe.s_instruction(st)
    missing = G.instruction_problems(f, st["instruction"])
    if st["leaks"] or missing:
        out["instruction_problems"] = [str(x) for x in st["leaks"][:3]] + missing
        return done("instruction")
    lr = LEAN.certify_into(f.id, run / "specs" / f"{pid}.ir.yaml", st["tests"], [m["id"] for m in kept],
                           {m["id"]: m["failing"] for m in kept}, work / "lean-final",
                           killing_source="this run's Docker runs")
    out["lean"] = {k: lr.get(k) for k in ("status", "certificates", "checked", "failed", "crosscheck_mismatches")}
    if lr["status"] != "certified":
        return done("lean_not_certified")
    st["make_contract"] = True
    if pipe.s_contract(st, None) != 0:
        return done("fewer_than_2_killed_wrong_solutions")
    cdir = st["contract_dir"]
    chosen = {p.stem for p in (cdir / "wrong").glob("*.diff")}
    out["fewest_failing_feature_tests"] = min(r["feature_tests_failing"] for r in rows if r["id"] in chosen)
    out["wrong_in_package"] = sorted(chosen)
    bad = G.code_problems({"solution": patch, **{m["id"]: m["patch"] for m in kept}}, st["tests"])
    if bad:
        out["guardrail"] = bad
        return done("guardrail")

    data = K.ROOT / ".repoforge"
    tmp = data / "setb-tasks" / (run.parent.name + "-" + run.name)
    clone = K.ROOT / fac.env.conf["full_clone"]
    digests, package = [], None
    for i in (1, 2):
        ST.wait_for_docker(waits)
        built = build_package(cdir, tmp / f"{pid}-build{i}", data, clone=clone)
        digests.append(ST.tree_digest(built.package_dir))
        package = built.package_dir
    out["build_twice_identical"] = digests[0] == digests[1]
    out["package_files"] = len(digests[0])
    out["package_sha256"] = K.sha(K.dumps(digests[0]))
    if digests[0] != digests[1]:
        return done("two_builds_differ")
    ST.wait_for_docker(waits)
    report = validate_package(package, data / "setb-validation" / (run.parent.name + "-" + run.name) / pid, data,
                              quick=quick)
    runs = [{"label": x["label"], "reward": x["reward"].get("reward")} for x in report["runs"]]
    out["harbor"] = {"verdict": report["verdict"], "reasons": report["reasons"][:6], "runs": runs,
                     "validation": report["validation"]}
    volatile["validation_id"] = report["validation_id"]
    base = tasks_dir(fac.run_id, fac.replay) / rec["task"]
    if base.exists():
        shutil.rmtree(base)
    for p in __import__("pathlib").Path(report["evidence_dir"]).iterdir():
        if p.is_file() and p.suffix in (".md", ".json"):
            (base / "evidence").mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, base / "evidence" / p.name)
    if report["verdict"] != ("QUICK_OK" if quick else "ACCEPTED"):
        return done("harbor_not_accepted")
    shutil.copytree(package, base / "package", ignore=shutil.ignore_patterns("repoforge-build.json"))
    shutil.copytree(cdir, base / "contract")
    K.write(base / "provenance.json", K.dumps({
        "counted": False, "set": "B", "source": "world-gap", "run_id": fac.run_id, "candidate": pid,
        "chooser": rec["chooser"], "model": rec["model"], "decisions": rec["decisions"], "gap": rec["gap"],
        "attach_point": rec["target"], "rules": rec["rules"], "cell": rec["cell"], "type_name": rec["type_name"],
        "lean": out["lean"], "harbor": out["harbor"], "validation": out["validation"], "wrong_solutions": rows,
        "fewest_failing_feature_tests": out["fewest_failing_feature_tests"],
        "distance_to_set_a": rec["distance_to_counted"], "package_sha256": out["package_sha256"]}))
    out["package"] = f"{rec['task']}/package"
    return done(None)
