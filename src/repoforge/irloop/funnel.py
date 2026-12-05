"""Stage 3: the funnel. Code decides, step by step, and records where each proposal stops and why.

Steps: valid -> grounded -> novel -> distinct -> certified -> code -> distinct_code -> built. ``static`` runs the
first five (no model, no Docker), ``code`` the ladder (binding -> search -> advisor -> writer; no human rung),
``build`` the Docker steps. One JSON record per candidate; a finished step is never run again.
"""

from __future__ import annotations

import importlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import yaml

from repoforge.irloop import brief as BR
from repoforge.irloop import common as K

STEPS = ("valid", "grounded", "novel", "distinct", "certified", "code", "distinct_code", "built")
SITE_T = 0.5      # the strict code-site gate
STRUCT_T = 0.5    # IR-structure similarity at or above this is a duplicate (IL-D5, fixed before any proposal)


def base(repo: str, source: str) -> Path:
    return K.RESEARCH / "funnel" / repo / source


def record_path(repo: str, source: str, pid: str) -> Path:
    return base(repo, source) / "records" / f"{pid}.json"


def load_record(repo: str, source: str, pid: str) -> dict[str, Any] | None:
    p = record_path(repo, source, pid)
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None


def save(repo: str, source: str, rec: dict[str, Any]) -> None:
    K.write(record_path(repo, source, rec["pid"]), K.dumps(rec))


def step(rec: dict[str, Any], name: str, ok: bool, reason: str | None = None, **detail: Any) -> bool:
    rec["steps"][name] = {"ok": ok, "reason": reason, **detail}
    if not ok and rec.get("stopped_at") is None:
        rec["stopped_at"], rec["stop_reason"] = name, reason
    return ok


def spec_text(spec: dict[str, Any], rec: dict[str, Any]) -> str:
    head = (f"# Research candidate {rec['pid']} ({rec['source']}); counted = false. Do not edit: "
            "regenerate from the decision log.\n")
    return head + yaml.safe_dump(spec, sort_keys=False, allow_unicode=True, width=110, default_flow_style=None)


class Env:
    """What the static steps compare against: the repository at the pin and the counted tasks."""

    def __init__(self, repo: str) -> None:
        from repoforge.ir.validation import load_feature

        self.conf = K.repo_conf(repo)
        self.repo = repo
        self.checkout = K.ROOT / self.conf["checkout"]
        counted, _, _ = BR.spec_paths(self.conf)
        self.counted = {n: load_feature(p) for n, p in counted}
        self.gap_ids = {g["gap_id"] for g in BR.gap_list(self.conf)}
        self.evidence = {g["gap_id"]: g["evidence"] for g in BR.gap_list(self.conf)}
        self._ctx: Any = None
        self._task_words: set[str] | None = None
        self._sites: dict[str, set[str]] | None = None

    @property
    def ctx(self) -> Any:
        from repoforge.specgen import filters as F

        if self._ctx is None:
            self._ctx = F.Context()
        return self._ctx

    def task_words(self) -> set[str]:
        if self._task_words is None:
            words: set[str] = set()
            for p in (K.ROOT / "tasks").rglob("*"):
                if p.is_file() and p.name in ("instruction.md", "task.toml"):
                    words.update(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", p.read_text(encoding="utf-8", errors="replace")))
            self._task_words = words
        return self._task_words

    def counted_sites(self) -> dict[str, set[str]]:
        """The functions each counted task's reference touches (packaging.variation.measure)."""
        if self._sites is None:
            from repoforge.packaging.variation import measure

            cache = K.ROOT / ".repoforge" / f"irloop-counted-sites-{self.repo}.json"
            if cache.is_file():
                self._sites = {k: set(v) for k, v in json.loads(cache.read_text(encoding="utf-8")).items()}
            else:
                dirs = [K.ROOT / r["contract"] for r in K.read_json("tasks/set.json") if r.get("counted")]
                self._sites = {m.name: set(m.functions) for m in measure(dirs, self.checkout)}
                K.write(cache, K.dumps({k: sorted(v) for k, v in self._sites.items()}))
        return self._sites


# --- the static steps ----------------------------------------------------------------------------------------------


def check_valid(env: Env, rec: dict[str, Any], spec: dict[str, Any]) -> Any:
    from repoforge.ir.interpreter import Interpreter, Unsupported
    from repoforge.ir.models import Feature
    from repoforge.ir.validation import problems
    from repoforge.specgen import filters as F
    from repoforge.stepper.flows.spec_compiled import load_pipeline

    try:
        f = Feature.model_validate(spec)
    except Exception as exc:  # noqa: BLE001
        step(rec, "valid", False, "schema_invalid", error=str(exc)[:600])
        return None
    pr = problems(f)
    if pr:
        step(rec, "valid", False, "graph_problem", problems=pr[:6])
        return None
    try:
        renders = bool(env.conf.get("renders_tests"))  # repos.json: the test renderer and the lint apply
        lint = env.ctx.lint(f) if renders else []
        if lint:
            step(rec, "valid", False, "lint", findings=lint[:5])
            return None
        invs = F._inputs(f)
        it = Interpreter(f)
        unsupported = 0
        for inv in invs:
            try:
                it.run(inv)
            except Unsupported:
                unsupported += 1
        if unsupported or not invs:
            step(rec, "valid", False, "interpreter_partial", inputs=len(invs), unsupported=unsupported)
            return None
        if renders:
            compile(render_tests(load_pipeline(), f), "test_feature.py", "exec")
    except Exception as exc:  # noqa: BLE001
        step(rec, "valid", False, "interpreter_or_renderer_error", error=f"{type(exc).__name__}: {exc}"[:400])
        return None
    step(rec, "valid", True, inputs=len(invs))
    return f


def render_tests(pipe: Any, f: Any) -> str:
    from repoforge.synth.cases import derive_cases, differential_rows

    return pipe.render_module(f, derive_cases(f), differential_rows(f))


def pin_run(env: Env, tests: str, timeout: int = 600) -> dict[str, Any]:
    """The derived tests on the unmodified package at the pin (local pytest on a copy; no Docker)."""
    from repoforge.synth.compile import src_root

    work = Path(tempfile.mkdtemp(prefix="irloop-pin-"))
    try:
        shutil.copytree(src_root(env.checkout), work / "src",
                        ignore=shutil.ignore_patterns(".git", "tests", "docs", "examples", "__pycache__"))
        shutil.copy(env.checkout / "pyproject.toml", work / "pyproject.toml")
        (work / "test_feature.py").write_text(tests, encoding="utf-8", newline="\n")
        keep = {k: v for k, v in os.environ.items() if not k.startswith(("OLLAMA", "REPOFORGE"))}
        keep.update(PYTHONPATH=str(work / "src"), PYTHONDONTWRITEBYTECODE="1")
        subprocess.run([sys.executable, "-m", "pytest", "-c", str(work / "pyproject.toml"), "--rootdir", str(work),
                        "-p", "no:cacheprovider", "-q", f"--junitxml={work / 'junit.xml'}",
                        str(work / "test_feature.py")], capture_output=True, timeout=timeout, env=keep, cwd=work)
        passed, failed = [], []
        junit = work / "junit.xml"
        if junit.is_file():
            for tc in ET.parse(junit).getroot().iter("testcase"):
                bad = any(c.tag in ("failure", "error") for c in tc)
                (failed if bad else passed).append(tc.get("name") or "")
        feature = [n for n in passed + failed if "guard" not in n]
        return {"tests": len(passed) + len(failed), "feature_tests": len(feature),
                "feature_failing": sum(1 for n in failed if "guard" not in n),
                "feature_passing": sorted(n for n in passed if "guard" not in n)[:8],
                "guards_failing": sorted(n for n in failed if "guard" in n)[:8]}
    finally:
        shutil.rmtree(work, ignore_errors=True)


def check_novel(env: Env, rec: dict[str, Any], f: Any, tests: str) -> bool:
    names = [a.name for a in f.api]
    if not names:
        return step(rec, "novel", False, "no_new_api")
    old = [n for n in names if not env.ctx.novel(n) or n in env.task_words()]
    if old:
        return step(rec, "novel", False, "name_exists", names=old)
    r = pin_run(env, tests)
    share = r["feature_failing"] / r["feature_tests"] if r["feature_tests"] else 0.0
    if not r["feature_tests"] or share < FAIL_SHARE:
        return step(rec, "novel", False, "feature_tests_pass_at_pin", pin=r, failing_share=round(share, 3))
    return step(rec, "novel", True, pin=r, failing_share=round(share, 3), names=names)


FAIL_SHARE = 0.59  # the lowest share among the counted tasks (0.597); IL-D4, evidence/03-calibration.json


def struct_sim(a: Any, b: Any) -> float:
    from repoforge.specgen import similarity as SIM

    return SIM.score(0.0, a, b).s_struct or 0.0


def check_distinct(env: Env, rec: dict[str, Any], f: Any, others: dict[str, Any]) -> bool:
    from repoforge.specgen import filters as F

    vs_counted = max(((struct_sim(f, g), n) for n, g in env.counted.items()), default=(0.0, ""))
    vs_others = max(((struct_sim(f, g), n) for n, g in others.items()), default=(0.0, ""))
    detail: dict[str, Any] = {"struct_counted": [round(vs_counted[0], 3), vs_counted[1]],
                              "struct_proposals": [round(vs_others[0], 3), vs_others[1]],
                              "ir_distance_to_counted": round(1 - sum(struct_sim(f, g) for g in env.counted.values())
                                                              / max(1, len(env.counted)), 3)}
    if vs_counted[0] >= STRUCT_T:
        return step(rec, "distinct", False, "structure_of_counted_task", **detail)
    if vs_others[0] >= STRUCT_T:
        return step(rec, "distinct", False, "structure_of_earlier_proposal", **detail)
    try:
        opts = F.site_options(env.ctx, f)
    except Exception as exc:  # noqa: BLE001  (no prediction: the gate on the real reference decides later)
        return step(rec, "distinct", True, **detail, sites={"not_predicted": f"{type(exc).__name__}: {exc}"[:200]})
    if not any(opts.values()):
        return step(rec, "distinct", True, **detail, sites={"not_predicted": "no creatable code kind"})
    worst = max((max(((F.jaccard(ss, s), n) for n, s in env.counted_sites().items()), default=(0.0, "")), sorted(ss))
                for ss in F.site_sets(opts))
    detail["sites"] = {"options": opts, "similarity": round(worst[0][0], 3), "nearest": worst[0][1]}
    if worst[0][0] >= SITE_T:
        return step(rec, "distinct", False, "code_sites_of_counted_task", **detail)
    return step(rec, "distinct", True, **detail)


def check_certified(rec: dict[str, Any], f: Any, spec_path: Path, tests: str, out: Path) -> bool:
    from repoforge.lean import certify as C

    r = C.certify_into(f.id, spec_path, tests, [], {}, out)
    keep = {k: r.get(k) for k in ("status", "certificates", "checked", "failed", "unmodelled", "why", "error")}
    if r["status"] != "certified":
        why = {"uncertified": "outside_lean_model", "partial": "partly_certified", "error": "lean_error"}[r["status"]]
        return step(rec, "certified", False, why, lean=keep)
    return step(rec, "certified", True, lean=keep)


def static(repo: str, source: str, candidates: list[dict[str, Any]], gate_grounded: bool = True,
           minutes: float = 9.0) -> list[dict[str, Any]]:
    """``candidates``: {pid, spec | None, gap_ids, kind, note}, in order. Returns every record."""
    from repoforge.ir.models import Feature
    from repoforge.stepper.flows.spec_compiled import load_pipeline

    env = Env(repo)
    pipe = load_pipeline()
    t0 = time.monotonic()
    out: list[dict[str, Any]] = []
    passed: dict[str, Any] = {}   # candidates that passed 'distinct': later ones are compared with them
    seen_ids: set[str] = set()
    for c in candidates:
        rec = load_record(repo, source, c["pid"])
        if rec is not None:
            out.append(rec)
            if rec["steps"].get("distinct", {}).get("ok"):
                passed[c["pid"]] = Feature.model_validate(yaml.safe_load(
                    (K.ROOT / rec["spec"]).read_text(encoding="utf-8")))
            if rec.get("spec_id"):
                seen_ids.add(rec["spec_id"])
            continue
        if time.monotonic() - t0 > minutes * 60:
            print("time budget of this call used; run again", flush=True)
            break
        rec = {"pid": c["pid"], "source": source, "repo": repo, "kind": c.get("kind", "spec"), "steps": {},
               "stopped_at": None, "stop_reason": None, "gap_ids": c.get("gap_ids") or [], "note": c.get("note") or {}}
        real = [g for g in rec["gap_ids"] if g in env.gap_ids]
        rec["real_gap_ids"] = real
        rec["peer_evidence"] = sorted({e for g in real for e in env.evidence[g]})
        if rec["kind"] != "spec":
            step(rec, "valid", False, "needs_new_op" if rec["kind"] == "needs_new_op" else "schema_invalid_envelope")
        else:
            d = base(repo, source) / "specs"
            path = d / f"{c['pid']}.ir.yaml"
            K.write(path, spec_text(c["spec"], rec))
            rec["spec"] = path.relative_to(K.ROOT).as_posix()
            rec["spec_id"] = c["spec"].get("id")
            f = check_valid(env, rec, c["spec"])
            if f is not None and f.id in seen_ids:
                step(rec, "valid", False, "duplicate_feature_id")
                f = None
            if f is not None:
                seen_ids.add(f.id)
                fam, n = BR.cell_of(f)
                rec["cell"] = {"family": fam, "interacting": n}
                ok = step(rec, "grounded", bool(real), None if real else "no_real_gap_id")
                if ok and not env.conf.get("renders_tests"):
                    # no automatic test surface or code placement: the adapter's surfaces are written by hand
                    step(rec, "novel", False, "no_test_surface_for_new_specs_in_this_adapter")
                elif ok or not gate_grounded:
                    tests = render_tests(pipe, f)
                    work = base(repo, source) / "work" / c["pid"]
                    K.write(work / "test_feature.py", tests)
                    if check_novel(env, rec, f, tests) and check_distinct(env, rec, f, passed):
                        passed[c["pid"]] = f
                        check_certified(rec, f, path, tests, work / "lean")
                if not gate_grounded and not real:  # recorded, not a stop, for sources that cite no evidence
                    rec["steps"]["grounded"]["gating"] = False
                    if rec["stopped_at"] == "grounded":
                        rec["stopped_at"] = rec["stop_reason"] = None
                        for name in STEPS:
                            s = rec["steps"].get(name)
                            if name != "grounded" and s and not s["ok"]:
                                rec["stopped_at"], rec["stop_reason"] = name, s["reason"]
                                break
        save(repo, source, rec)
        out.append(rec)
        print(c["pid"], "->", rec["stopped_at"] or "certified", rec["stop_reason"] or "", flush=True)
    return out


def llm_candidates(repo: str, pass_name: str = "") -> list[dict[str, Any]]:
    from repoforge.irloop import propose

    conf = K.repo_conf(repo)
    folder = f"{repo}-{pass_name}" if pass_name else repo
    rows = json.loads((K.RESEARCH / "propose" / folder / "proposals.json").read_text(encoding="utf-8"))
    out = []
    for r in rows:
        item = r["item"]
        if r["schema_problem"] or (item.get("kind") == "spec" and not isinstance(item.get("spec"), dict)):
            out.append({"pid": r["pid"], "kind": "invalid", "note": {"schema_problem": r["schema_problem"]}})
            continue
        note = {k: item.get(k) for k in ("title", "scenario", "capability_id", "target_cell", "why_not_variant",
                                          "new_op")}
        out.append({"pid": r["pid"], "kind": item["kind"], "gap_ids": item.get("gap_ids"), "note": note,
                    "spec": propose.full_spec(conf, item["spec"]) if item["kind"] == "spec" else None})
    return out


def survivors(repo: str, source: str, after: str) -> list[dict[str, Any]]:
    out = []
    for p in sorted((base(repo, source) / "records").glob("*.json")):
        rec = json.loads(p.read_text(encoding="utf-8"))
        if rec["steps"].get(after, {}).get("ok") and rec.get("stopped_at") is None:
            out.append(rec)
    return out
