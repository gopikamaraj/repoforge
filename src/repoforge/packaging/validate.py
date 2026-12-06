"""``repoforge task validate``: run a package's full matrix through ``harbor run`` and decide.

Matrix (STEP2_PROMPT §4):
Feature tests come in two groups (ADR-024). **Guard** tests already passed at the pin during build
calibration (recorded in the build record); change and bugfix tasks use them to pin the behaviour that
must NOT change. Every other feature test is a **behaviour** test: it exists to detect the change.

  oracle        reward 1, every behaviour test and every guard test passed, no baseline test lost
  nop           reward 0, every behaviour test failed for a behavioural reason (MISSING_API or ASSERTION),
                every guard test passed, at least one behaviour test exists, no baseline test lost, no scorer
                problem (so the 0 is not a crash or a tamper flag)
  wrong[i]      reward below 1.0 (rule 6: share of fail-to-pass tests), every test the contract expects to fail failed with ASSERTION
  oracle-repeat reward 1 and per-test outcomes identical to the first oracle run

An infrastructure failure (Docker, image build, Harbor exception, no reward file) is retried once and
then makes the package UNVERIFIED. It is never turned into a pass or a fail.
Verdicts: ACCEPTED (every check holds), REJECTED (a check failed; reasons listed), UNVERIFIED.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tarfile
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from repoforge.contracts.loader import load_contract
from repoforge.core.fs import portable_path
from repoforge.core.enums import FailureClass, TestOutcome
from repoforge.core.exceptions import FactoryInfrastructureError, PackageBuildError
from repoforge.packaging.render import BUILD_RECORD
from repoforge.runner.junit import InvalidResultError, parse_junit
from repoforge.stepper import capture  # complete capture (no-op outside a captured run)

BEHAVIOURAL = {FailureClass.MISSING_API.value, FailureClass.ASSERTION.value}


@dataclass
class RunRecord:
    label: str
    agent: str
    patch: str
    attempt: int
    harbor_exit: int | None = None
    infrastructure: str | None = None
    reward: dict[str, Any] = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)
    feature: dict[str, list[str | None]] = field(default_factory=dict)  # name -> [outcome, failure class]
    regression_passed: list[str] = field(default_factory=list)
    harbor_runtime: str | None = None
    trial_seconds: float | None = None
    verifier_seconds: float | None = None
    wall_seconds: float | None = None
    trial_dir: str | None = None
    checks: list[str] = field(default_factory=list)  # failed checks (empty = ok)


def read_id_list(path: Path) -> list[str]:
    """One test id per line. Ids may contain spaces (pytest parametrisation), so never split on whitespace."""
    return [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


def split_counts(feature: dict[str, list[str | None]], expected: list[str], guards: frozenset[str]) -> dict[str, int]:
    """Passed/total for behaviour tests and for guard tests in one run."""
    def passed(names: list[str]) -> int:
        return sum(1 for n in names if (feature.get(n) or [None])[0] == "PASSED")
    behaviour = [n for n in expected if n not in guards]
    guard = [n for n in expected if n in guards]
    return {"behaviour_passed": passed(behaviour), "behaviour_total": len(behaviour),
            "guards_passed": passed(guard), "guards_total": len(guard)}


def describe_split(c: dict[str, int]) -> str:
    """e.g. 'behaviour 0/6 pass, guards 7/7 pass'."""
    text = f"behaviour {c['behaviour_passed']}/{c['behaviour_total']} pass"
    return text + (f", guards {c['guards_passed']}/{c['guards_total']} pass" if c["guards_total"] else ", no guards")


def _seconds(span: dict[str, Any] | None) -> float | None:
    if not span or not span.get("started_at") or not span.get("finished_at"):
        return None
    f = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00"))  # noqa: E731
    return round((f(span["finished_at"]) - f(span["started_at"])).total_seconds(), 1)


def _feature_outcomes(path: Path) -> dict[str, list[str | None]]:
    parsed = parse_junit(path.read_bytes())
    out: dict[str, list[str | None]] = {}
    for t in [*parsed.tests, *parsed.collection_errors]:
        name = t.identity.rsplit("::", 1)[-1] or "<collection>"
        out[name] = [t.outcome.value, t.failure_class.value if t.failure_class else None]
    return out


def keep_environment() -> list[str]:
    """Harbor deletes a run's environment (and its image layers) when the run ends, so the next run builds it again.
    ``--no-delete`` keeps them: later runs of the same package start about 20 s sooner (measured, v1.8.5). It changes
    no package file. ``REPOFORGE_HARBOR_DELETE=1`` restores Harbor's default."""
    return [] if os.environ.get("REPOFORGE_HARBOR_DELETE") == "1" else ["--no-delete"]


def _harbor(task_dir: Path, agent: str, jobs_dir: Path, job_name: str, timeout: float) -> tuple[int, str]:
    exe = shutil.which("harbor")
    if exe is None:
        raise FactoryInfrastructureError("harbor CLI not found")
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "COLUMNS": "160"}
    try:
        proc = subprocess.run(  # noqa: S603
            [exe, "run", "-p", str(task_dir), "-a", agent, "-o", str(jobs_dir), "--job-name", job_name, "-y", "-q",
             *keep_environment()],
            capture_output=True, env=env, timeout=timeout, check=False,
        )
    except subprocess.TimeoutExpired:
        return -1, "harbor run timed out"
    return proc.returncode, (proc.stdout + proc.stderr).decode("utf-8", "replace")


def _reason(label: str) -> str:
    return ("harbor_oracle_fail" if label.startswith("oracle") else "harbor_nop_pass" if label == "nop"
            else "wrong_patch_pass")


def run_once(task_dir: Path, label: str, agent: str, patch: str, attempt: int, jobs_dir: Path,
             timeout: float) -> RunRecord:
    rec = RunRecord(label=label, agent=agent, patch=patch, attempt=attempt)
    job_name = f"{label}-a{attempt}-{uuid.uuid4().hex[:6]}"
    t0 = time.monotonic()
    rec.harbor_exit, console = _harbor(task_dir, agent, jobs_dir, job_name, timeout)
    capture.record("harbor.job", job=job_name, jobs_dir=str(jobs_dir), exit=rec.harbor_exit)
    rec.wall_seconds = round(time.monotonic() - t0, 1)
    job = jobs_dir / job_name
    job.mkdir(parents=True, exist_ok=True)
    (job / "harbor-console.txt").write_text(console, encoding="utf-8")
    for line in console.splitlines():
        if line.strip().startswith("Total runtime:"):
            rec.harbor_runtime = line.split(":", 1)[1].strip()
    trials = [p for p in job.iterdir() if p.is_dir() and (p / "result.json").is_file()]
    if rec.harbor_exit != 0 or len(trials) != 1:
        rec.infrastructure = f"harbor exit {rec.harbor_exit}, {len(trials)} trial(s): {console.strip()[-300:]}"
        return rec
    trial = trials[0]
    rec.trial_dir = trial.as_posix()
    result = json.loads((trial / "result.json").read_text(encoding="utf-8"))
    rec.trial_seconds = _seconds(result)
    rec.verifier_seconds = _seconds(result.get("verifier"))
    if result.get("exception_info"):
        rec.infrastructure = f"harbor trial exception: {str(result['exception_info'])[:300]}"
        return rec
    v = trial / "verifier"
    if not (v / "reward.json").is_file():
        rec.infrastructure = "no reward.json written"
        return rec
    rec.reward = json.loads((v / "reward.json").read_text(encoding="utf-8"))
    summary = v / "score-summary.json"
    if summary.is_file():
        rec.problems = list(json.loads(summary.read_text(encoding="utf-8")).get("problems", []))
    try:
        rec.feature = _feature_outcomes(v / "feature-junit.xml")
        reg = parse_junit((v / "regression-junit.xml").read_bytes())
        rec.regression_passed = sorted(t.identity for t in reg.tests if t.outcome is TestOutcome.PASSED)
    except (OSError, InvalidResultError) as exc:
        rec.problems.append(f"unreadable report: {exc}")
    return rec


def _check(rec: RunRecord, expected_features: list[str], expect_failing: tuple[str, ...] = (),
           guards: frozenset[str] = frozenset(), fail_to_pass: int = 0) -> None:
    """``fail_to_pass``: the repository tests a bugfix task's injected bug breaks (0 for every other task type)."""
    reward = rec.reward.get("reward")
    feats = rec.feature
    if rec.label.startswith("oracle"):
        if reward != 1:
            rec.checks.append(f"reward {reward}, expected 1")
        bad = [n for n in expected_features if n not in guards and (feats.get(n) or [None])[0] != "PASSED"]
        if bad:
            rec.checks.append(f"behaviour tests not passing: {bad[:10]}")
        bad_guards = [n for n in expected_features if n in guards and (feats.get(n) or [None])[0] != "PASSED"]
        if bad_guards:
            rec.checks.append(f"guard tests not passing: {bad_guards[:10]}")
        if rec.reward.get("regression_failed", 1) != 0:
            rec.checks.append(f"regression lost {rec.reward.get('regression_failed')} baseline test(s)")
        if rec.problems:
            rec.checks.append(f"scorer problems: {rec.problems}")
    elif rec.label == "nop":
        if reward != 0:
            rec.checks.append(f"reward {reward}, expected 0")
        behaviour = [n for n in expected_features if n not in guards]
        if not behaviour:
            rec.checks.append("every feature test is a guard: nothing discriminates the change")
        passing = [n for n in behaviour if (feats.get(n) or [None])[0] == "PASSED"]
        if passing:
            rec.checks.append(f"behaviour tests pass without the change (do not discriminate): {passing[:10]}")
        broken_guards = [n for n in expected_features if n in guards and (feats.get(n) or [None])[0] != "PASSED"]
        if broken_guards:
            rec.checks.append(f"guard tests not passing without the change: {broken_guards[:10]}")
        odd = {n: f[1] for n, f in feats.items() if f[0] != "PASSED" and f[1] not in BEHAVIOURAL}
        if odd:
            rec.checks.append(f"feature failures not MISSING_API/ASSERTION (broken test or crash): {dict(list(odd.items())[:5])}")
        if rec.reward.get("regression_failed", 1) != fail_to_pass:
            rec.checks.append(f"baseline not clean in the same run: {rec.reward.get('regression_failed')} lost"
                              + (f", {fail_to_pass} expected from the injected bug" if fail_to_pass else ""))
        if rec.problems:
            rec.checks.append(f"scorer problems (0 may not be a test failure): {rec.problems}")
    else:  # wrong patch
        if reward is None or reward >= 1:
            rec.checks.append(f"reward {reward}, expected below 1 (wrong patch accepted)")
        for name in expect_failing:
            got = feats.get(name)
            if got is None:
                rec.checks.append(f"expected-failing test {name} missing from report")
            elif got[0] not in ("FAILED", "ERROR") or got[1] != FailureClass.ASSERTION.value:
                rec.checks.append(f"{name}: expected ASSERTION failure, got {got}")


def _copy_with_patch(package: Path, tmp_root: Path, suffix: str, patch: bytes) -> Path:
    target = tmp_root / f"{package.name}-{suffix}"
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(package, target)
    (target / "solution" / "patch.diff").write_bytes(patch)
    toml = target / "task.toml"
    text = toml.read_text(encoding="utf-8")
    old = f'name = "repoforge/{package.name}"'
    if text.count(old) != 1:
        raise PackageBuildError("cannot rename temporary task copy", package=str(package))
    toml.write_text(text.replace(old, f'name = "repoforge/{package.name}-{suffix}"'), encoding="utf-8", newline="\n")
    return target


def _archive_job(trial_dir: str | None, dest: Path) -> None:
    """Keep the job's evidence without the /app artifact copy (large, mostly .git)."""
    if not trial_dir:
        return
    job = Path(trial_dir).parent
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(dest / f"{job.name}.tar.gz", "w:gz") as tar:
        tar.add(job, arcname=job.name, filter=lambda ti: None if "/artifacts/app" in ti.name else ti)


def _contract_dir(recorded: str, package: Path) -> Path:
    """The build record's contract folder: absolute as recorded, or (since the release) relative to the folder the
    build ran in, found from the working folder or from any folder above the package."""
    p = Path(recorded)
    if p.is_absolute():
        return p
    for base in (Path.cwd(), *package.parents):
        if (base / p / "contract.toml").is_file():
            return base / p
    return p


def _plan(wrong_patches: Any, package: Path, quick: bool) -> list[tuple[str, str, Path, str, tuple[str, ...]]]:
    """The Harbor runs, in order: oracle, nop, then (full only) each wrong solution and an oracle repeat."""
    plan: list[tuple[str, str, Path, str, tuple[str, ...]]] = [("oracle", "oracle", package, "reference", ()),
                                                               ("nop", "nop", package, "none", ())]
    if not quick:
        for w in wrong_patches:
            plan.append((f"wrong-{w.id}", "oracle", Path(), w.id, w.expect_failing))
        plan.append(("oracle-repeat", "oracle", package, "reference", ()))
    return plan


def validate_package(package: Path, evidence_root: Path, data_dir: Path, *, timeout: float = 3600,
                     quick: bool = False) -> dict[str, Any]:
    """Harbor's runs for one package. ``quick`` runs one official nop and one official oracle run only and says so:
    its verdict is ``QUICK_OK`` (never ``ACCEPTED``); the wrong solutions and the oracle repeat are the full mode's."""
    package = package.resolve()
    record_path = package / BUILD_RECORD
    if not record_path.is_file():
        raise PackageBuildError("package has no build record; build it with `repoforge task build`", package=str(package))
    build = json.loads(record_path.read_text(encoding="utf-8"))
    loaded = load_contract(_contract_dir(build["contract_dir"], package))
    if loaded.contract_sha256 != build["contract_sha256"]:
        raise PackageBuildError("contract changed since the package was built; rebuild first",
                                built=build["contract_sha256"], now=loaded.contract_sha256)
    expected = read_id_list(package / "tests" / "feature_tests.txt")
    guards = frozenset(build["calibration"].get("baseline_feature_passing", []))
    fail_to_pass = len(build["calibration"].get("fail_to_pass", []))

    vid = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:6]
    out = evidence_root / package.name / vid
    jobs = data_dir / "jobs" / package.name / vid
    tmp_root = data_dir / "tmp-tasks" / vid
    out.mkdir(parents=True, exist_ok=True)

    plan = _plan(loaded.contract.wrong_patches, package, quick)

    runs: list[RunRecord] = []
    started = time.monotonic()
    try:
        for label, agent, task_dir, patch, expect_failing in plan:
            if label.startswith("wrong-"):
                wp = next(w for w in loaded.contract.wrong_patches if w.id == patch)
                task_dir = _copy_with_patch(package, tmp_root, patch[:24], loaded.read(wp.path))
            for attempt in (1, 2):
                sec = capture.Section("harbor-run", f"{label} (attempt {attempt})", agent=agent, patch=patch,
                                      task_dir=str(task_dir), expect_failing=list(expect_failing))
                rec = run_once(task_dir, label, agent, patch, attempt, jobs, timeout)
                if rec.infrastructure is None:
                    _check(rec, expected, expect_failing, guards, fail_to_pass)
                    capture.tests({k: v[0] for k, v in rec.feature.items()}, source="feature-junit.xml")
                    capture.tests({k: "PASSED" for k in rec.regression_passed}, source="regression-junit.xml "
                                  "(passed tests)")
                sec.node.output("run", asdict(rec))
                sec.close("error" if rec.infrastructure else ("fail" if rec.checks else "pass"),
                          "harbor_infrastructure" if rec.infrastructure else (_reason(label) if rec.checks else None),
                          rec.infrastructure or ("; ".join(rec.checks) or None), reward=rec.reward.get("reward"),
                          trial_dir=rec.trial_dir, wall_seconds=rec.wall_seconds)
                if rec.infrastructure is None:
                    break
            _archive_job(rec.trial_dir, out / "runs")
            runs.append(rec)
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)

    first = next((r for r in runs if r.label == "oracle"), None)
    repeat = next((r for r in runs if r.label == "oracle-repeat"), None)
    if first and repeat and first.infrastructure is None and repeat.infrastructure is None:
        same = ({k: v[0] for k, v in first.feature.items()} == {k: v[0] for k, v in repeat.feature.items()}
                and first.regression_passed == repeat.regression_passed and first.reward == repeat.reward)
        if not same:
            repeat.checks.append("not repeatable: per-test outcomes or reward differ from the first oracle run")

    infra = [r for r in runs if r.infrastructure]
    failed = [r for r in runs if r.checks]
    verdict = "UNVERIFIED" if infra else ("REJECTED" if failed else ("QUICK_OK" if quick else "ACCEPTED"))
    report = {
        "package": package.name,
        "validation_id": vid,
        "verdict": verdict,
        "validation": "quick" if quick else "full",
        "reasons": [f"{r.label}: {c}" for r in failed for c in r.checks]
                   + [f"{r.label}: infrastructure: {r.infrastructure}" for r in infra],
        "contract_sha256": loaded.contract_sha256,
        "build_id": build["build_id"],
        "task_type": loaded.contract.task.type,
        "guard_note": loaded.contract.task.guard_note,
        "public_prior_attempt": loaded.contract.task.public_prior_attempt.model_dump(mode="json"),
        "wrong_patches": {f"wrong-{w.id}": {"label": w.label, "breaks": w.breaks} for w in loaded.contract.wrong_patches},
        "expected_feature_tests": len(expected),
        "behaviour_feature_tests": sorted(n for n in expected if n not in guards),
        "guard_feature_tests": sorted(guards),
        "total_wall_seconds": round(time.monotonic() - started, 1),
        "runs": [{**{k: v for k, v in asdict(r).items() if k not in ("feature", "regression_passed")},
                  "trial_dir": portable_path(Path(r.trial_dir)) if r.trial_dir else None,
                  "feature_not_passed": sorted(n for n, f in r.feature.items() if f[0] != "PASSED"),
                  **split_counts(r.feature, expected, guards),
                  "regression_passed_count": len(r.regression_passed)} for r in runs],
    }
    (out / "validation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (out / "summary.md").write_text(summary_markdown(report), encoding="utf-8")
    report["evidence_dir"] = out.as_posix()
    return report


def summary_markdown(report: dict[str, Any]) -> str:
    lines = [f"# Validation of `{report['package']}`: **{report['verdict']}**", "",
             *(["**Quick validation: one official nop and one official oracle run only. The wrong solutions were run "
                "with local pytest, not by Harbor. This is not the full matrix.**", ""]
               if report.get("validation") == "quick" else []),
             f"Validation id `{report['validation_id']}`, build `{report['build_id']}`, "
             f"contract `{report['contract_sha256'][:16]}`, total {report['total_wall_seconds']} s.", "",
             "| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |",
             "|---|---|---|---|---|---|---|---|"]
    for r in report["runs"]:
        rw = r["reward"]
        checks = "ok" if not r["checks"] and not r["infrastructure"] else "; ".join(
            r["checks"] or [f"infrastructure: {r['infrastructure']}"])
        lines.append(
            f"| {r['label']} | {r['agent']} / {r['patch']} | {rw.get('reward', '-')} | "
            f"{describe_split(r) if 'behaviour_total' in r else '-'} | "
            f"{rw.get('regression_passed', '-')} / {rw.get('regression_failed', '-')} | "
            f"{r['harbor_runtime'] or '-'} | {r['verifier_seconds'] if r['verifier_seconds'] is not None else '-'} s | {checks} |")
    n_guard = len(report.get("guard_feature_tests", []))
    n_beh = len(report.get("behaviour_feature_tests", []))
    lines += ["", f"Feature tests: {n_beh} behaviour (must fail without the change), {n_guard} guard "
                  f"(must pass with and without it)."]
    if n_guard:
        lines.append(f"Guards protect: {report.get('guard_note') or '(not stated)'}")
    wrong = report.get("wrong_patches") or {}
    if wrong:
        lines += ["", "## Wrong patches", *[f"- `{k}` ({v['label']}): {v['breaks']}" for k, v in wrong.items()]]
    if report["reasons"]:
        lines += ["", "## Reasons", *[f"- {x}" for x in report["reasons"]]]
    return "\n".join(lines) + "\n"
