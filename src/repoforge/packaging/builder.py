"""``repoforge task build``: contract -> rendered package -> calibration -> id lists + build record.

Calibration runs the package's **own** verifier script (tests/test.sh with RF_CALIBRATE=1) in the
package's **own** verifier image, twice:
  * baseline: /app is the pristine checkout taken from the agent image;
  * reference: the same checkout with solution/patch.diff applied by `git apply` in the agent image.
The /app tree moves between containers in Docker volumes, never through the host filesystem.
Test ids are extracted with the package's own score.py, so build and verifier agree by construction.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import sys
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType
from typing import Any

from repoforge.adapters import get_adapter
from repoforge.adapters.python_uv import FEATURE_TEST_FILE
from repoforge.contracts.loader import LoadedContract, load_contract
from repoforge.core.fs import portable_path
from repoforge.core.exceptions import BaselineFailuresError, PackageBuildError
from repoforge.core.hashing import sha256_bytes
from repoforge.packaging import docker_ops
from repoforge.packaging.history import check_history
from repoforge.packaging.render import BUILD_RECORD, FACTORY_VERSION, package_name, render, task_toml, write_files
from repoforge.stepper import capture  # complete capture (no-op outside a captured run)


@dataclass(frozen=True)
class BuildResult:
    package_dir: Path
    record: dict[str, Any]


def _score_module(path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location("repoforge_package_score", path)
    if spec is None or spec.loader is None:
        raise PackageBuildError("cannot load score.py", path=str(path))
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True  # never leave __pycache__ inside the package
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


def _tag(name: str, kind: str, context: Path) -> str:
    digest = sha256_bytes(b"".join(
        p.relative_to(context).as_posix().encode() + b"\0" + p.read_bytes()
        for p in sorted(context.rglob("*")) if p.is_file()
    ))
    return f"{docker_ops.prefix()}repoforge-build/{name}-{kind}:{digest[:12]}"


def _calibration_run(label: str, volume: str, verifier_tag: str, out: Path) -> dict[str, Any]:
    logs = out / label
    logs.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    sec = capture.Section("calibration", label, volume=volume, image=verifier_tag)
    proc = docker_ops.run(
        "run", "--rm", "-e", "RF_CALIBRATE=1", "-v", f"{volume}:/app", "-v", f"{logs.resolve()}:/logs/verifier",
        verifier_tag, "bash", "/tests/test.sh", timeout=1800, check=False,
    )
    (logs / "test-stdout.txt").write_bytes(proc.stdout + proc.stderr)
    codes = (logs / "exit-codes.txt").read_text(encoding="utf-8").split() if (logs / "exit-codes.txt").is_file() else []
    for junit in sorted(logs.glob("*junit*.xml")):
        capture.file(junit, "junit")
    sec.close("pass" if proc.returncode == 0 and len(codes) == 3 else "error", None, None, exit_codes=codes)
    if proc.returncode != 0 or len(codes) != 3:
        raise PackageBuildError("calibration run did not complete", label=label, exit_code=proc.returncode,
                                log=str(logs / "test-stdout.txt"))
    return {"label": label, "feature_exit": int(codes[0]), "regression_exit": int(codes[1]), "precheck": codes[2],
            "seconds": round(time.monotonic() - started, 1), "logs": portable_path(logs)}


def _reproduction_run(label: str, volume: str, env_tag: str, script_dir: Path, out: Path) -> dict[str, Any]:
    """Run the contract's reproduction script in the agent image (network off) against one /app volume."""
    proc = docker_ops.run(
        "run", "--rm", "--network", "none", "-v", f"{volume}:/app", "-v", f"{script_dir.resolve()}:/repro:ro",
        env_tag, "python", "-I", "/repro/repro.py", timeout=600, check=False,
    )
    output = (proc.stdout + proc.stderr).decode("utf-8", "replace")
    (out / f"reproduction-{label}.txt").write_text(f"[exit {proc.returncode}]\n{output}", encoding="utf-8")
    return {"exit_code": proc.returncode, "output": output[-4000:]}


def check_reproduction(facts: dict[str, Any]) -> list[str]:
    """A reproduction proves the bug only if it fails at the pin and passes with the reference patch."""
    problems = []
    pin, ref = facts["at_pin"], facts["with_reference"]
    if pin["exit_code"] != 1 or "REPRODUCED:" not in pin["output"]:
        problems.append(f"at the pin: expected exit 1 and a 'REPRODUCED:' line, got exit {pin['exit_code']}")
    if ref["exit_code"] != 0 or "FIXED:" not in ref["output"]:
        problems.append(f"with the reference patch: expected exit 0 and a 'FIXED:' line, got exit {ref['exit_code']}")
    return problems


def _fixed_files(package_dir: Path, volume: str, env_tag: str) -> dict[str, bytes]:
    """The files the fix changes, as they are once the fix is applied (read from the reference volume)."""
    patch = (package_dir / "solution" / "patch.diff").read_text(encoding="utf-8")
    paths = sorted({line[6:] for line in patch.splitlines() if line.startswith("+++ b/")})
    return {p: docker_ops.run("run", "--rm", "-v", f"{volume}:/app", env_tag, "cat", f"/app/{p}", timeout=600).stdout
            for p in paths}


def calibrate(package_dir: Path, name: str, out: Path, reproduction: bytes | None = None,
              bugfix_pin: str | None = None) -> dict[str, Any]:
    """Run baseline and reference calibrations. Returns the raw facts; the caller decides.

    ``bugfix_pin``: the package injects a bug into that commit; the agent image must then pass the history check, and
    the reference run's tree is the fixed one."""
    if not docker_ops.daemon_available():
        from repoforge.core.exceptions import FactoryInfrastructureError
        raise FactoryInfrastructureError("Docker daemon is not reachable")
    env_tag = _tag(name, "env", package_dir / "environment")
    ver_tag = _tag(name, "verifier", package_dir / "tests")
    t0 = time.monotonic()
    env_id = docker_ops.build(package_dir / "environment", env_tag, timeout=1800)
    ver_id = docker_ops.build(package_dir / "tests", ver_tag, timeout=1800)
    capture.record("images", env={"tag": env_tag, "id": env_id}, verifier={"tag": ver_tag, "id": ver_id})
    build_seconds = round(time.monotonic() - t0, 1)

    suffix = uuid.uuid4().hex[:10]
    volumes = {"baseline": f"{docker_ops.prefix()}rf-cal-{suffix}-base",
               "reference": f"{docker_ops.prefix()}rf-cal-{suffix}-ref"}
    runs: dict[str, Any] = {}
    repro: dict[str, Any] | None = None
    history: dict[str, Any] | None = None
    try:
        for vol in volumes.values():
            docker_ops.volume_create(vol)
            docker_ops.run("run", "--rm", "-v", f"{vol}:/seed", env_tag, "sh", "-c", "cp -a /app/. /seed/", timeout=600)
        apply = docker_ops.run(
            "run", "--rm", "-v", f"{volumes['reference']}:/app",
            "-v", f"{(package_dir / 'solution').resolve()}:/solution:ro",
            env_tag, "sh", "-c", "cd /app && git apply /solution/patch.diff", timeout=600, check=False,
        )
        if apply.returncode != 0:
            raise PackageBuildError("reference patch does not apply at the pin",
                                    stderr=apply.stderr.decode("utf-8", "replace")[-2000:])
        if bugfix_pin is not None:
            history = check_history(env_tag, bugfix_pin,
                                    _fixed_files(package_dir, volumes["reference"], env_tag))
        if reproduction is not None:
            script_dir = out / "reproduction"
            script_dir.mkdir(parents=True, exist_ok=True)
            (script_dir / "repro.py").write_bytes(reproduction)
            repro = {"script_sha256": sha256_bytes(reproduction),
                     "at_pin": _reproduction_run("at-pin", volumes["baseline"], env_tag, script_dir, out),
                     "with_reference": _reproduction_run("with-reference", volumes["reference"], env_tag,
                                                         script_dir, out)}
        for label, vol in volumes.items():
            runs[label] = _calibration_run(label, vol, ver_tag, out)
    finally:
        for vol in volumes.values():
            docker_ops.volume_rm(vol)
    return {"env_image": env_tag, "env_image_id": env_id, "verifier_image": ver_tag, "verifier_image_id": ver_id,
            "image_build_seconds": build_seconds, "runs": runs, "reproduction": repro,
            **({"history_check": history} if history is not None else {})}


def build_package(contract_dir: Path, tasks_root: Path, data_dir: Path, *, clone: Path | None = None) -> BuildResult:
    loaded: LoadedContract = load_contract(contract_dir)
    c = loaded.contract
    adapter = get_adapter(c.repo.adapter)
    name = package_name(loaded)
    package_dir = tasks_root / name
    if package_dir.exists() and not (package_dir / BUILD_RECORD).is_file():
        raise PackageBuildError(
            "Refusing to replace a package RepoForge did not generate (no build record); choose another --out",
            package_dir=str(package_dir),
        )
    build_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:6]
    out = data_dir / "builds" / name / build_id

    snapshot_id = None
    if clone is not None:
        from repoforge.repository.service import SnapshotService
        outcome = SnapshotService(data_dir).create(
            clone, revision=c.repo.commit, image=adapter.base_image,
            build_command=adapter.install_command, test_command="pytest (pristine tests, see tests/test.sh)",
        )
        snapshot_id = outcome.snapshot.snapshot_id

    files = render(loaded, package_dir)
    staging = tasks_root / f".{name}.staging-{build_id}"
    if staging.exists():
        shutil.rmtree(staging)
    write_files(staging, files)
    try:
        facts = calibrate(staging, name, out, loaded.read(c.reproduction) if c.reproduction else None,
                          c.repo.commit if c.setup_patch else None)
        if facts["reproduction"] is not None:
            problems = check_reproduction(facts["reproduction"])
            if problems:
                raise PackageBuildError("The reproduction does not show the bug at the pin and its fix",
                                        problems=problems, logs=str(out))
        score = _score_module(staging / "tests" / "score.py")
        cfg = adapter.verifier_config()
        base_logs = Path(facts["runs"]["baseline"]["logs"])
        ref_logs = Path(facts["runs"]["reference"]["logs"])
        # the scorer rejects a run whose exit code contradicts its report: find that here, not in the Harbor matrix
        for label, logs in (("baseline", base_logs), ("reference", ref_logs)):
            for kind, key in (("feature", "feature"), ("regression", "regression")):
                problem = score.exit_code_problem(
                    f"{label} {kind}", facts["runs"][label][f"{kind}_exit"],
                    score.outcomes(logs / f"{kind}-junit.xml", cfg[f"{key}_id"]))
                if problem:
                    raise PackageBuildError("A calibration run's exit code contradicts its test report",
                                            problem=problem, logs=str(logs))

        baseline_reg = score.outcomes(base_logs / "regression-junit.xml", cfg["regression_id"])
        failing = sorted(t for t, s in baseline_reg.items() if s in ("failed", "error"))
        if failing and not c.setup_patch:
            raise BaselineFailuresError("The repository's own suite fails at the pin", count=len(failing),
                                        tests=failing[:50], logs=str(base_logs))
        baseline_pass = sorted(t for t, s in baseline_reg.items() if s == "passed")

        ref_feat = score.outcomes(ref_logs / "feature-junit.xml", cfg["feature_id"])
        not_passing = sorted(t for t, s in ref_feat.items() if s != "passed")
        if not ref_feat or not_passing:
            raise PackageBuildError("The reference patch does not pass every feature test", tests=not_passing,
                                    logs=str(ref_logs))
        ref_reg = score.outcomes(ref_logs / "regression-junit.xml", cfg["regression_id"])
        fail_to_pass: list[str] = []
        if c.setup_patch:
            # a bugfix task: the reference tree (the pin) is the clean baseline. Every test that fails on the buggy
            # tree must pass with the fix; those are the upstream tests the bug broke.
            broken = sorted(t for t, s in ref_reg.items() if s in ("failed", "error"))
            if broken:
                raise BaselineFailuresError("The repository's own suite fails with the fix applied", count=len(broken),
                                            tests=broken[:50], logs=str(ref_logs))
            unfixed = sorted(t for t in failing if ref_reg.get(t) != "passed")
            if unfixed:
                raise PackageBuildError("Tests the bug breaks do not pass with the fix", tests=unfixed[:50],
                                        logs=str(ref_logs))
            fail_to_pass = failing
            lost = sorted(t for t in baseline_pass if ref_reg.get(t) != "passed")
            baseline_pass = sorted(t for t, s in ref_reg.items() if s == "passed")
        else:
            lost = sorted(t for t in baseline_pass if ref_reg.get(t) != "passed")
        if lost:
            raise PackageBuildError("The reference patch breaks baseline-passing tests", tests=lost[:50],
                                    logs=str(ref_logs))

        base_feat = score.outcomes(base_logs / "feature-junit.xml", cfg["feature_id"])
        if all(base_feat.get(t) == "passed" for t in ref_feat):
            raise PackageBuildError("Every feature test already passes at the pin: nothing discriminates the change",
                                    logs=str(base_logs))
        guards = sorted(t for t in ref_feat if base_feat.get(t) == "passed")
        if guards and not c.task.guard_note:
            raise PackageBuildError("Feature tests pass at the pin (guards) but the contract does not say what they "
                                    "protect: set task.guard_note", guards=guards)
        feature_ids = sorted(ref_feat)
        # Participant Guide rule 4/6: fail_to_pass = feature tests that fail at the pin and pass with the solution;
        # pass_to_pass = guards (feature-file tests that already pass at the pin) + the repository's own suite.
        f2p_ids = [t for t in feature_ids if base_feat.get(t) != "passed"]
        guard_ids = [t for t in feature_ids if base_feat.get(t) == "passed"]
        files["tests/fail_to_pass.json"] = (json.dumps(f2p_ids, indent=1) + "\n").encode()
        files["tests/pass_to_pass.json"] = (json.dumps(
            [f"{FEATURE_TEST_FILE}::{t}" for t in guard_ids] + baseline_pass, indent=1) + "\n").encode()
        files["tests/feature_tests.txt"] = ("\n".join(feature_ids) + "\n").encode()
        files["tests/regression_baseline.txt"] = ("\n".join(baseline_pass) + "\n").encode()
        files["task.toml"] = task_toml(loaded, adapter, feature_tests=len(feature_ids),
                                       regression_tests=len(baseline_pass), snapshot_id=snapshot_id).encode()
        record = {
            "factory_version": FACTORY_VERSION,
            "build_id": build_id,
            "built_at": datetime.now(UTC).isoformat(),
            "contract_dir": portable_path(contract_dir),
            "contract_sha256": loaded.contract_sha256,
            "adapter": adapter.name,
            "snapshot_id": snapshot_id,
            "task_type": c.task.type,
            "guard_note": c.task.guard_note,
            "public_prior_attempt": c.task.public_prior_attempt.model_dump(mode="json"),
            "wrong_patches": [{"id": w.id, "label": w.label, "breaks": w.breaks,
                               "expect_failing": list(w.expect_failing)} for w in c.wrong_patches],
            "calibration": {
                **facts,
                "baseline_regression": {"passed": len(baseline_pass),
                                        "skipped_or_xfail": sum(1 for s in baseline_reg.values() if s == "skipped")},
                "baseline_feature_passing": sorted(t for t, s in base_feat.items() if s == "passed"),
                "reference_feature_passed": len(feature_ids),
            },
            "files": {rel: sha256_bytes(data) for rel, data in sorted(files.items())},
        }
        if c.setup_patch:
            record["calibration"]["fail_to_pass"] = fail_to_pass
        files[BUILD_RECORD] = (json.dumps(record, indent=2, sort_keys=True) + "\n").encode()
        capture.decision("build.files", candidates=[{"path": rel, "sha256": h} for rel, h in record["files"].items()],
                         chosen=None, why="every emitted package file with its hash; provenance in the build record",
                         contract_sha256=loaded.contract_sha256, build_id=build_id)
        write_files(staging, {k: files[k] for k in ("tests/feature_tests.txt", "tests/regression_baseline.txt",
                                                    "tests/fail_to_pass.json", "tests/pass_to_pass.json",
                                                    "task.toml", BUILD_RECORD)})
        if package_dir.exists():
            shutil.rmtree(package_dir)
        staging.rename(package_dir)
    finally:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
    return BuildResult(package_dir=package_dir, record=record)
