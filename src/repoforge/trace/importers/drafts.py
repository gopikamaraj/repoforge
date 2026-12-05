"""Backfill a drafts run directory: Step 3's direct flow and the local flow of Steps 3b and 3c.

Both write ``<drafts>/<run>/<attempt>/`` with ``brief.json``, one ``repoforge-draft-call/1`` record and prompt file
per model call, and ``attempt.json`` (verdict, stop stage, reasons, local runs, Harbor validation). The local flow also
writes ``steps.jsonl`` (one row per model answer, with the code checks' ``problems`` and ``ok``) and
``context-pack.md``; ``attempt.json`` lists every idea tried with the step and reason it stopped at.
"""

from __future__ import annotations

import re
from collections import OrderedDict
from pathlib import Path
from typing import Any

from repoforge.trace.importers.common import Importer, read_jsonl, try_json
from repoforge.trace.importers.harbor import import_validation
from repoforge.trace.steps import DIRECT, LOCALFLOW

# local flow stage order (drafting/local_flow/flow.py: _attempt and _realise)
LOCAL_ORDER = ["A", "B", "C1", "C2", "C3", "D", "E", "F", "contract", "G-build", "G-validate"]
# direct flow stage order (generation pipeline roles, attempt.json "stage")
DIRECT_ORDER = ["spec", "tests", "implement", "local", "adversary", "build", "validate"]
MODEL_ROLES = {"spec", "tests", "implement", "adversary"}


def _stage_of(step: str) -> str:
    """The local flow stage a step / substep name belongs to."""
    if not step:
        return ""
    if step in ("C4",):
        return "contract"
    for s in ("G-build", "G-validate"):
        if step.startswith(s):
            return s
    head = re.match(r"^(C\d|[A-G])", step)
    return head.group(1) if head else step


def _cell(brief: dict[str, Any] | None) -> str | None:
    c = (brief or {}).get("cell") or {}
    if not c:
        return None
    return "/".join(str(c.get(k, "?")) for k in ("task_type", "area", "rule_kind", "api_surface", "rule_count"))


class DraftsImporter(Importer):
    @staticmethod
    def detect_flow(run_dir: Path) -> str:
        settings = try_json(run_dir / "settings.json") or {}
        local = settings.get("flow") == "local" or any(run_dir.glob("*/steps.jsonl"))
        tuning = settings.get("tuning")
        tuned = local and isinstance(tuning, dict) and tuning.get("profile") not in (None, "none")
        return "localflow-tuned" if tuned else ("localflow" if local else "step3")

    def __init__(self, root: Path, run_dir: Path, trace_root: Path | str | None, run_id: str | None = None) -> None:
        self.run_dir = run_dir
        self.settings = try_json(run_dir / "settings.json") or {}
        self.flow = self.detect_flow(run_dir)
        label = run_dir.name
        if run_dir.parent.name == "dev":
            label = "dev/" + label
        super().__init__(root, run_id or f"{self.flow}-{run_dir.name}", trace_root, label=label)
        self.models: set[str] = set()
        self.verdicts: dict[str, int] = {}

    # -- shared --------------------------------------------------------------------------------------

    def _records(self, adir: Path) -> "OrderedDict[tuple[str, int], Path]":
        recs = []
        for p in adir.glob("*-*.json"):
            m = re.match(r"^(.*)-(\d+)\.json$", p.name)
            if not m or p.name in ("attempt.json",):
                continue
            recs.append((m.group(1), int(m.group(2)), p))
        recs.sort(key=lambda r: ((try_json(r[2]) or {}).get("started_at") or "", r[0], r[1]))
        return OrderedDict(((role, n), p) for role, n, p in recs)

    def _response(self, path: Path | None, name: str) -> dict[str, Any] | None:
        if path is None:
            return None
        rec = try_json(path) or {}
        txt = rec.get("raw_response")
        kind = "json" if (txt or "").lstrip().startswith(("{", "[")) else "text"
        return self.art(txt, kind, name) if txt else None

    def run(self) -> dict[str, Any]:
        study = self.run_dir / "study.json"
        plan = self.run_dir / "plan.json"
        self.study_ref = self.art(study, "json")
        self.plan_ref = self.art(plan, "json")
        attempts = sorted(p for p in self.run_dir.iterdir() if p.is_dir() and re.match(r"^a\d+", p.name))
        for adir in attempts:
            if self.flow == "step3":
                self._direct(adir)
            else:
                self._local(adir)
        return self.finish(models=sorted(self.models), settings=self.settings, prompt_doc=self._prompt_doc(),
                           completeness_cap=0.8 if self.flow == "step3" else 0.9,
                           verdicts=self.verdicts, started=self._first_ts(), notes=self._notes())

    def _prompt_doc(self) -> str:
        return {"step3": "STEP3_PROMPT.md", "localflow": "Step 3b prompt (docs/evidence/step3b)",
                "localflow-tuned": "Step 3c prompt (docs/evidence/step3c)"}[self.flow]

    def _notes(self) -> str | None:
        n = self.run_dir.name
        for word in ("superseded", "stopped", "aborted", "side-test"):
            if word in n:
                return f"{word} start: {n}"
        return None

    def _first_ts(self) -> str | None:
        m = re.match(r"^(\d{8})T(\d{6})Z", self.run_dir.name)
        if not m:
            return None
        d, t = m.groups()
        return f"{d[:4]}-{d[4:6]}-{d[6:]}T{t[:2]}:{t[2:4]}:{t[4:]}Z"

    def _attempt_unit(self, adir: Path, attempt: dict[str, Any] | None) -> tuple[str, dict[str, Any] | None]:
        brief = try_json(adir / "brief.json") or (attempt or {}).get("brief")
        uid = f"{self.run_id}:{adir.name}"
        verdict = (attempt or {}).get("verdict") or "STOPPED"
        self.verdicts[verdict] = self.verdicts.get(verdict, 0) + 1
        self.unit(uid, "attempt", f"{adir.name} {_cell(brief) or ''}".strip(), cell=_cell(brief), verdict=verdict,
                  task_id=(attempt or {}).get("task_id"), stage=(attempt or {}).get("stage"),
                  stage_seconds=(attempt or {}).get("stage_seconds"))
        self.step(uid, "repo", "pass", rung="code", outputs=[self.study_ref], expected=False)
        self.step(uid, "plan", "pass", rung="code", substep="brief", outputs=[self.art(adir / "brief.json", "json")],
                  inputs=[self.plan_ref])
        return uid, brief

    def _validation(self, unit_id: str, attempt: dict[str, Any]) -> None:
        v = attempt.get("validation")
        if not v:
            return
        ev = v.get("evidence_dir")
        rep = try_json(self.root / ev / "validation.json") if ev else None
        if isinstance(rep, dict):
            import_validation(self, unit_id, rep, self.root / ev)
        else:
            import_validation(self, unit_id, v)

    # -- direct flow (Step 3) --------------------------------------------------------------------------

    def _direct(self, adir: Path) -> None:
        attempt = try_json(adir / "attempt.json")
        uid, _brief = self._attempt_unit(adir, attempt)
        recs = self._records(adir)
        by_role: dict[str, list[tuple[int, Path]]] = {}
        for (role, n), p in recs.items():
            by_role.setdefault(role, []).append((n, p))
        stage = (attempt or {}).get("stage") or ""
        verdict = (attempt or {}).get("verdict")
        if attempt is None:  # the run was stopped while this attempt was in flight
            last = next(reversed(recs), None) if recs else None
            stage = last[0] if last else "spec"
        stop = DIRECT_ORDER.index(stage) if stage in DIRECT_ORDER else len(DIRECT_ORDER)
        if verdict in ("ACCEPTED", "BUILT"):
            stop = len(DIRECT_ORDER) if verdict == "ACCEPTED" else DIRECT_ORDER.index("validate")
        reasons = "; ".join((attempt or {}).get("reasons") or [])[:3000] or None
        for i, st in enumerate(DIRECT_ORDER):
            if i > stop:
                break
            calls = by_role.get(st, [])
            canon = DIRECT[st] if st in DIRECT else "tests"
            outputs = []
            if st == "spec":
                outputs.append(self.art(adir / "spec.json", "spec"))
            for j, (n, p) in enumerate(calls):
                last = j == len(calls) - 1
                self.drafter_call(p, unit_id=uid, step=canon, substep=st, round=n,
                                  accepted=(True if (last and i < stop) else (False if (last and i == stop) else None)),
                                  reason_text=reasons if (last and i == stop) else None, validator="pipeline checks")
            if calls:
                outputs.append(self._response(calls[-1][1], f"{st}-{calls[-1][0]}.response"))
            rung = "model" if st in MODEL_ROLES else ("harbor" if st == "validate" else "code")
            if st == "validate":
                if attempt and attempt.get("validation"):
                    self._validation(uid, attempt)
                elif i == stop:
                    self.step(uid, "validate", "fail", rung="harbor", reason_text=reasons or "not validated")
                continue
            if i < stop:
                self.step(uid, canon, "pass", substep=st, rung=rung, outputs=outputs,
                          metrics={"calls": len(calls), "repairs": ((attempt or {}).get("repairs") or {}).get(st)})
            elif attempt is None:
                self.step(uid, canon, "error", substep=st, rung=rung, reason_code="stopped", outputs=outputs,
                          reason_text="the run was stopped before this attempt finished (no attempt.json)")
            else:
                self.step(uid, canon, "fail", substep=st, rung=rung, outputs=outputs, reason_text=reasons,
                          metrics={"calls": len(calls)})
        if attempt and attempt.get("local_runs"):
            self.step(uid, "tests", "pass" if stop > DIRECT_ORDER.index("local") else "fail", substep="local runs",
                      rung="code", outputs=[self.art(attempt["local_runs"], "json", "local_runs.json")],
                      reason_text=None if stop > DIRECT_ORDER.index("local") else reasons, expected=False)
        for role, calls in by_role.items():  # roles outside the known order (none expected)
            if role not in DIRECT_ORDER:
                for n, p in calls:
                    self.drafter_call(p, unit_id=uid, step=None, substep=role, round=n)
        self._models_from(recs)
        self.not_recorded(uid, "oracle", "direct flow: expectations live inside the model-written test module")
        if stop > DIRECT_ORDER.index("build"):
            self.not_recorded(uid, "instruction", "direct flow: instruction text not saved per attempt")

    def _models_from(self, recs: "OrderedDict[tuple[str, int], Path]") -> None:
        for p in recs.values():
            rec = try_json(p) or {}
            m = rec.get("model_reported") or rec.get("model_requested")
            if m:
                self.models.add(m)

    # -- local flow (Steps 3b, 3c) ---------------------------------------------------------------------

    def _local(self, adir: Path) -> None:
        attempt = try_json(adir / "attempt.json")
        uid, brief = self._attempt_unit(adir, attempt)
        recs = self._records(adir)
        self._models_from(recs)
        rows = read_jsonl(adir / "steps.jsonl")
        reasons = (attempt or {}).get("reasons") or []
        stage = (attempt or {}).get("stage") or ""
        # A: context pack
        pack = self.art(adir / "context-pack.md", "text")
        if attempt is not None and stage == "A":
            self.step(uid, "study", "fail", substep="A", rung="code", outputs=[pack], reason_text="; ".join(reasons))
            return
        self.step(uid, "study", "pass" if pack else "skip", substep="A context pack", rung="code", outputs=[pack],
                  inputs=[self.study_ref], reason_code=None if pack else "not_recorded",
                  reason_text=None if pack else "context pack not written")

        # match rows to records: the drafter numbers calls per (attempt, role); steps.jsonl carries the same n
        def rec_for(row: dict[str, Any]) -> Path | None:
            return recs.get((row.get("step") or row.get("role"), row.get("n")))

        used: set[Path] = set()
        # B: one event per idea candidate
        b_rows = [r for r in rows if r.get("step") == "B-idea"]
        by_cand: "OrderedDict[int, list[dict[str, Any]]]" = OrderedDict()
        for r in b_rows:
            by_cand.setdefault(r.get("candidate", 0), []).append(r)
        for cand, rs in by_cand.items():
            for k, r in enumerate(rs):
                p = rec_for(r)
                if p:
                    used.add(p)
                    self.drafter_call(p, unit_id=uid, step="idea", substep="B-idea", round=r.get("try"),
                                      accepted=bool(r.get("ok")), validator="idea checks (ideation.idea_problems)",
                                      reason_text="; ".join(r.get("problems") or [])[:2000] or None)
            last = rs[-1]
            ok = bool(last.get("ok"))
            self.step(uid, "idea", "pass" if ok else "reject", substep=f"B-idea candidate {cand}", rung="model",
                      reason_text=None if ok else ("; ".join(last.get("problems") or [])[:2000] or last.get("status")),
                      outputs=[self._response(rec_for(last), f"B-idea-c{cand}.response")],
                      metrics={"tries": len(rs), "first_try_ok": bool(rs[0].get("ok"))}, round=len(rs))
        if attempt is not None and stage == "B":
            self.step(uid, "idea", "fail", substep="B", rung="code", reason_text="; ".join(reasons))
        elif not b_rows and attempt is not None:
            self.not_recorded(uid, "idea", "B-idea rows missing from steps.jsonl")

        # ideas: from attempt.json, else inferred from the gaps of the calls (stopped runs)
        tried = list((attempt or {}).get("tried") or [])
        names = [((t.get("idea") or {}).get("name") or f"idea{i + 1}") for i, t in enumerate(tried)]
        other = [r for r in rows if r.get("step") != "B-idea"]
        if attempt is None:
            for r in other:
                n = (r.get("gap") or "").split("/")[0]
                if n and n not in names:
                    names.append(n)
                    tried.append({"idea": {"name": n}, "step": "?", "reason": None})
        groups: dict[str, list[dict[str, Any]]] = {n: [] for n in names}
        for r in other:
            n = (r.get("gap") or "").split("/")[0]
            if n in groups:
                groups[n].append(r)
            elif names:
                groups[names[-1]].append(r)
        for i, (name, t) in enumerate(zip(names, tried)):
            last_idea = i == len(names) - 1
            self._idea(adir, uid, i, name, t, groups.get(name, []), rec_for, used, attempt, brief, last_idea)
        # calls the rows do not explain (e.g. a row-less retry): still recorded, attached to the attempt
        for (role, n), p in recs.items():
            if p not in used:
                self.drafter_call(p, unit_id=uid, step=LOCALFLOW.get(role) or LOCALFLOW.get(_stage_of(role)),
                                  substep=role, round=n)

    def _idea(self, adir: Path, attempt_uid: str, i: int, name: str, t: dict[str, Any], rows: list[dict[str, Any]],
              rec_for: Any, used: set[Path], attempt: dict[str, Any] | None, brief: dict[str, Any] | None,
              last_idea: bool) -> None:
        iu = f"{attempt_uid}:idea{i + 1}"
        stop_step = t.get("step") or ""
        stopped_run = attempt is None
        accepted = last_idea and (attempt or {}).get("verdict") == "ACCEPTED"
        if accepted:
            stop_step = ""
        self.unit(iu, "idea", name, parent=attempt_uid, cell=_cell(brief),
                  idea=t.get("idea"), stop=stop_step or ("ACCEPTED" if accepted else None),
                  counters={k: (len(v) if isinstance(v, list) else v) for k, v in t.items()
                            if k not in ("idea", "step", "reason")})
        self.step(iu, "idea", "pass", substep="chosen", rung="model", outputs=[self.art(t.get("idea"), "json",
                                                                                       f"{name}.idea.json")],
                  expected=False)
        events: list[dict[str, Any]] = []
        groups: "OrderedDict[tuple[str, str], list[dict[str, Any]]]" = OrderedDict()
        for r in rows:
            gap = r.get("gap") or name
            sub = gap[len(name):] if gap.startswith(name) else "/" + gap
            groups.setdefault((r.get("step"), sub), []).append(r)
        for (st, sub), rs in groups.items():
            for r in rs:
                p = rec_for(r)
                if p:
                    used.add(p)
                    pf = r.get("public_failures")
                    self.drafter_call(p, unit_id=iu, step=LOCALFLOW.get(st, "tests"), substep=st + sub,
                                      round=r.get("try"), accepted=bool(r.get("ok")),
                                      validator=f"{st} checks (code)",
                                      reason_text=("; ".join((r.get("problems") or []) + ([f"public case fails: {pf}"]
                                                                                       if pf else []))[:2000] or None))
            last = rs[-1]
            ok = any(bool(r.get("ok")) for r in rs)
            probs = "; ".join(last.get("problems") or [])[:2000]
            if not probs and last.get("public_failures"):
                probs = f"public case fails: {str(last.get('public_failures'))[:600]}"
            events.append({"step": LOCALFLOW.get(st, "tests"), "substep": st + sub, "stage": _stage_of(st),
                           "status": "pass" if ok else "fail", "rung": "model",
                           "reason_text": None if ok else (probs or last.get("status")),
                           "outputs": [self._response(rec_for(last), f"{st}{sub.replace('/', '-')}.response")],
                           "metrics": {"tries": len(rs), "first_try_ok": bool(rs[0].get("ok")),
                                       "candidates": len({r.get("candidate") for r in rs})},
                           "round": len(rs)})
        # artefacts of the contract, when the idea got that far
        cdir = None
        if last_idea and (attempt or {}).get("contract_dir"):
            cdir = self.root / attempt["contract_dir"]
        if cdir is None or not cdir.is_dir():
            cand = adir / f"idea{i + 1}-contract"
            cdir = cand if cand.is_dir() else None
        stop_stage = _stage_of(stop_step) if stop_step not in ("", "?") else ("" if not stopped_run else "?")
        order = LOCAL_ORDER
        stop_ix = order.index(stop_stage) if stop_stage in order else (len(order) if stop_stage == "" else -1)
        if stopped_run:  # no attempt.json: last stage seen in the rows
            seen = [order.index(e["stage"]) for e in events if e["stage"] in order]
            stop_ix = max(seen) if seen else order.index("C1")
            stop_stage = order[stop_ix]
        reason = t.get("reason")
        # code-only stages that the idea passed (or stopped at)
        code_steps = {
            "E": ("tests", "E2 render + nop/reference runs", [self.art(cdir / "test_feature.py", "test")] if cdir else []),
            "contract": ("build", "contract", [self.art(cdir / "contract.toml", "text")] if cdir else []),
            "G-build": ("build", "G-build", []),
        }
        for st, (canon, sub, outs) in code_steps.items():
            ix = order.index(st)
            if ix < stop_ix:
                events.append({"step": canon, "substep": sub, "stage": st, "status": "pass", "rung": "code",
                               "outputs": outs, "metrics": {}})
        if cdir is not None and stop_ix > order.index("contract"):
            events.append({"step": "instruction", "substep": "C4 render + leak check", "stage": "contract",
                           "status": "pass", "rung": "code",
                           "outputs": [self.art(cdir / "instruction.md", "instruction")], "metrics": {}})
            events.append({"step": "oracle", "substep": "final case table", "stage": "contract", "status": "pass",
                           "rung": "code", "outputs": [self.art(cdir / "local_flow.json", "case_table")],
                           "metrics": {}, "expected": False})
            events.append({"step": "code", "substep": "final reference", "stage": "contract", "status": "pass",
                           "rung": "model", "outputs": [self.art(cdir / "reference.diff", "patch")], "metrics": {},
                           "expected": False})
            wdir = cdir / "wrong"
            if wdir.is_dir():
                for wp in sorted(wdir.glob("*.diff")):
                    events.append({"step": "mutants", "substep": f"wrong {wp.stem}", "stage": "F", "status": "pass",
                                   "rung": "model" if "targeted" in wp.stem else "code",
                                   "outputs": [self.art(wp, "patch")], "metrics": {}, "expected": False})
        # E3 decisions (each disputed case) and gap fills
        for a in t.get("arbitrations") or []:
            act = a.get("action") or ""
            events.append({"step": "tests", "substep": f"E3 decision {a.get('case')}", "stage": "E",
                           "status": "pass" if "dropped" not in act else "skip",
                           "reason_code": "arbitration_limit" if "dropped" in act else None,
                           "reason_text": f"{a.get('verdict')}: {act}", "rung": "model",
                           "metrics": {"verdict": a.get("verdict"), "rule": a.get("rule"), "stage_of_dispute":
                                       a.get("stage")}, "outputs": [self.art(a, "json", f"E3-{a.get('case')}.json")],
                           "expected": False})
        # the stop: attach the idea-level reason to the step that stopped it
        if not accepted and stop_ix >= 0 and stop_ix < len(order):
            stop_events = [e for e in events if e["stage"] == stop_stage and e["status"] == "fail"]
            if stopped_run:
                ev = {"step": LOCALFLOW.get(stop_stage, "tests"), "substep": f"{stop_stage} (run stopped)",
                      "stage": stop_stage, "status": "error", "rung": "code", "reason_code": "stopped",
                      "reason_text": "the run was stopped before this attempt finished (no attempt.json)",
                      "metrics": {}}
                events.append(ev)
            elif stop_events:
                e = stop_events[-1]
                e["metrics"]["last_check"] = e.get("reason_text")
                e["reason_text"] = reason or e.get("reason_text")
            elif stop_stage == "G-validate":
                pass  # the Harbor import below records it
            else:
                events.append({"step": LOCALFLOW.get(stop_step, LOCALFLOW.get(stop_stage, "tests")),
                               "substep": stop_step, "stage": stop_stage, "status": "fail",
                               "rung": "model" if stop_stage in ("D",) else "code", "reason_text": reason,
                               "metrics": {}})
        for e in events:
            self.step(iu, e["step"], e["status"], substep=e["substep"], rung=e.get("rung"),
                      reason_code=e.get("reason_code"), reason_text=e.get("reason_text"), outputs=e.get("outputs"),
                      metrics=e.get("metrics"), round=e.get("round"), expected=e.get("expected", True))
        if last_idea and attempt is not None:
            if attempt.get("local_runs"):
                self.step(iu, "tests", "pass", substep="local runs (nop / reference)", rung="code",
                          outputs=[self.art(attempt["local_runs"], "json", "local_runs.json")], expected=False)
            if attempt.get("validation"):
                self._validation(iu, attempt)
        if not cdir and stop_ix > order.index("D"):
            self.missing.append("rendered tests and reference of ideas that stopped before the contract")
