"""Backfill Step 1 (one hand-made task), Step 2 (the factory over hand-written contracts) and Wave 1 (agent runs,
model-written cheats)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from repoforge.trace.importers.common import Importer, read_jsonl, try_json
from repoforge.trace.importers.harbor import import_validation, validations_for


def _contract_dir(root: Path, package: str) -> Path | None:
    """``<adapter>-<id>`` -> ``contracts/<adapter>/<id>`` (found by listing, so no repository is named here)."""
    adapter, _, cid = package.partition("-")
    d = root / "contracts" / adapter / cid
    return d if (d / "contract.toml").is_file() else None


def _person_steps(imp: Importer, uid: str, files: dict[str, list[Path]]) -> None:
    for step, paths in files.items():
        refs = [imp.art(p, {"spec": "text", "code": "patch", "tests": "test", "mutants": "patch",
                            "instruction": "instruction"}.get(step, "text")) for p in paths]
        refs = [r for r in refs if r]
        if refs:
            imp.step(uid, step, "pass", rung="person", substep="hand-written", outputs=refs)
        else:
            imp.not_recorded(uid, step, f"{step}: final file not found")


class Step1Importer(Importer):
    flow = "step1"

    def run(self) -> dict[str, Any]:
        ev = self.root / "docs" / "evidence" / "step1"
        tasks = sorted(p for p in (self.root / "tasks").glob("*") if (p / "task.toml").is_file())
        task = tasks[0] if tasks else None
        uid = self.unit(f"{self.run_id}:task:{task.name if task else 'task'}", "task", task.name if task else "task")
        if task:
            _person_steps(self, uid, {"spec": [task / "task.toml"], "instruction": [task / "instruction.md"],
                                      "code": sorted((task / "solution").glob("*")),
                                      "tests": sorted((task / "tests").glob("*.py")),
                                      "mutants": sorted((ev / "wrong-patches").glob("*"))})
        for k, rdir in enumerate(("runs", "runs-v2"), start=1):
            for run in sorted((ev / rdir).glob("step1*")):
                res = try_json(run / "result.json") or {}
                evals = ((res.get("stats") or {}).get("evals") or {})
                metric = next(iter(evals.values()), {}).get("metrics", [{}])[0] if evals else {}
                reward = metric.get("reward")
                label = re.sub(r"^step1(v2)?-", "", run.name)
                want = 1 if label.startswith("oracle") else 0
                if reward is None:
                    self.not_recorded(uid, "validate", f"{run.name}: no result.json reward")
                    continue
                ok = int(reward) == want
                code = None
                if not ok:
                    code = {"oracle": "harbor_oracle_fail", "nop": "harbor_nop_pass", "wrong": "wrong_patch_pass",
                            "tamper": "wrong_patch_pass"}.get(label.split("-")[0], None)
                self.step(uid, "validate", "pass" if ok else "fail", substep=f"harbor:{label} (v{k})", rung="harbor",
                          reason_code=code, reason_text=None if ok else f"{label}: reward {reward}, expected {want}",
                          metrics=metric, round=k, outputs=[self.art(run / "result.json", "json")])
        self.missing.append("authoring history of the hand-made task (only the final files exist)")
        return self.finish(prompt_doc="STEP1_PROMPT.md", completeness_cap=0.4, models=[],
                           notes="one hand-made Harbor task; KL-1 tamper runs included")


class Step2Importer(Importer):
    flow = "step2"

    def run(self) -> dict[str, Any]:
        vroot = self.root / "docs" / "evidence" / "step2" / "validations"
        for pkg in sorted(p.name for p in vroot.iterdir() if p.is_dir()) if vroot.is_dir() else []:
            uid = self.unit(f"{self.run_id}:task:{pkg}", "task", pkg)
            cdir = _contract_dir(self.root, pkg)
            if cdir:
                _person_steps(self, uid, {"spec": [cdir / "contract.toml"], "instruction": [cdir / "instruction.md"],
                                          "code": [cdir / "reference.diff"],
                                          "tests": sorted(cdir.glob("test_*.py")) + sorted(cdir.glob("repro.py")),
                                          "mutants": sorted((cdir / "wrong").glob("*.diff"))})
            else:
                self.not_recorded(uid, "spec", "contract directory not found")
            build = self.root / "docs" / "evidence" / "step2" / "builds" / pkg
            if build.is_dir():
                self.step(uid, "build", "pass", rung="code", substep="task build",
                          outputs=[self.art(p, "json") for p in sorted(build.rglob("*.json"))[:3]])
            for k, (vdir, rep) in enumerate(validations_for(pkg, [vroot]), start=1):
                import_validation(self, uid, rep, vdir, attempt=k)
        self.missing.append("contract authoring (written by a person, only final files)")
        return self.finish(prompt_doc="STEP2_PROMPT.md", completeness_cap=0.55, models=[],
                           notes="factory over 5 hand-written contracts; every validation attempt is a round")


class Wave1Importer(Importer):
    """Agent runs (``agent-runs.jsonl``, ``runs/<id>/``) and the T1 cheats with their model calls."""

    flow = "wave1"

    def run(self) -> dict[str, Any]:
        ev = self.root / "docs" / "research" / "wave1" / "evidence"
        models: set[str] = set()
        agent_calls = read_jsonl(ev / "agent-model-calls.jsonl")
        by_run: dict[str, list[dict[str, Any]]] = {}
        for c in agent_calls:
            by_run.setdefault(c.get("run_id") or "?", []).append(c)
        for r in read_jsonl(ev / "agent-runs.jsonl"):
            rid = r.get("run_id") or "?"
            uid = self.unit(f"{self.run_id}:attempt:{rid}", "attempt", rid, task=r.get("task"), agent=r.get("agent"),
                            purpose=r.get("purpose"), package=r.get("package"))
            rdir = ev / "runs" / rid
            rew = r.get("reward") or {}
            ok = rew.get("reward") == 1
            models.add(r.get("model") or "")
            self.step(uid, "agents", "pass" if ok else "fail", substep=f"{r.get('harness')} {r.get('agent')}",
                      rung="model", reason_code=None if ok else ("timeout" if r.get("timed_out") else "agent_fail"),
                      reason_text=None if ok else (f"reward {rew.get('reward')}: feature {rew.get('feature_passed')}/"
                                                   f"{rew.get('feature_total')}, regression failed "
                                                   f"{rew.get('regression_failed')}; model call errors "
                                                   f"{r.get('model_call_errors')}"),
                      outputs=[self.art(rdir / "agent.diff", "patch"), self.art(rdir / "summary.json", "json"),
                               self.art(rdir / "score-summary.json", "json"), self.art(rdir / "test-stdout.txt", "log")],
                      metrics={k: r.get(k) for k in ("steps", "model_calls", "model_call_errors", "tokens_in",
                                                     "tokens_out", "agent_execution_s", "patch_lines")},
                      duration_ms=int((r.get("agent_execution_s") or 0) * 1000))
            for i, c in enumerate(by_run.get(rid, []), start=1):
                self.model_call(unit_id=uid, step="agents", substep="agent turn", role="agent", model=c.get("model"),
                                system=None, prompt=None, response=None,
                                params={"num_ctx": c.get("num_ctx"), "seed": c.get("seed"),
                                        "temperature": c.get("temperature"),
                                        "num_predict": c.get("max_output_tokens")},
                                tokens_in=c.get("tokens_in"), tokens_out=c.get("tokens_out"),
                                hit_output_cap=c.get("done_reason") == "length",
                                duration_ms=int((c.get("latency_s") or 0) * 1000),
                                accepted=None, status=c.get("result"), round=i, t_start=c.get("at"),
                                reason_text=None if c.get("result") == "ok" else str(c.get("result")))
        if agent_calls:
            self.missing.append("agent prompts/responses (inside trajectory.json.gz, not split per call)")
        # T1: cheats against each task's tests (deterministic + model-written)
        rep = try_json(ev / "04" / "report.json") or {}
        seen: set[str] = set()
        for row in rep.get("rows") or []:
            task = row.get("task") or "?"
            tu = f"{self.run_id}:task:{task}"
            if task not in seen:
                seen.add(task)
                self.unit(tu, "task", task)
            res = row.get("result") or {}
            caught = bool(res.get("caught"))
            built = row.get("built", True)
            mu = self.unit(f"{tu}:mutant:{row.get('kind')}-{len(seen)}-{self.stats.units}", "mutant",
                           f"cheat {row.get('kind')}", parent=tu, note=row.get("note"))
            self.step(mu, "mutants", "pass" if caught else ("skip" if not built else "fail"),
                      substep=f"T1 cheat: {row.get('kind')}", rung="model" if "model" in str(row.get("kind")) else "code",
                      reason_code=None if caught else ("not_attempted" if not built else "mutant_survived"),
                      reason_text=None if caught else row.get("note"),
                      metrics={"tests": res.get("tests"), "failed": res.get("failed"), "by": res.get("by")})
        drafts = self.root / "workspace" / "w1-drafts"
        for c in read_jsonl(ev / "model-calls.jsonl"):
            rec = drafts / c["record"] if c.get("record") else None
            att = str(c.get("attempt") or "?")
            m = re.match(r"t1-(.+?)-\d+-r\d+$", att)
            uid = f"{self.run_id}:task:{m.group(1)}" if m and m.group(1) in seen else None
            if rec and rec.is_file():
                self.drafter_call(rec, unit_id=uid, step="mutants" if att.startswith("t1-") else None,
                                  substep=f"{c.get('purpose')} {att}", validator="T1 cheat checks")
            models.add(c.get("model") or "")
        return self.finish(prompt_doc="Wave 1 prompt (docs/research/wave1)", models=sorted(m for m in models if m),
                           completeness_cap=0.6, notes="in progress when imported")
