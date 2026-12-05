"""Stage 7: wrong solutions, instruction, two byte-identical builds, the official Harbor matrix, guardrail and
secret-echo checks, provenance. No model: the process must not even have the endpoint configuration.

Packages go to ``examples/factory-run/<repo>/<run-id>/<task>/`` with ``counted = false``. Durations go to
``timings.json`` only, so every other record replays byte-identically.
"""

from __future__ import annotations

import os
import shutil
import time
from pathlib import Path
from typing import Any

from repoforge.irloop import common as K
from repoforge.irloop import funnel as F


def guardrails(f: Any) -> dict[str, Any]:
    from repoforge.ir import policy as IP
    from repoforge.synth.cases import derive_cases
    from repoforge.world import guard as G

    pol = G.load_policy(K.ROOT / "world" / "policy.toml")
    inv = G.invariants(f, pol, [c.inv for c in derive_cases(f)])
    echo = IP.secret_echo(f)
    return {"invariants": inv, "secret_echo": [str(x) for x in echo],
            "ok": not any(inv.values()) and not echo}


def _contract_facts(report: dict[str, Any]) -> dict[str, Any]:
    runs = [{"label": x["label"], "reward": x["reward"].get("reward")} for x in report["runs"]]
    return {"verdict": report["verdict"], "reasons": report["reasons"][:6], "runs": runs}


def build_intent(env: F.Env, repo: str, rec: dict[str, Any], coded: dict[str, Any], run: Path, packages: Path,
                 run_id: str, *, strength_gate: bool = False) -> dict[str, Any]:
    from repoforge.irloop import stages as ST
    from repoforge.lean import certify as C
    from repoforge.packaging.builder import build_package
    from repoforge.packaging.validate import validate_package
    from repoforge.stepper.flows.spec_compiled import load_pipeline
    from repoforge.synth.compile import CompileResult

    if os.environ.get("REPOFORGE_ENV_FILE"):
        raise SystemExit("build runs without the model: unset REPOFORGE_ENV_FILE")
    ST._env_for_pipeline()
    pid = rec["pid"]
    work = run / "work" / pid / "build"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    out: dict[str, Any] = {"pid": pid, "accepted": False, "stop": None}
    t0 = time.monotonic()
    waits = run / "docker-waits.log"
    volatile: dict[str, Any] = {}  # differs between a run and its replay, so kept out of build.json

    def done(reason: str | None) -> dict[str, Any]:
        out["stop"], out["accepted"] = reason, reason is None
        K.write(run / "code" / pid / "build.json", K.dumps(out))
        K.write(run / "code" / pid / "timings.json",
                K.dumps({"build_seconds": round(time.monotonic() - t0), **volatile}))
        return out

    pipe = load_pipeline()
    st: dict[str, Any] = {"argv": [str(run / rec["spec"]), "--advisor", "heuristic"],
                          "evidence_root": str(work / "pipeline"), "contracts_root": str(work / "contracts")}
    ST.wait_for_docker(waits)
    st["transform_rules"] = strength_gate  # runs from before v1.8.1 replay with the old instruction text
    pipe.s_spec(st, None)
    f = st["feature"]
    out["guardrails"] = guardrails(f)
    if not out["guardrails"]["ok"]:
        return done("guardrail")
    patch = (run / "code" / pid / "reference.diff").read_bytes().decode("utf-8")
    ref = CompileResult(feature_id=f.id, rung=coded["rung"], holes=coded["holes"], unresolved=coded["unresolved"],
                        patch=patch)
    used_model = coded["rung"] == "llm"
    if used_model:
        ref.llm = coded["writer"]
    st["ref"] = ref
    st["record"]["reference"] = {"produced": True, "rung": coded["rung"], "determinism": ref.determinism}
    pipe.s_cases(st)
    pipe.s_tests(st)
    pipe.s_sanity(st)
    d = st["record"]["docker"]
    out["sanity"] = {"pin": d["pin"], "reference": d["reference"], "reference_failing": d["reference_failing"][:8]}
    if d["reference_failing"]:
        return done("reference_fails_tests_in_docker")
    ST.wait_for_docker(waits)
    pipe.s_mutants(st, None)
    if strength_gate:
        from repoforge.intent import strength

        before = strength.weak(st.get("kept") or [])
        extra = strength.boundary_cases(f, st["cases"]) if before else []
        if extra:  # the tests changed, so the reference and every wrong solution are run again
            st["cases"] = list(st["cases"]) + extra
            pipe.s_tests(st)
            ST.wait_for_docker(waits)
            pipe.s_sanity(st)
            d = st["record"]["docker"]
            if d["reference_failing"]:
                return done("reference_fails_extra_cases_in_docker")
            ST.wait_for_docker(waits)
            pipe.s_mutants(st, None)
        out["strength"] = {"minimum_failing": strength.MIN_FAILING, "weak_before": before,
                           "extra_cases": len(extra), "weak_after": strength.weak(st.get("kept") or [])}
    out["mutants"] = st["record"]["mutant_kill_rate"]
    pipe.s_instruction(st)
    if st["leaks"]:
        out["leaks"] = st["leaks"][:3]
        return done("instruction_leak")
    kept = st.get("kept") or []
    lr = C.certify_into(f.id, Path(st["spec"]), st["tests"], [m["id"] for m in kept],
                        {m["id"]: sorted(m.get("failing") or []) for m in kept}, work / "lean-final",
                        killing_source="this run's Docker runs")
    out["lean"] = {k: lr.get(k) for k in ("status", "certificates", "checked", "failed", "crosscheck_mismatches")}
    st["make_contract"] = True
    if pipe.s_contract(st, ST._Named() if used_model else None) != 0:
        return done("fewer_than_2_killed_wrong_solutions")
    cdir = Path(st["contract_dir"])
    data = K.ROOT / ".repoforge"
    tmp = data / "intent-tasks" / run.name
    clone = K.ROOT / env.conf["full_clone"]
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
    report = validate_package(package, data / "intent-validation" / run.name / pid, data)
    out["harbor"] = _contract_facts(report)
    volatile["validation_id"] = report["validation_id"]
    keep = run / "validation" / pid
    keep.mkdir(parents=True, exist_ok=True)
    for p in Path(report["evidence_dir"]).iterdir():
        if p.is_file() and p.suffix in (".md", ".json"):
            shutil.copyfile(p, keep / p.name)
    if report["verdict"] != "ACCEPTED":
        return done("harbor_not_accepted")
    dest = packages / f.id
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(package, dest / "package", ignore=shutil.ignore_patterns("repoforge-build.json"))
    shutil.copytree(cdir, dest / "contract")
    idea = rec.get("idea") or {}
    K.write(dest / "provenance.json", K.dumps({
        "counted": False, "source": "intent-synthesis" if rec["source"] == "intent" else rec["source"],
        "model": "gemma4:31b (local)", "run_id": run_id, "repo": repo, "candidate": pid,
        "gap": idea.get("anchor"), "grounding": rec.get("grounding"), "cell": rec.get("cell"),
        "surface": idea.get("target"), "rung": coded["rung"], "lean": out["lean"], "harbor": out["harbor"],
        "scenario": idea.get("scenario")}))
    out["package"] = f"{f.id}/package"  # relative to the run's packages folder
    out["task"] = f.id
    return done(None)
