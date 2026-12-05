"""Per-rule score card: a task's feature tests grouped by their ``rule(...)`` markers, plus the official reward.

The markers are read statically from ``tests/test_feature.py``: ``rule(op_id, kind, case_id)`` on spec-compiled tasks,
``rule(rule_id, kind)`` on model-led ones. The official reward: any pass-to-pass failure (a regression
test or a guard) -> 0.0; all fail-to-pass tests pass -> 1.0; else the share of fail-to-pass tests passing.
"""

from __future__ import annotations

import ast
import json
import re
import shutil
import subprocess
import tempfile
import tomllib
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
# a kind that names an edge of a limit (min-n-1, max+1, ...) or two things at once (source-pair, cross-pair, ...)
BOUNDARY = re.compile(r"(?:^|-)(?:max|min|n)(?:[+-]\d+|-n(?:[+-]\d+)?)?$|boundary")
INTERACTION = re.compile(r"pair|conflict|order|first|interaction|both|combin")


def items() -> dict[str, dict[str, Any]]:
    return {i["id"]: i for i in json.loads((ROOT / "tasks" / "set.json").read_text(encoding="utf-8"))}


def task(task_id: str) -> dict[str, Any]:
    known = items()
    if task_id not in known:
        raise ValueError(f"{task_id}: not a shipped task (see tasks/set.json)")
    return known[task_id]


def markers(test_file: Path) -> dict[str, list[tuple[str, str]]]:
    """test function name -> [(op or rule id, kind)]; every test function, tagged or not."""
    out: dict[str, list[tuple[str, str]]] = {}
    for fn in ast.parse(test_file.read_text(encoding="utf-8")).body:
        if not isinstance(fn, ast.FunctionDef) or not fn.name.startswith("test_"):
            continue
        out[fn.name] = [(d.args[0].value, d.args[1].value) for d in fn.decorator_list
                        if isinstance(d, ast.Call) and getattr(d.func, "id", "") == "rule"]
    return out


def base_name(test_id: str) -> str:
    return test_id.split("::")[-1].split("[")[0]


def junit_results(path: Path) -> dict[str, bool]:
    """junit test name (with its parameter) -> passed. Skips count as not passed."""
    out: dict[str, bool] = {}
    for case in ET.parse(path).getroot().iter("testcase"):
        ok = not any(case.find(tag) is not None for tag in ("failure", "error", "skipped"))
        out[case.get("name", "")] = out.get(case.get("name", ""), True) and ok
    return out


def fail_to_pass(it: dict[str, Any]) -> set[str]:
    path = ROOT / it["package"] / "tests" / "fail_to_pass.json"
    return {t.split("::")[-1] for t in json.loads(path.read_text(encoding="utf-8"))}


def official_reward(passed: int, total: int, guards_failed: int, regression_failed: int) -> float:
    if regression_failed or guards_failed or not total:
        return 0.0
    return 1.0 if passed == total else round(passed / total, 6)


def profile(task_id: str, results: dict[str, bool], regression_failed: int | None,
            reward: float | None = None) -> dict[str, Any]:
    it = task(task_id)
    tags = markers(ROOT / it["package"] / "tests" / "test_feature.py")
    rules: dict[str, dict[str, int]] = defaultdict(lambda: {"passed": 0, "failed": 0})
    missed_boundaries, missed_interactions, untagged_failed = set(), set(), []
    for name, ok in results.items():
        tagged = tags.get(base_name(name), [])
        if not tagged and not ok:
            untagged_failed.append(name)
        for op, kind in {*tagged}:
            rules[f"{op} / {kind}"]["passed" if ok else "failed"] += 1
            if not ok and BOUNDARY.search(kind):
                missed_boundaries.add(f"{op} / {kind}")
            if not ok and INTERACTION.search(kind):
                missed_interactions.add(f"{op} / {kind}")
    f2p = fail_to_pass(it)
    passed, total = sum(bool(results.get(n)) for n in f2p), len(f2p)
    guards = [n for n in expected_tests(it) if n not in f2p]
    guards_failed = sum(not results.get(n) for n in guards)
    if reward is None and regression_failed is not None:
        reward = official_reward(passed, total, guards_failed, regression_failed)
    return {"task": task_id, "tier": it["tier"], "feature_passed": passed, "feature_total": total,
            "guard_tests": len(guards), "guards_failed": guards_failed,
            "regression_failed": regression_failed, "official_reward": reward,
            "rules": dict(sorted(rules.items())), "missed_boundaries": sorted(missed_boundaries),
            "missed_interactions": sorted(missed_interactions), "untagged_failed": sorted(untagged_failed)}


def card(p: dict[str, Any]) -> str:
    reward = p["official_reward"]
    out = [f"Score card: {p['task']} ({p['tier']})",
           f"official reward  {reward if reward is not None else 'unknown (regression result not given)'}",
           f"fail-to-pass     {p['feature_passed']}/{p['feature_total']} passed; guards failed "
           f"{p['guards_failed']}/{p['guard_tests']}; "
           f"regression failures {p['regression_failed'] if p['regression_failed'] is not None else 'not given'}",
           "", f"{'rule / case kind':44} passed failed"]
    out += [f"{name:44} {v['passed']:>6} {v['failed']:>6}" for name, v in p["rules"].items()]
    out += ["", "missed boundaries:   " + (", ".join(p["missed_boundaries"]) or "none"),
            "missed interactions: " + (", ".join(p["missed_interactions"]) or "none")]
    if p["untagged_failed"]:
        out.append(f"failed tests with no rule marker: {len(p['untagged_failed'])}")
    return "\n".join(out)


def from_junit(task_id: str, junit: Path) -> dict[str, Any]:
    """A JUnit report; the regression result and reward are read from a score-summary.json beside it, if present."""
    summary = junit.parent / "score-summary.json"
    info = json.loads(summary.read_text(encoding="utf-8")) if summary.is_file() else {}
    return profile(task_id, junit_results(junit), info.get("regression_failed"))


def from_patch(task_id: str, patch: Path, jobs: Path | None = None) -> dict[str, Any]:
    """Run the task's own verifier on ``patch`` through Harbor (the official command, patch as the solution)."""
    from repoforge.instance.run import _remove_own_containers, wait_for_docker

    pkg = ROOT / task(task_id)["package"]
    jobs = jobs or ROOT / "repoforge-data" / "score-jobs" / task_id
    if jobs.exists():
        shutil.rmtree(jobs)
    jobs.mkdir(parents=True)
    tmp = Path(tempfile.mkdtemp(prefix="rfx-score-"))
    copy = tmp / f"research-extras-score-{task_id}"[:60]
    shutil.copytree(pkg, copy)
    (copy / "solution" / "patch.diff").write_bytes(patch.read_bytes())
    wait_for_docker()
    subprocess.run(["harbor", "run", "-p", str(copy), "-a", "oracle", "-k", "1", "-o", str(jobs), "--no-delete", "-y"],
                   capture_output=True, check=False)
    shutil.rmtree(tmp, ignore_errors=True)
    _remove_own_containers()
    junit = sorted(jobs.rglob("feature-junit.xml"))
    summary = sorted(jobs.rglob("score-summary.json"))
    reward = sorted(jobs.rglob("reward.txt"))
    if not (junit and summary and reward):
        raise RuntimeError(f"no verifier output under {jobs}: the run did not reach the tests")
    info = json.loads(summary[0].read_text(encoding="utf-8"))
    return profile(task_id, junit_results(junit[0]), info.get("regression_failed"),
                   float(reward[0].read_text().strip()))


# --- the shipped wrong solutions --------------------------------------------------------------------------------------

def wrong_patches(it: dict[str, Any]) -> list[dict[str, Any]]:
    return tomllib.loads((ROOT / it["contract"] / "contract.toml").read_text(encoding="utf-8"))["wrong_patches"]


def validation(it: dict[str, Any]) -> tuple[Path, dict[str, dict[str, Any]]]:
    """The v1.6 validation of build 1: patch id -> run record."""
    path = sorted((ROOT / it["evidence"] / "v16" / "build1").rglob("validation.json"))[-1]
    runs = json.loads(path.read_text(encoding="utf-8"))["runs"]
    return path, {r["patch"]: r for r in runs}


def all_results(it: dict[str, Any], run: dict[str, Any], expected: list[str]) -> dict[str, bool]:
    """Per test of one recorded run: the expected test names, minus the ones the record lists as not passed."""
    failed = set(run["feature_not_passed"])
    return {name: name not in failed for name in expected}


def expected_tests(it: dict[str, Any]) -> list[str]:
    return [ln.split("::")[-1] for ln in
            (ROOT / it["package"] / "tests" / "feature_tests.txt").read_text(encoding="utf-8").splitlines() if ln]


def target_rules(it: dict[str, Any], breaks: str) -> tuple[str, set[str]]:
    """(what the wrong solution says it breaks, the marker ids that count as that rule).

    Spec mutants name a node. The ids are that op (a ``<op>-<detail>`` node is reduced to its op) and, for an error
    message op, every op that raises it, because tests are tagged with the raising op. Model-led ones name R<n>."""
    m = re.match(r"Spec mutant \(([\w-]+), node ([^)]+)\)", breaks)
    if not m:
        r = re.match(r"(R\d+)\b", breaks)
        return (r.group(1), {r.group(1)}) if r else ("unnamed", set())
    node = m.group(2)
    spec = ROOT / it["contract"] / "spec.ir.yaml"
    import yaml

    ops = yaml.safe_load(spec.read_text(encoding="utf-8"))["ops"]
    ids = {o["id"] for o in ops}
    if node == "all" and "activate" in m.group(1):  # one mutant over every activation op
        return f"{m.group(1)} @ {node}", {o["id"] for o in ops if o["op"] == "activate"}
    base = node
    while base not in ids and "-" in base:
        base = base.rsplit("-", 1)[0]
    targets = {base} | {o["id"] for o in ops if o.get("on_error") == base}
    return f"{m.group(1)} @ {node}", targets


def shipped_wrong_solutions() -> list[dict[str, Any]]:
    """Per shipped wrong solution: its recorded failures and whether they fall on the rule it targets."""
    rows = []
    for tid, it in items().items():
        _, runs = validation(it)
        tags = markers(ROOT / it["package"] / "tests" / "test_feature.py")
        for w in wrong_patches(it):
            run = runs.get(w["id"])
            if run is None:
                rows.append({"task": tid, "wrong": w["id"], "missing": True})
                continue
            rule, targets = target_rules(it, w["breaks"])
            failed = run["feature_not_passed"]
            tagged = [n for n in failed if any(op != "*" for op, _ in tags.get(base_name(n), []))]
            on = [n for n in tagged if any(op in targets for op, _ in tags.get(base_name(n), []))]
            rows.append({"task": tid, "tier": it["tier"], "counted": it["counted"], "wrong": w["id"], "rule": rule,
                         "targets": sorted(targets), "has_markers": any(tags.values()),
                         "reward": run["reward"]["reward"], "failed": len(failed), "failed_tagged": len(tagged),
                         "failed_on_target": len(on)})
    return rows
