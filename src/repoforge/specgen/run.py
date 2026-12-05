"""``repoforge factory generate --repo <adapter>``: from the pinned repository to ACCEPTED tasks with no human-written
spec, code or tests.

Per attempt, every step captured:
1. the planner picks the least-covered grid cell that still has filtered shapes;
2. enumerate;
3. filter (cached per shape);
4. choose (a ranker answers typed questions; decision log);
5. write the spec, and replay it from the log;
6-11. the spec-compiled flow as a debug session: derive tests and mutants, render the instruction, certify with
   Lean, the code ladder for the reference and each wrong patch (binding -> search -> advisor), contract, build,
   then the full Harbor matrix;
12. the duplicate gate on the accepted reference's real touched functions and changed lines, against every
   existing task and every task generated earlier in the run.

It stops at ``count`` tasks that pass the gate, at ``max_attempts``, or when the model-call budget is spent.
"""

from __future__ import annotations

import importlib.util
import json
import os
import random
import shutil
import time
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from repoforge.drafting.base import EndpointError
from repoforge.specgen import choose as C
from repoforge.specgen import enumerate as E
from repoforge.specgen import filters as F

ROOT = E.ROOT
THRESHOLD = 0.5


RUNS_ROOT = ROOT / "runs" / "model" / "specgen"  # git-ignored (committed rounds: docs/research/specgen*/runs)


def _now() -> str:
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")


def _p2_d7() -> Any:
    spec = importlib.util.spec_from_file_location("sg_p2_d7", ROOT / "scripts" / "research" / "p2_d7.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


class Run:
    def __init__(self, *, count: int, seed: int, ranker: str, max_attempts: int, call_budget: int,
                 validate: bool = True, cells: str = "auto", runs_root: Path | None = None, tag: str = "") -> None:
        self.count, self.seed, self.ranker_name = count, seed, ranker
        self.max_attempts, self.call_budget, self.validate, self.cells_mode = max_attempts, call_budget, validate, cells
        self.run_id = f"{_now()}-specgen-{tag + '-' if tag else ''}{ranker}-s{seed}"
        self.dir = (runs_root or RUNS_ROOT) / self.run_id
        self.dir.mkdir(parents=True, exist_ok=True)
        self.spec_dir = ROOT / "specs" / E.PIN["adapter"] / "specgen"
        self.contract_dir = ROOT / "contracts" / E.PIN["adapter"] / "specgen"
        self.calls_log = self.dir / "model-calls.jsonl"
        self.ctx = F.Context(before_run=self.run_id)  # SG2-D18
        self.filter_cache: dict[str, F.Verdict] = {}
        self.used_shapes: set[str] = set()
        self.used_names: set[str] = set()  # keywords of tasks accepted in this run: never offered again
        self.generated_sites: dict[str, set[str]] = {}
        self.attempts: list[dict[str, Any]] = []
        self.funnel: dict[str, Any] = {"cells": 0, "enumerated": 0, "filters": {}, "chosen": 0, "replayed": 0,
                                       "certified": 0, "code_found": 0, "harbor_accepted": 0, "passed_duplicate": 0}
        self.client = None
        self.t0 = time.monotonic()

    # -- model ------------------------------------------------------------------------------------------------

    def calls_used(self) -> int:
        if not self.calls_log.is_file():
            return 0
        return sum(1 for ln in self.calls_log.read_text(encoding="utf-8").splitlines() if ln.strip())

    def ranker(self) -> C.Heuristic:
        if self.ranker_name == "heuristic":
            return C.Heuristic()
        if self.ranker_name == "random":
            return C.Random(self.seed)
        if self.client is None:
            from repoforge.advisor.rankers import AdvisorClient

            self.client = AdvisorClient(None, self.dir / "drafts", self.calls_log,
                                        budget=self.call_budget, lock=ROOT / "workspace" / "specgen-model.lock")
        return C.Model(self.client)

    # -- cells and candidates -----------------------------------------------------------------------------------

    def verdict(self, cand: E.Candidate) -> F.Verdict:
        sid = cand.shape.id
        if sid not in self.filter_cache:
            self.filter_cache[sid] = F.run_filters(self.ctx, cand)
            self.filter_cache[sid].detail["_slots"] = [(s.id, [o["id"] for o in s.options]) for s in cand.slots]
        v = self.filter_cache[sid]
        keep = dict(v.detail["_slots"])  # novelty pruned some name options: apply the same pruning
        for s in cand.slots:
            s.options = [o for o in s.options if o["id"] in keep.get(s.id, [])
                         and not (s.id.startswith("kw") and o["id"] in self.used_names)]
        return v

    def survivors(self, cell: Any) -> list[E.Candidate]:
        out = []
        for cand in E.enumerate_cell(cell):
            v = self.verdict(cand)
            if v.rejected_by is None and cand.shape.id not in self.used_shapes and all(s.options for s in cand.slots):
                pred = set(v.detail["duplicate"]["sites"]["predicted"])
                if any(F.jaccard(pred, s) >= THRESHOLD for s in self.generated_sites.values()):
                    continue  # its predicted sites duplicate a task generated earlier in this run
                out.append(cand)
        return out

    def plan(self) -> list[Any]:
        """Cells with survivors, least covered first (the planner's score over existing contracts), ties by seed."""
        import tomllib

        from repoforge.generation.planner import contract_axes, score

        covered = []
        for c in sorted(ROOT.glob("contracts/**/contract.toml")):
            t = tomllib.loads(c.read_text(encoding="utf-8"))
            v = (t.get("task") or {}).get("variation") or {}
            if v:
                covered.append(contract_axes(t["task"]["type"], v.get("area", ""), v.get("rule_kinds") or [],
                                             v.get("api_surface", "")))
        cells = [c for c in E.all_cells() if E.enumerate_cell(c)]
        rng = random.Random(self.seed)
        keyed = [(score(c, covered), rng.random(), c) for c in cells]
        if self.cells_mode == "spread":  # SG2-D16: multi-rule cells first (at least one 2-3-rule task is a target)
            return [c for _, _, c in sorted(keyed, key=lambda x: (-x[2].rule_count, x[0], x[1]))]
        return [c for _, _, c in sorted(keyed, key=lambda x: (x[0], x[1]))]

    # -- one attempt ----------------------------------------------------------------------------------------------

    def attempt(self, n: int, cell: Any, cands: list[E.Candidate]) -> dict[str, Any]:
        rec: dict[str, Any] = {"n": n, "cell": asdict(cell), "survivors": [c.shape.id for c in cands]}
        ranker = self.ranker()
        before = self.calls_used()
        ch = C.choose(cell, cands, ranker)
        stem = f"{n:02d}-{ch.spec['id']}"  # per attempt: two attempts may pick the same keyword
        self.used_shapes.add(ch.shape_id)
        self.funnel["chosen"] += 1
        header = (f"Generated by repoforge.specgen (run {self.run_id}, attempt {n}). No person wrote this spec.\n"
                  f"Shape {ch.shape_id}; ranker {ranker.name}; decision log {stem}.decisions.json.\n"
                  f"Do not edit: fix the generator and regenerate.")
        text = E.spec_yaml(ch.spec, header)
        spec_path = self.dir / "specs" / f"{stem}.ir.yaml"
        spec_path.parent.mkdir(parents=True, exist_ok=True)
        spec_path.write_text(text, encoding="utf-8", newline="\n")
        log = C.log_record(cell, cands, ch, text)
        log["header"] = header
        (self.dir / f"{stem}.decisions.json").write_text(json.dumps(log, indent=1, sort_keys=True) + "\n",
                                                                   encoding="utf-8", newline="\n")
        again = E.spec_yaml(C.replay(log, cands), header)
        rec.update(shape=ch.shape_id, spec=spec_path.relative_to(ROOT).as_posix(), spec_id=ch.spec["id"],
                   decision_log=f"{stem}.decisions.json",
                   choices=ch.choices, replay_identical=again == text,
                   invalid_answers=sum(d.invalid for d in ch.decisions),
                   questions=sum(1 for d in ch.decisions if d.calls), choose_calls=self.calls_used() - before)
        if again == text:
            self.funnel["replayed"] += 1
        rec.update(self.session_with_retry(spec_path))
        if (rec.get("duplicate") or {}).get("passed"):  # accepted and unique: the spec joins the repository's specs
            self.spec_dir.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(spec_path, self.spec_dir / f"{ch.spec['id']}.ir.yaml")
            rec["spec_published"] = (self.spec_dir / f"{ch.spec['id']}.ir.yaml").relative_to(ROOT).as_posix()
            self.used_names.update(v for k, v in ch.choices.items() if k.startswith("kw"))
        return rec

    @staticmethod
    def docker_up(wait_s: int = 1800) -> bool:
        """Wait (up to ``wait_s``) until ``docker info`` answers."""
        import subprocess

        t = time.monotonic()
        while time.monotonic() - t < wait_s:
            try:
                if subprocess.run(["docker", "info"], capture_output=True, timeout=60).returncode == 0:
                    return True
            except (OSError, subprocess.TimeoutExpired):
                pass
            time.sleep(30)
        return False

    def session_with_retry(self, spec_path: Path, retries: int = 2) -> dict[str, Any]:
        """A session; on an infrastructure failure (Docker), wait for Docker and run a new session, at most
        ``retries`` times. Every try is kept; an attempt whose last try is still infra-failed stays UNVERIFIED."""
        tries = []
        for i in range(retries + 1):
            out = self.run_session(spec_path)
            tries.append({k: out.get(k) for k in ("session", "verdict", "failed_at")})
            if (out.get("failed_at") or {}).get("reason") != "infra_error" or i == retries:
                break
            if not self.docker_up():
                break
        out["tries"] = tries
        lean = out.get("lean") or {}
        if lean.get("status") in ("certified", "partial") and not lean.get("failed"):
            self.funnel["certified"] += 1
        if out.get("code_found"):
            self.funnel["code_found"] += 1
        if (out.get("failed_at") or {}).get("reason") == "infra_error":
            out["verdict"] = "UNVERIFIED"
        return out

    def run_session(self, spec_path: Path) -> dict[str, Any]:
        from repoforge.stepper.session import Session

        os.environ.update({"ADVISOR_COMPILES": "40", "ADVISOR_MUTANT_RANKER": "heuristic",
                           "ADVISOR_MUTANT_WRITER": "0", "ADVISOR_STRICT": "1",
                           "ADVISOR_CALLS_LOG": str(self.calls_log),
                           "P4_CALLS": str(max(1, self.call_budget - self.calls_used()))})
        app = {"root": ROOT / ".repoforge" / "sessions", "data_dir": ROOT / ".repoforge",
               "trace_dir": ROOT / ".repoforge" / "trace"}
        code_ranker = "model" if self.ranker_name == "model" else "heuristic"
        s = Session.create(app, "spec_compiled",
                           {"kind": "spec", "spec": spec_path.relative_to(ROOT).as_posix(), "model": False,
                            "args": ["--advisor", code_ranker]},
                           options={"gate_mode": "auto", "skip_validation": not self.validate, "breakpoints": [],
                                    "clone": str(ROOT / "workspace" / f"{E.PIN['adapter']}-pin")})
        s.start("breakpoint")
        while s.worker is not None and s.worker.is_alive():
            time.sleep(5)
        v = s.view()
        outage = next((t.get("reason_text") or "" for t in v["timeline"]
                       if (t.get("reason_text") or "").startswith(("ModelUnavailable:", "EndpointError:"))), None)
        if outage is not None:  # the session records errors as steps; an outage must stop the run
            raise EndpointError(outage.partition(": ")[2][:600])
        steps = [{"step": t["step"], "status": t["status"], "reason": t.get("reason_code"),
                  "text": (t.get("reason_text") or "")[:300], "metrics": t.get("metrics") or {}}
                 for t in v["timeline"] if t.get("step")]
        out: dict[str, Any] = {"session": s.sid, "steps": [{k: x[k] for k in ("step", "status", "reason", "text")}
                                                          for x in steps]}
        by = {x["step"]: x for x in steps}
        lean = (by.get("certify") or {}).get("metrics") or {}
        out["lean"] = {k: lean.get(k) for k in ("status", "certificates", "checked", "failed", "why")}
        ref = by.get("reference") or {}
        out["code_found"] = ref.get("status") == "pass"
        val = (by.get("task-validate") or {}).get("metrics") or {}
        out["verdict"] = val.get("verdict")
        failed = next((x for x in steps if x["status"] in ("fail", "error")), None)
        out["failed_at"] = None if failed is None else {"step": failed["step"], "reason": failed["reason"],
                                                         "text": failed["text"]}
        if out["verdict"] == "ACCEPTED":
            self.funnel["harbor_accepted"] += 1
            contract = next(Path(s.store.dir, "contracts").glob("*/contract.toml"), None)
            out.update(self.duplicate_gate(contract.parent if contract else None))
        return out

    # -- duplicate gate on the real reference ---------------------------------------------------------------------

    def duplicate_gate(self, cdir: Path | None) -> dict[str, Any]:
        if cdir is None:
            return {"duplicate": {"error": "no contract"}}
        from repoforge.contracts.loader import load_contract
        from repoforge.packaging.variation import jaccard, measure

        d7 = _p2_d7()
        mine = measure([cdir], self.ctx.checkout)[0]
        fns = set(mine.functions)
        loaded = load_contract(cdir)
        diff = loaded.read(loaded.contract.reference_patch).decode("utf-8")
        lines = d7.line_elements(diff, E.PIN["commit"])
        worst_f = max(((jaccard(fns, s), n) for n, s in self.ctx.existing_sites().items()), default=(0.0, ""))
        worst_l = (0.0, "")
        for c in sorted({c.parent for c in ROOT.glob("contracts/**/contract.toml")}):
            other = load_contract(c)
            try:
                el = d7.line_elements(other.read(other.contract.reference_patch).decode("utf-8"), other.contract.repo.commit)
            except Exception:  # noqa: BLE001
                continue
            worst_l = max(worst_l, (jaccard(lines, el), c.name))
        ok = worst_f[0] < THRESHOLD and worst_l[0] < THRESHOLD
        res = {"duplicate": {"functions": sorted(fns), "function_level": {"score": round(worst_f[0], 3),
                                                                           "nearest": worst_f[1]},
                             "changed_line": {"score": round(worst_l[0], 3), "nearest": worst_l[1]}, "passed": ok,
                             "gate": "strict (PREREG.md: the pre-registered measure failed calibration)",
                             "prereg_information_only": self.prereg_scores(cdir, fns, lines)}}
        if ok:
            self.funnel["passed_duplicate"] += 1
            name = cdir.name
            dest = self.contract_dir / name
            if dest.exists():
                shutil.rmtree(dest)
            shutil.copytree(cdir, dest)
            self.ctx.add_site_set(f"{E.PIN['adapter']}-{name}", fns)
            self.generated_sites[name] = fns
            res["contract"] = dest.relative_to(ROOT).as_posix()
        return res

    def prereg_scores(self, cdir: Path, fns: set[str], lines: set[str]) -> dict[str, Any]:
        """The frozen pre-registered measure (PREREG.md, tau = 0.2), against every IR contract: information only."""
        from repoforge.contracts.loader import load_contract
        from repoforge.ir import load_feature
        from repoforge.packaging.variation import jaccard, measure
        from repoforge.specgen import similarity as SIM

        tau = 0.2
        mine = load_feature(cdir / "spec.ir.yaml") if (cdir / "spec.ir.yaml").is_file() else None
        d7 = _p2_d7()
        rows = []
        for c in sorted({c.parent for c in ROOT.glob("contracts/**/contract.toml")}):
            other = load_contract(c)
            try:
                el = d7.line_elements(other.read(other.contract.reference_patch).decode("utf-8"),
                                      other.contract.repo.commit)
                ofns = set(measure([c], self.ctx.checkout)[0].functions)
            except Exception:  # noqa: BLE001
                continue
            ss = max(jaccard(fns, ofns), jaccard(lines, el))
            of = load_feature(c / "spec.ir.yaml") if (c / "spec.ir.yaml").is_file() else None
            sc = SIM.score(ss, mine, of)
            rows.append({"task": c.relative_to(ROOT / "contracts").as_posix(), "s_site": round(ss, 3),
                         "s_struct": None if sc.s_struct is None else round(sc.s_struct, 3),
                         "s_behav": None if sc.s_behav is None else round(sc.s_behav, 3),
                         "duplicate": sc.prereg(tau)})
        nearest = max(rows, key=lambda r: (r["s_site"], max(r["s_struct"] or 0, r["s_behav"] or 0)), default=None)
        return {"tau": tau, "duplicate_of": [r["task"] for r in rows if r["duplicate"]], "nearest": nearest,
                "max_struct": max((r["s_struct"] or 0 for r in rows), default=0),
                "max_behav": max((r["s_behav"] or 0 for r in rows), default=0)}

    # -- the loop -----------------------------------------------------------------------------------------------

    def run(self) -> dict[str, Any]:
        plan = self.plan()
        self.funnel["cells"] = len(plan)
        self.funnel["enumerated"] = sum(len(E.enumerate_cell(c)) for c in plan)
        accepted = 0
        n = 0
        for cell in plan * self.max_attempts:
            if accepted >= self.count or n >= self.max_attempts:
                break
            if self.ranker_name == "model" and self.calls_used() >= self.call_budget:
                break
            cands = self.survivors(cell)
            if not cands:
                continue
            n += 1
            rec = self.attempt(n, cell, cands)
            self.attempts.append(rec)
            if (rec.get("duplicate") or {}).get("passed"):
                accepted += 1
            self.write()
        for v in self.filter_cache.values():
            key = v.rejected_by or "passed all"
            self.funnel["filters"][key] = self.funnel["filters"].get(key, 0) + 1
        self.write()
        return self.summary()

    def summary(self) -> dict[str, Any]:
        return {"run": self.run_id, "ranker": self.ranker_name, "seed": self.seed, "count": self.count,
                "attempts": len(self.attempts), "accepted_unique": self.funnel["passed_duplicate"],
                "model_calls": self.calls_used(), "seconds": round(time.monotonic() - self.t0),
                "funnel": self.funnel}

    def write(self) -> None:
        (self.dir / "attempts.json").write_text(json.dumps(self.attempts, indent=1, default=str) + "\n",
                                                encoding="utf-8", newline="\n")
        (self.dir / "summary.json").write_text(json.dumps(self.summary(), indent=1) + "\n", encoding="utf-8",
                                               newline="\n")
        filt = {sid: {"rejected_by": v.rejected_by, "reason": v.reason, "passed": v.passed,
                      "duplicate": v.detail.get("duplicate")} for sid, v in sorted(self.filter_cache.items())}
        (self.dir / "filters.json").write_text(json.dumps(filt, indent=1, sort_keys=True) + "\n", encoding="utf-8",
                                               newline="\n")
