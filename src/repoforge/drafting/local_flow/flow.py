"""The local flow's orchestrator (STEP3B): A grounding -> B ideas -> C spec -> D reference -> E tests ->
F wrong patches -> G build + validate. Code owns every decision it can make mechanically; the model
fills small checked gaps (``step.py``). Acceptance is still decided only by ``task validate``.

If the top idea fails at a later step, up to 2 backup ideas are tried before the cell is given up.
"""

from __future__ import annotations

import json
import math
import re
import shutil
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from repoforge.contracts.loader import load_contract
from repoforge.contracts.models import RepoRef
from repoforge.core.exceptions import RepoForgeError
from repoforge.drafting.base import DraftingError
from repoforge.drafting.chain import Drafter
from repoforge.drafting.local_flow import ideation
from repoforge.drafting.local_flow.grounding import Anchor, ContextPack, build_pack, callee_sources
from repoforge.drafting.local_flow.tuning import Tuning
from repoforge.drafting.local_flow.models import (ApiDraft, Arbitration, CallPattern, CaseItem, CasesDraft, CaseValues,
                                                  Expect, FillDraft, Idea, OneCase, OneValues, PatternDraft,
                                                  RulesDraft, SetupFix, ValuesDraft)
from repoforge.drafting.local_flow.reference import RefResult, draft_reference, reference_source
from repoforge.drafting.local_flow.reference3c import Skeleton, draft_reference_v2, plan_skeleton
from repoforge.drafting.local_flow.render import Case, case_problems, render_module
from repoforge.drafting.local_flow.structured import (boundary_inputs, dedupe, input_key, pattern_problems,
                                                      render_item, values_problems)
from repoforge.drafting.local_flow.spec import _example
from repoforge.drafting.local_flow.spec import (api_problems, assign_visibility, cases_problems, make_cases,
                                                render_instruction, required_kinds, rule_literals, rules_problems,
                                                write_contract)
from repoforge.drafting.local_flow.step import StepRunner
from repoforge.drafting.local_flow.wrong import WrongPatch, mechanical, targeted
from repoforge.generation import checks
from repoforge.generation.edits import checkout
from repoforge.generation.localcheck import LocalChecker, RunOutcome
from repoforge.stepper import capture as _capture
from repoforge.stepper import gate as _gate

NOP_OK = {"MISSING_API", "ASSERTION"}
UNCHANGED = re.compile(r"\b(unchanged|as before|still|existing behaviou?r|keeps?|no longer|not change)\b", re.I)
MAX_IDEAS = 3
MAX_D_RERUNS = 2
ARBITERS = 3  # E3 samples per disputed case; the majority verdict wins
MAX_GAP_FILLS = 2
DROP_SHARE = 0.20


class IdeaFailed(Exception):
    def __init__(self, step: str, reason: str) -> None:
        super().__init__(f"{step}: {reason}")
        self.step, self.reason = step, reason


@dataclass
class IdeaRun:
    idea: dict[str, Any]
    step: str = ""
    reason: str = ""
    cases: int = 0
    dropped: list[dict[str, str]] = field(default_factory=list)
    arbitrations: list[dict[str, Any]] = field(default_factory=list)
    gap_fills: list[dict[str, Any]] = field(default_factory=list)
    setup_fixes: list[str] = field(default_factory=list)
    reclassified: list[str] = field(default_factory=list)
    d_reruns: int = 0
    wrong: list[dict[str, Any]] = field(default_factory=list)
    mutants: list[dict[str, Any]] = field(default_factory=list)
    reference_candidates: list[dict[str, Any]] = field(default_factory=list)
    # Step 3c (structured cases / case repair)
    deduped: int = 0
    boundary_by_code: int = 0
    pin_repairs: list[dict[str, Any]] = field(default_factory=list)
    replaced: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class LocalAttempt:
    attempt_id: str
    brief: dict[str, Any]
    flow: str = "local"
    verdict: str = "REJECTED"
    stage: str = ""
    reasons: list[str] = field(default_factory=list)
    task_id: str | None = None
    pack: dict[str, Any] = field(default_factory=dict)
    ideas: list[dict[str, Any]] = field(default_factory=list)  # ranked: chosen first, then backups
    ideas_rejected: int = 0
    tried: list[dict[str, Any]] = field(default_factory=list)
    local_runs: list[dict[str, Any]] = field(default_factory=list)
    stage_seconds: dict[str, float] = field(default_factory=dict)
    contract_dir: str | None = None
    package_dir: str | None = None
    validation: dict[str, Any] | None = None
    calls: list[dict[str, Any]] = field(default_factory=list)

    @property
    def cost_usd(self) -> float:
        return 0.0

    @property
    def arbitrations(self) -> int:
        return sum(len(t["arbitrations"]) for t in self.tried)

    @property
    def gap_fills(self) -> int:
        return sum(len(t["gap_fills"]) for t in self.tried)


class LocalFlow:
    def __init__(self, *, adapter: Any, repo: RepoRef, clone: Path, study: dict[str, Any], drafter: Drafter,
                 work: Path, contracts_out: Path, tasks_out: Path, evidence: Path, data_dir: Path,
                 contract_roots: list[Path], existing_ids: set[str], validate: bool = True,
                 code_model: str | None = None, seed: int = 0, idea_candidates: int = 8,
                 tuning: Tuning | None = None, examples_root: Path | None = None) -> None:
        self.adapter, self.repo, self.clone, self.study, self.drafter = adapter, repo, clone, study, drafter
        # where A looks for worked examples' draft runs (default: the drafts root; a debug session replaying a
        # recorded run points it at that run's drafts root, read-only)
        self.examples_root = examples_root
        self.work, self.contracts_out, self.tasks_out, self.evidence, self.data_dir = (
            work, contracts_out, tasks_out, evidence, data_dir)
        self.contract_roots, self.existing_ids, self.validate = contract_roots, set(existing_ids), validate
        self.code_model, self.seed, self.idea_candidates = code_model, seed, idea_candidates
        self.checker = LocalChecker(adapter, repo, work / "localcheck")
        self.pkg = study["module"]
        self.editable = (f"{adapter.source_root}/{adapter.module}",)
        self.pin_names = checks.pin_import_names(study)
        self._baseline_pass: set[str] | None = None
        self._existing: list[ideation.ExistingTask] | None = None
        self._cache: dict[tuple[bytes, str], RunOutcome] = {}
        self.tuning = tuning or Tuning()
        self.code_num_ctx: int | None = None
        # per idea (structured cases): the C3a pattern of each rule, the context C3b-one needs, and the
        # (rule, kind) pairs E3 already replaced once
        self._patterns: dict[str, CallPattern] = {}
        self._ctx: dict[str, Any] = {}
        self._replaced: set[tuple[str, str]] = set()

    # -- helpers ---------------------------------------------------------------------------

    def _local(self, res: LocalAttempt, label: str, patch: bytes, tests: str) -> RunOutcome:
        key = (patch, tests)
        if key not in self._cache:
            t0 = time.monotonic()
            out = self.checker.run(f"{res.attempt_id}-{label}", patch, tests)
            res.local_runs.append(out.summary())
            res.stage_seconds["local_runs"] = round(res.stage_seconds.get("local_runs", 0) + time.monotonic() - t0, 1)
            self._cache[key] = out
            _gate.substep("local-run", {"label": label, **out.summary()})  # debug session only
        return self._cache[key]

    def _timed(self, res: LocalAttempt, stage: str, t0: float) -> None:
        res.stage_seconds[stage] = round(res.stage_seconds.get(stage, 0.0) + time.monotonic() - t0, 1)

    def existing(self) -> list[ideation.ExistingTask]:
        if self._existing is None:
            self._existing = ideation.existing_tasks(self.contract_roots, self.clone)
        return self._existing

    # -- one attempt -------------------------------------------------------------------------

    def attempt(self, brief: dict[str, Any], attempt_id: str) -> LocalAttempt:
        """One attempt, run to the end as steps (``repoforge.stepper.flows.localflow``): the same code path a
        debug session steps through one step at a time. The steps below are the former ``_attempt`` and
        ``_realise`` cut at their stage boundaries; their order and side effects are unchanged."""
        from repoforge.stepper.flows.localflow import run_attempt

        return run_attempt(self, brief, attempt_id)

    def runner_for(self, attempt_id: str, adir: Path) -> StepRunner:
        return StepRunner(self.drafter, attempt_id, adir / "steps.jsonl", code_model=self.code_model, pkg=self.pkg,
                          think_temperature=self.tuning.think_temperature,
                          think_cap_tokens=self.tuning.think_cap_tokens, code_num_ctx=self.code_num_ctx)

    # -- the attempt's steps (state ``st``: see repoforge.stepper.flows.localflow for the keys) -------

    def s_brief(self, st: Any) -> None:
        """Former ``attempt`` prelude: the attempt record, its folder and brief.json."""
        brief, attempt_id = st["brief"], st["attempt_id"]
        res = LocalAttempt(attempt_id=attempt_id, brief=brief)
        adir = self.drafter.run_dir / attempt_id
        adir.mkdir(parents=True, exist_ok=True)
        (adir / "brief.json").write_text(json.dumps(brief, indent=2, sort_keys=True) + "\n", encoding="utf-8",
                                         newline="\n")
        st["attempt"], st["adir"], st["calls_from"] = res, adir, len(self.drafter.calls)

    def s_ground(self, st: Any) -> None:
        """A: the context pack."""
        res, brief, adir = st["attempt"], st["brief"], st["adir"]
        cell = brief["cell"]
        if cell["task_type"] == "bugfix":
            raise IdeaFailed("A", "bugfix cells are not supported by the local flow yet (no reproduction step)")
        res.stage = "A"
        t0 = time.monotonic()
        pack = build_pack(study=self.study, clone=self.clone, commit=self.repo.commit, adapter=self.adapter,
                          brief=brief, contract_roots=self.contract_roots,
                          drafts_root=self.examples_root or self.drafter.run_dir.parent,
                          seed=f"{self.seed}-{res.attempt_id}-{cell['area']}")
        res.pack = pack.summary()
        (adir / "context-pack.md").write_text(
            f"# Context pack ({pack.tokens} tokens estimated)\n\n## API facts\n\n{pack.api_facts}\n\n## API\n\n"
            f"{pack.api_text}\n\n## Anchors\n\n{pack.anchor_listing()}\n", encoding="utf-8", newline="\n")
        self._timed(res, "A", t0)
        st["pack"] = pack

    def s_ideas(self, st: Any, runner: StepRunner) -> None:
        """B: best-of-N ideas, filtered and ranked by code."""
        res, brief, pack = st["attempt"], st["brief"], st["pack"]
        res.stage = "B"
        t0 = time.monotonic()
        ideas = self._ideas(res, brief, pack, runner)
        self._timed(res, "B", t0)
        res.ideas = [i.model_dump() for i in ideas]
        st["ideas"], st["idea_index"] = ideas, 0
        if not ideas:
            raise IdeaFailed("B", "no idea passed the filters")

    def s_idea(self, st: Any) -> None:
        """Start realising idea ``idea_index`` (former ``_attempt`` loop head and ``_realise`` prelude)."""
        res, i = st["attempt"], st["idea_index"]
        idea = st["ideas"][:MAX_IDEAS][i]
        run = IdeaRun(idea=idea.model_dump())
        res.task_id = idea.name
        base = self.work / res.attempt_id / f"idea{i + 1}"
        if base.exists():
            shutil.rmtree(base, ignore_errors=True)
        checkout(self.clone, self.repo.commit, base)
        st["idea"], st["idea_run"], st["base"] = idea, run, base
        st["anchors"] = [a for a in st["pack"].anchors if a.id in idea.anchors]
        st["new_idents"] = checks._new_idents(idea.new_names)
        st["outcome"] = None

    def s_next_idea(self, st: Any) -> bool:
        """After an idea failed (former ``_attempt`` except-branch): record it, move its contract/package aside,
        and say whether a backup idea is left (True: go round again)."""
        res, run, i, adir = st["attempt"], st["idea_run"], st["idea_index"], st["adir"]
        f = st["failure"]
        run.step, run.reason = f["step"], f["reason"]
        res.tried.append(asdict(run))
        for attr in ("contract_dir", "package_dir"):
            if getattr(res, attr) and Path(getattr(res, attr)).exists() and res.verdict != "ACCEPTED":
                dest = adir / f"idea{i + 1}-{attr.split('_')[0]}"
                shutil.move(getattr(res, attr), dest)
                setattr(res, attr, dest.as_posix())
        if i + 1 < len(st["ideas"][:MAX_IDEAS]):
            st["idea_index"] = i + 1
            st["failure"] = None
            return True
        return False

    def s_verdict(self, st: Any) -> None:
        """The attempt's end (former ``attempt`` except-branches and ``finally``)."""
        res = st["attempt"]
        if st.get("failure"):
            f = st["failure"]
            res.verdict, res.stage = "REJECTED", f["step"]
            res.reasons.append(f"{f['step']}: {f['reason']}")
        elif st.get("error"):
            res.verdict, res.stage = "REJECTED", res.stage or "internal"
            res.reasons.append(st["error"])
        elif st.get("outcome") == "success":
            res.tried.append(asdict(st["idea_run"]))
        res.calls = self.drafter.calls[st["calls_from"]:]
        shutil.rmtree(self.work / res.attempt_id, ignore_errors=True)
        (st["adir"] / "attempt.json").write_text(json.dumps(asdict(res), indent=2, sort_keys=True, default=str) + "\n",
                                                 encoding="utf-8", newline="\n")

    # -- B ------------------------------------------------------------------------------------

    def _ideas(self, res: LocalAttempt, brief: dict[str, Any], pack: ContextPack, runner: StepRunner) -> list[Idea]:
        existing = self.existing()
        fields = {"brief": brief["cell"] | {"constraints": brief.get("constraints", [])},
                  "anchors": pack.anchor_listing(), "api_facts": pack.api_facts,
                  "existing_tasks": [{"id": t.id, "title": t.title} for t in existing],
                  "example": self._ex(EXAMPLE_IDEA)}

        def check(idea: Idea) -> list[str]:
            ideation.normalise_idea(idea, self.study)
            probs = ideation.idea_problems(idea, brief, pack, self.study, self.clone, self.adapter.upstream_ref,
                                           existing)
            _capture.decision("idea.filters", candidates=[{"idea": idea.name, "new_names": idea.new_names,
                                                            "anchors": idea.anchors,
                                                            "filters": ideation.filter_verdicts(probs)}],
                              chosen=None if probs else idea.name,
                              why="kept" if not probs else f"rejected by {len(probs)} filter finding(s)")
            return probs

        result = runner.run("B-idea", fields, Idea, check, best_of=self.idea_candidates,
                            score=lambda i: ideation.idea_score(i, existing))
        res.ideas_rejected = self.idea_candidates - len(result.passing)
        ranked = sorted(enumerate(result.passing), key=lambda ip: (ip[1][1], ip[0]))
        seen: set[str] = set()
        out = []
        verdicts = []
        for rank, (i, (idea, score)) in enumerate(ranked):
            why = "kept"
            if idea.name in seen:
                why = "dropped: same name as a better-ranked idea"
            elif idea.name in self.existing_ids:
                why = "dropped: an existing task has this id"
            else:
                out.append(idea)
                seen.add(idea.name)
            verdicts.append({"idea": idea.name, "candidate": i, "rank": rank, "score": list(score), "verdict": why})
        _capture.decision("idea.ranking", candidates=verdicts, chosen=out[0].name if out else None,
                          why="rank by (anchors already touched by existing tasks, estimated changed lines, new "
                              "names, candidate order); lower is better")
        return out

    # -- C .. G for one idea (former ``_realise``, cut at its stages) -----------------------------

    def s_c1(self, st: Any, runner: StepRunner) -> None:
        res, idea, pack, anchors = st["attempt"], st["idea"], st["pack"], st["anchors"]
        res.stage = "C1"
        t0 = time.monotonic()
        r = runner.run("C1-api", {"idea": idea.model_dump(), "anchors": "\n\n".join(
            f"### {a.id}\n```python\n{a.source}\n```" for a in anchors), "api_facts": pack.api_facts,
            "example": self._ex(EXAMPLE_API)}, ApiDraft, lambda a: api_problems(a, idea, self.study), gap=idea.name)
        self._timed(res, "C1", t0)
        if not r.ok:
            raise IdeaFailed("C1", r.error)
        api: ApiDraft = r.value
        st["api"], st["api_view"] = api, [it.model_dump() for it in api.items]

    def s_c2(self, st: Any, runner: StepRunner) -> None:
        res, idea, brief, api_view = st["attempt"], st["idea"], st["brief"], st["api_view"]
        cell = brief["cell"]
        res.stage = "C2"
        t0 = time.monotonic()
        r = runner.run("C2-rules", {"idea": idea.model_dump(), "api": api_view, "brief": cell, "example": self._ex(EXAMPLE_RULES)},
                       RulesDraft, lambda x: rules_problems(x, brief), gap=idea.name)
        self._timed(res, "C2", t0)
        if not r.ok:
            raise IdeaFailed("C2", r.error)
        rules: RulesDraft = r.value
        st["rules"], st["rules_view"] = rules, [x.model_dump() for x in rules.rules]

    def s_c3(self, st: Any, runner: StepRunner) -> None:
        """C3 cases, one call per rule (+ guards for change tasks); Step 3c: C3a pattern + C3b values."""
        res, idea, pack, run = st["attempt"], st["idea"], st["pack"], st["idea_run"]
        api, api_view, rules, rules_view = st["api"], st["api_view"], st["rules"], st["rules_view"]
        cell = st["brief"]["cell"]
        res.stage = "C3"
        t0 = time.monotonic()
        cases: list[Case] = []
        counters: dict[str, dict[str, int]] = {}
        self._patterns, self._replaced = {}, set()
        self._ctx = {"idea": idea, "api": api_view, "rules": {r.id: r for r in rules.rules}, "pack": pack, "run": run,
                     "res": res, "runner": runner, "api_draft": api, "rules_draft": rules, "anchors": st["anchors"]}
        for rule in ([] if self.tuning.structured_cases else rules.rules):
            kinds = required_kinds(rule.kind, len(rules.rules))

            def check_cases(d: CasesDraft, rid: str = rule.id, ks: list[str] = kinds) -> list[str]:
                return cases_problems(d.cases, rid, ks, self.adapter, self.study, pack.importable, idea.new_names,
                                      targets=idea.new_names + idea.changed_names)

            r = runner.run("C3-cases", {"idea": idea.model_dump(), "api": api_view, "rules": rules_view,
                                        "rule": rule.model_dump(), "required_kinds": kinds, "api_facts": pack.api_facts,
                                        "style_examples": pack.style_examples, "example": self._ex(EXAMPLE_CASES)},
                           CasesDraft, check_cases, gap=f"{idea.name}/{rule.id}")
            if not r.ok:
                self._timed(res, "C3", t0)
                raise IdeaFailed("C3", f"{rule.id}: {r.error}")
            cases += make_cases(rule.id, r.value.cases, counters.setdefault(rule.id, {}))
        if self.tuning.structured_cases:
            cases = self._c3_structured(res, runner, idea, api_view, rules, rules_view, cell, pack, run)
        elif cell["task_type"] == "change":
            changed = idea.changed_names or [n.partition("(")[0] for n in idea.new_names]
            r = runner.run("C3-guards", {"idea": idea.model_dump(), "api": api_view, "changed": changed,
                                         "api_facts": pack.api_facts, "style_examples": pack.style_examples,
                                         "example": self._ex(EXAMPLE_GUARDS)}, CasesDraft,
                           lambda d: cases_problems(d.cases, "*", ["guard"], self.adapter, self.study, pack.importable,
                                                    idea.new_names, guards=True), gap=f"{idea.name}/guards")
            if not r.ok:
                self._timed(res, "C3", t0)
                raise IdeaFailed("C3", f"guards: {r.error}")
            cases += make_cases("*", r.value.cases, {}, origin="C3-guards")
        if not self.tuning.structured_cases:
            assign_visibility(cases)
        run.cases = len(cases)
        self._timed(res, "C3", t0)
        st["cases"] = cases

    def s_d(self, st: Any, runner: StepRunner) -> None:
        """D reference (public cases only)."""
        res, idea, pack, run = st["attempt"], st["idea"], st["pack"], st["idea_run"]
        anchors, cases = st["anchors"], st["cases"]
        res.stage = "D"
        t0 = time.monotonic()
        d_fields = {"api": st["api_view"], "rules": st["rules_view"],
                    "public_cases": [c.as_dict() for c in cases if c.visibility == "public"],
                    "anchor_source": "\n\n".join(f"### {a.id} (lines of {a.path})\n```python\n{a.source}\n```"
                                                 for a in anchors) + self._callees(anchors) + self._init_header(),
                    "api_facts": pack.api_facts}
        export_names = [n.split(".", 1)[1] for n in idea.new_names if n.count(".") == 1 and "(" not in n]
        st["d_fields"], st["export_names"] = d_fields, export_names
        ref = self._first_reference(res, runner, d_fields, st["base"], export_names, cases, st["new_idents"], run,
                                    st["rules"])
        run.reference_candidates = ref.candidates
        self._timed(res, "D", t0)
        st["ref"] = ref

    def s_e(self, st: Any, runner: StepRunner) -> None:
        """E tests: render, nop / reference runs, E4 pin check, E1 setup fixes, E3 arbitration, regression."""
        res = st["attempt"]
        res.stage = "E"
        t0 = time.monotonic()
        cases, ref, tests = self._settle(res, runner, st["idea"], st["rules"], st["cases"], st["ref"], st["d_fields"],
                                         st["base"], st["export_names"], st["new_idents"], st["idea_run"], st["pack"])
        self._timed(res, "E", t0)
        st["cases"], st["ref"], st["tests"] = cases, ref, tests

    def s_f(self, st: Any, runner: StepRunner) -> None:
        """F wrong patches, with gap fills."""
        res = st["attempt"]
        res.stage = "F"
        t0 = time.monotonic()
        wrong, cases, ref, tests = self._wrong(res, runner, st["idea"], st["rules"], st["cases"], st["ref"],
                                               st["d_fields"], st["base"], st["export_names"], st["new_idents"],
                                               st["idea_run"], st["pack"], st["api_view"], st["tests"])
        self._timed(res, "F", t0)
        st["wrong"], st["cases"], st["ref"], st["tests"] = wrong, cases, ref, tests

    def s_c4(self, st: Any) -> None:
        """C4 (code only): the instruction from the final cases, and its leak check."""
        res, idea, cell = st["attempt"], st["idea"], st["brief"]["cell"]
        res.stage = "contract"
        instruction = render_instruction(idea=idea, api=st["api"], rules=st["rules"], cases=st["cases"], repo=self.repo,
                                         adapter=self.adapter, task_type=cell["task_type"])
        st["instruction"] = instruction
        leaks = checks.instruction_leaks(instruction)
        if leaks:
            raise IdeaFailed("C4", "; ".join(leaks[:3]))

    def s_contract(self, st: Any) -> None:
        """Contract (code only): write it, then load it with the normal loader."""
        res, idea, brief, run = st["attempt"], st["idea"], st["brief"], st["idea_run"]
        api, rules, cases, ref, tests, wrong = st["api"], st["rules"], st["cases"], st["ref"], st["tests"], st["wrong"]
        instruction = st["instruction"]
        cdir = self.contracts_out / idea.name
        if cdir.exists():
            raise IdeaFailed("contract", f"{cdir} already exists")
        nop = self._local(res, "nop", b"", tests)
        guards = {c.test_name for c in cases if c.kind == "guard"} & nop.passing()
        entries = [w.contract_entry(tests) for w in wrong]
        local_data = {"idea": idea.model_dump(), "backups": [i for i in res.ideas[1:MAX_IDEAS]], "api": st["api_view"],
                      "rules": st["rules_view"], "cases": [c.as_dict() for c in cases],
                      "arbitrations": run.arbitrations, "gap_fills": run.gap_fills, "dropped_cases": run.dropped,
                      "setup_fixes": run.setup_fixes, "reclassified_as_guard": run.reclassified,
                      "wrong_patches": [{k: v for k, v in e.items() if k != "patch"} | {"kind": w.kind}
                                        for e, w in zip(entries, wrong)],
                      "mutants_tried": run.mutants, "pack": res.pack,
                      "tuning": self.tuning.as_dict(),
                      "patterns": {k: v.model_dump() for k, v in self._patterns.items()},
                      "step3c": {"deduped": run.deduped, "boundary_by_code": run.boundary_by_code,
                                 "pin_repairs": run.pin_repairs, "replaced": run.replaced},
                      "provenance": {"run_id": self.drafter.run_id, "attempt_id": res.attempt_id,
                                     "chain": self.drafter.chain_names}}
        write_contract(cdir, idea=idea, rules=rules, repo=self.repo, brief=brief, instruction=instruction,
                       ref_patch=ref.patch, tests=tests, wrong=entries, has_guards=bool(guards),
                       provenance=f"local flow, run {self.drafter.run_id}, attempt {res.attempt_id}",
                       local_data=local_data, changed_lines=ref.size)
        (cdir / "generation.json").write_text(json.dumps(
            {"run_id": self.drafter.run_id, "attempt_id": res.attempt_id, "flow": "local", "brief": brief,
             "new_public_names": idea.new_names, "touch_points": idea.anchors}, indent=2, sort_keys=True) + "\n",
            encoding="utf-8", newline="\n")
        res.contract_dir = cdir.as_posix()
        st["contract_dir"] = cdir
        try:
            load_contract(cdir)
        except RepoForgeError as exc:
            raise IdeaFailed("contract", f"generated contract does not load: {exc.message} {exc.details}") from None

    def s_build(self, st: Any) -> bool:
        """G build (unchanged factory). Returns True when the attempt ends here (validation is off)."""
        from repoforge.packaging.builder import build_package

        res = st["attempt"]
        res.stage = "G-build"
        t0 = time.monotonic()
        try:
            built = build_package(st["contract_dir"], self.tasks_out, self.data_dir, clone=self.clone)
        except RepoForgeError as exc:
            self._timed(res, "G-build", t0)
            raise IdeaFailed("G-build", f"{exc.code}: {exc.message} {json.dumps(exc.details, default=str)[:600]}") from None
        self._timed(res, "G-build", t0)
        res.package_dir = built.package_dir.as_posix()
        st["package_dir"] = built.package_dir
        if not self.validate:
            res.verdict, res.stage = "BUILT", "G-build"
            st["outcome"] = "success"
            return True
        return False

    def s_validate(self, st: Any) -> None:
        """G validate (unchanged factory: Harbor oracle, nop, wrong patches, oracle repeat)."""
        from repoforge.packaging.validate import validate_package

        res = st["attempt"]
        res.stage = "G-validate"
        t0 = time.monotonic()
        report = validate_package(st["package_dir"], self.evidence, self.data_dir)
        self._timed(res, "G-validate", t0)
        res.validation = {k: report[k] for k in ("verdict", "reasons", "evidence_dir", "validation_id",
                                                  "total_wall_seconds")}
        res.validation["runs"] = [{"label": x["label"], "reward": x["reward"].get("reward"), "checks": x["checks"]}
                                  for x in report["runs"]]
        res.verdict = report["verdict"]
        res.reasons += report["reasons"]
        if res.verdict != "ACCEPTED":
            raise IdeaFailed("G-validate", "; ".join(report["reasons"])[:800] or res.verdict)
        st["outcome"] = "success"

    def restore_ctx(self, st: dict[str, Any], runner: StepRunner) -> None:
        """After a checkpoint restore past C3: rebuild what C3 left on the flow (patterns, replaced pairs, and the
        context C3b-one needs, including the guard rule a change cell adds)."""
        self._patterns = dict(st.get("patterns") or {})
        self._replaced = set(st.get("replaced") or set())
        self._baseline_pass = st.get("baseline_pass")
        if "rules" not in st or "api" not in st or "cases" not in st:
            self._ctx = {}
            return
        rules = st["rules"]
        self._ctx = {"idea": st["idea"], "api": st["api_view"], "rules": {r.id: r for r in rules.rules},
                     "pack": st["pack"], "run": st["idea_run"], "res": st["attempt"], "runner": runner,
                     "api_draft": st["api"], "rules_draft": rules, "anchors": st["anchors"]}
        if self.tuning.structured_cases and st["brief"]["cell"]["task_type"] == "change":
            idea = st["idea"]
            changed = idea.changed_names or [n.partition("(")[0] for n in idea.new_names]
            self._ctx["rules"]["*"] = _guard_rule_obj(_guard_rule(changed))

    # -- C3 structured (Step 3c Stages 1-2) ------------------------------------------------------

    def _c3_structured(self, res: LocalAttempt, runner: StepRunner, idea: Idea, api_view: list[dict[str, Any]],
                       rules: RulesDraft, rules_view: list[dict[str, Any]], cell: dict[str, Any], pack: ContextPack,
                       run: IdeaRun) -> list[Case]:
        targets = idea.new_names + idea.changed_names
        rule_text = {r.id: f"given {r.given}, when {r.when}, then {r.then}" for r in rules.rules}
        plan: list[tuple[str, dict[str, Any], list[str]]] = [
            (r.id, r.model_dump(), required_kinds(r.kind, len(rules.rules))) for r in rules.rules]
        if cell["task_type"] == "change":
            changed = idea.changed_names or [n.partition("(")[0] for n in idea.new_names]
            guard_rule = _guard_rule(changed)
            self._ctx["rules"]["*"] = _guard_rule_obj(guard_rule)
            plan.append(("*", guard_rule, ["guard", "guard"]))
        cases: list[Case] = []
        counters: dict[str, dict[str, int]] = {}
        for rid, rdict, kinds in plan:
            guards = rid == "*"
            new = [] if guards else idea.new_names
            r = runner.run("C3a-pattern", {"idea": idea.model_dump(), "api": api_view, "rules": rules_view, "rule": rdict,
                                           "api_facts": pack.api_facts, "style_examples": pack.style_examples,
                                           "example": self._ex(EXAMPLE_PATTERN)}, PatternDraft,
                           lambda d, rid=rid, new=new: pattern_problems(d.pattern, rid, self.adapter, self.pkg,
                                                                        pack.importable, new, self.pin_names, targets),
                           gap=f"{idea.name}/{rid}/pattern")
            if not r.ok:
                raise IdeaFailed("C3", f"{'guards' if guards else rid} pattern: {r.error}")
            pat: CallPattern = r.value.pattern
            self._patterns[rid] = pat
            uniq = list(dict.fromkeys(kinds))

            def check_values(d: ValuesDraft, pat: CallPattern = pat, rid: str = rid, uniq: list[str] = uniq,
                             new: list[str] = new, guards: bool = guards) -> list[str]:
                vals = dedupe(d.cases)[0] if self.tuning.case_repair else d.cases
                p = values_problems(vals, pat, rid, uniq, self.adapter, self.pkg, pack.importable, new, self.pin_names,
                                    targets)
                if not self.tuning.case_repair and len(dedupe(d.cases)[0]) != len(d.cases):
                    p.append("two cases have exactly the same input; every case must test something different")
                if guards and len(vals) < 2:
                    p.append("write at least 2 guard cases with different inputs")
                return p

            r = runner.run("C3b-values", {"idea": idea.model_dump(), "api": api_view, "rules": rules_view, "rule": rdict,
                                          "pattern": pat.model_dump(), "required_kinds": kinds,
                                          "api_facts": pack.api_facts, "example": self._ex(EXAMPLE_VALUES)},
                           ValuesDraft, check_values, gap=f"{idea.name}/{rid}/values")
            if not r.ok:
                raise IdeaFailed("C3", f"{'guards' if guards else rid} values: {r.error}")
            vals = r.value.cases
            if self.tuning.case_repair:
                vals, dropped = dedupe(vals)
                run.deduped += len(dropped)
            if self.tuning.boundary_by_code and not guards:
                vals += self._boundary_by_code(runner, idea, rid, rdict, pat, vals, rule_text[rid], pack, targets, run)
            items = [render_item(pat, v) for v in vals]
            made = make_cases(rid, items, counters.setdefault(rid, {}), origin="C3b-guards" if guards else "C3b")
            for c, v in zip(made, vals):
                c.slots = v.slots
            cases += made
        assign_visibility(cases)
        if self.tuning.case_repair:
            self._pin_check(res, runner, idea, cases, run)
        return cases

    def _boundary_by_code(self, runner: StepRunner, idea: Idea, rid: str, rdict: dict[str, Any], pat: CallPattern,
                          vals: list[CaseValues], rule_text: str, pack: ContextPack, targets: list[str],
                          run: IdeaRun) -> list[CaseValues]:
        normal = next((v for v in vals if v.kind == "normal"), None)
        if normal is None:
            return []
        inputs = boundary_inputs(normal, rule_text, vals)
        if not inputs:
            return []

        def check(d: FillDraft) -> list[str]:
            if len(d.expected) != len(inputs):
                return [f"give exactly {len(inputs)} expected results, one per input, in order"]
            got = [CaseValues(kind="boundary", slots=s, expected=e, why="boundary input chosen by code")
                   for s, e in zip(inputs, d.expected)]
            return values_problems(got, pat, rid, ["boundary"], self.adapter, self.pkg, pack.importable, idea.new_names,
                                   self.pin_names, targets, exact_kinds=False)

        r = runner.run("C3b-fill", {"rule": rdict, "pattern": pat.model_dump(), "inputs": inputs,
                                    "example": self._ex(EXAMPLE_FILL)}, FillDraft, check, gap=f"{idea.name}/{rid}/fill")
        if not r.ok:
            return []  # optional extra cases: a failure here costs nothing but the calls
        run.boundary_by_code += len(inputs)
        return [CaseValues(kind="boundary", slots=s, expected=e, why="boundary input chosen by code")
                for s, e in zip(inputs, r.value.expected)]

    def _one_case(self, rid: str, kind: str, problem: str, cases: list[Case]) -> tuple[CaseItem, dict[str, Any]] | None:
        """C3b-one: a single new case for (rule, kind), for a pin-check repair, an E3 replacement or a gap fill."""
        pat = self._patterns.get(rid)
        if pat is None or not self._ctx:
            return None
        idea, pack = self._ctx["idea"], self._ctx["pack"]
        runner: StepRunner = self._ctx["runner"]
        targets = idea.new_names + idea.changed_names
        have = {input_key(CaseValues(kind=c.kind, slots=c.slots, expected={"kind": "returns", "value": None}))
                for c in cases if c.rule == rid and c.slots is not None}

        def check(d: OneValues) -> list[str]:
            p = values_problems([d.case], pat, rid, [kind], self.adapter, self.pkg, pack.importable,
                                [] if rid == "*" else idea.new_names, self.pin_names, targets)
            if input_key(d.case) in have:
                p.append("this input is already used by another case; choose a different input")
            return p

        rule = self._ctx["rules"].get(rid)
        r = runner.run("C3b-one", {"idea": idea.model_dump(), "api": self._ctx["api"],
                                   "rule": rule.model_dump() if rule is not None else {"id": rid},
                                   "pattern": pat.model_dump(), "kind": kind, "problem": problem,
                                   "existing_cases": [c.as_dict() for c in cases if c.rule == rid],
                                   "api_facts": pack.api_facts, "example": self._ex(EXAMPLE_ONE_VALUES)},
                       OneValues, check, gap=f"{idea.name}/{rid}/one")
        if not r.ok:
            return None
        return render_item(pat, r.value.case), r.value.case.slots

    def _pin_check(self, res: LocalAttempt, runner: StepRunner, idea: Idea, cases: list[Case], run: IdeaRun) -> None:
        """Stage 2.2: right after C3b, run every case at the pin. A behaviour case that already passes there
        (a TypeError the pin also raises, for example) or a guard that fails there goes back to C3b alone with
        that reason, at most twice; after that it is left for E's checks (drop, under E3's limits)."""
        tries: dict[str, int] = {}
        for rnd in range(3):
            tests = render_module(cases, self.adapter, self.pkg, self._ctx["pack"].importable,
                                  checks._new_idents(idea.new_names), title=idea.title)
            nop = self._local(res, f"pin-check-{rnd}", b"", tests)
            if nop.collection_errors or not nop.tests:
                return  # E2 reports a module that does not collect
            bad = []
            for c in cases:
                st = nop.tests.get(c.test_name, ("MISSING", None, ""))
                if c.kind == "guard" and st[0] != "PASSED":
                    bad.append((c, f"this guard fails with the current code ({(st[2] or '')[:200]}); a guard must "
                                   "describe what the library does today"))
                elif c.kind != "guard" and st[0] == "PASSED":
                    bad.append((c, "this case already passes with the current code, so it does not test the new "
                                   "behaviour (for an exception, give a message fragment that only the NEW code produces)"))
            bad = [(c, why) for c, why in bad if tries.get(c.id, 0) < 2]
            if not bad:
                break
            for c, why in bad:
                tries[c.id] = tries.get(c.id, 0) + 1
                got = self._one_case(c.rule, c.kind, why, cases)
                run.pin_repairs.append({"case": c.id, "why": why[:120], "try": tries[c.id], "repaired": bool(got)})
                if got:
                    c.item, c.slots, c.origin = got[0], got[1], "pin-repair"
        for c in cases:
            c.visibility = "hidden"
        assign_visibility(cases)

    def _ex(self, example: Any) -> Any:
        """Worked examples are written for a placeholder package `pkg`; show them with the real name."""
        return json.loads(json.dumps(example).replace("pkg.", f"{self.pkg}.").replace("src/pkg/",
                                                                                      f"src/{self.pkg}/"))

    def _callees(self, anchors: list[Anchor]) -> str:
        seen: set[str] = {a.id for a in anchors}
        parts = []
        for a in anchors:
            for cid, src in callee_sources(self.clone, self.repo.commit, a, self.pkg):
                if cid not in seen:
                    seen.add(cid)
                    parts.append(f"### {cid} (called by {a.symbol}; may need to change too)\n```python\n{src}\n```")
        return ("\n\n" + "\n\n".join(parts)) if parts else ""

    def _init_header(self) -> str:
        from repoforge.generation.study import show

        init = f"{self.adapter.source_root}/{self.adapter.module}/__init__.py"
        text = show(self.clone, self.repo.commit, init)
        return f"\n\n### {init} (how the package exports names)\n```python\n{text[:3000]}\n```"

    def _reference(self, res: LocalAttempt, runner: StepRunner, d_fields: dict[str, Any], base: Path,
                   export_names: list[str], cases: list[Case], new_idents: set[str], feedback: str | None) -> RefResult:
        public = [c for c in cases if c.visibility == "public"]
        fields = {**d_fields, "public_cases": [c.as_dict() for c in public], "feedback": feedback}
        t = self.tuning
        if t.repair_from_best or t.body_only_reference or t.visible_feedback:
            sk = self._skeleton(base, public) if t.body_only_reference else None
            ref = draft_reference_v2(runner=runner, fields=fields, base=base, editable=self.editable,
                                     export_names=export_names, public=public, checker=self.checker,
                                     adapter=self.adapter, pkg=self.pkg, importable=checks_importable(self.study),
                                     new_idents=new_idents, pin_names=self.pin_names,
                                     label=f"{res.attempt_id}-{res.task_id}", best_of=t.reference_best_of,
                                     skeleton=sk, show_whitespace=t.visible_feedback)
            res.stage_seconds["d_skeleton"] = res.stage_seconds.get("d_skeleton", 0) + (1 if sk is not None else 0)
            res.stage_seconds["d_drafts"] = res.stage_seconds.get("d_drafts", 0) + 1
        else:
            ref = draft_reference(runner=runner, fields=fields, base=base, editable=self.editable,
                                  export_names=export_names, public=public, checker=self.checker, adapter=self.adapter,
                                  pkg=self.pkg, importable=checks_importable(self.study), new_idents=new_idents,
                                  pin_names=self.pin_names, label=f"{res.attempt_id}-{res.task_id}",
                                  best_of=t.reference_best_of)
        self._last_ref = ref
        if not ref.ok:
            raise IdeaFailed("D", f"no reference passes every public case: {ref.error[:600]}")
        return ref

    def _skeleton(self, base: Path, public: list[Case]) -> Skeleton | None:
        api, anchors, rules = self._ctx.get("api_draft"), self._ctx.get("anchors") or [], self._ctx.get("rules_draft")
        if api is None or rules is None:
            return None
        return plan_skeleton(api, base, self.study, [a.path for a in anchors], [a.symbol for a in anchors],
                             [f"{r.id}: given {r.given}, when {r.when}, then {r.then}" for r in rules.rules],
                             [_example(c) for c in public])

    def _first_reference(self, res: LocalAttempt, runner: StepRunner, d_fields: dict[str, Any], base: Path,
                         export_names: list[str], cases: list[Case], new_idents: set[str], run: IdeaRun,
                         rules: RulesDraft) -> RefResult:
        """D. When every candidate stalls on the same public cases (same actual result round after round),
        the cases may be what is wrong: arbitrate them once, as in E3 and under the same limits, then
        re-draft. Arbitration never sees hidden cases; the implementer still sees public cases only."""
        try:
            return self._reference(res, runner, d_fields, base, export_names, cases, new_idents, None)
        except IdeaFailed:
            stuck = getattr(self, "_last_ref", None)
            if stuck is None or not stuck.stuck:
                raise
        total, required = len(cases), {(c.rule, c.kind) for c in cases}
        rule_text = {r.id: f"{r.id} ({r.kind}): given {r.given}, when {r.when}, then {r.then}" for r in rules.rules}
        changed = False
        for cid, info in sorted(stuck.stuck.items()):
            c = next((x for x in cases if x.id == cid), None)
            if c is None:
                continue
            arb = self._arbitrate(runner, c, rule_text.get(c.rule, ""), info["actual"])
            entry = {"case": c.id, "rule": c.rule, "stage": "D", "verdict": arb.verdict if arb else "no-answer",
                     "reason": arb.reason if arb else "", "actual": info["actual"][:300]}
            run.arbitrations.append(entry)
            _capture.record("E3.arbitration", **{k: v for k, v in entry.items() if k != "type"})
            if arb is None or arb.verdict == "case_ambiguous":
                self._drop(run, cases, c, "arbitration at D: ambiguous", total, required)
                entry["action"] = "dropped"
                changed = True
            elif arb.verdict == "case_contradicts_rule":
                problem = self._fixed_expect_problem(c, arb.corrected_expect, rule_text.get(c.rule, ""))
                if problem:
                    self._drop(run, cases, c, f"arbitration at D (b) rejected: {problem}", total, required)
                    entry["action"] = f"dropped ((b) check failed: {problem})"
                else:
                    entry["action"] = (f"expectation corrected: {c.item.expect.model_dump(exclude_none=True)} -> "
                                       f"{arb.corrected_expect.model_dump(exclude_none=True)}")  # type: ignore[union-attr]
                    c.item = c.item.model_copy(update={"expect": arb.corrected_expect})
                    c.origin = "arbitration-fixed"
                changed = True
            else:
                entry["action"] = "kept: the arbiter judged the reference wrong"
        if not changed:
            raise IdeaFailed("D", f"no reference passes every public case; arbitration kept the cases: "
                                  f"{stuck.error[:500]}")
        for c in cases:
            if c.visibility == "public":
                c.visibility = "hidden"
        assign_visibility(cases)
        run.d_reruns += 1
        return self._reference(res, runner, d_fields, base, export_names, cases, new_idents, None)

    # -- E ------------------------------------------------------------------------------------

    def _drop(self, run: IdeaRun, cases: list[Case], case: Case, why: str, total: int, required: set[tuple[str, str]]) -> None:
        left = [c for c in cases if c is not case]
        over = len(run.dropped) + 1 > math.floor(DROP_SHARE * total)
        uncovered = (case.rule, case.kind) in required and not any((c.rule, c.kind) == (case.rule, case.kind) for c in left)
        if (over or uncovered) and self.tuning.case_repair and (case.rule, case.kind) not in self._replaced:
            # Stage 2.3: one replacement for this (rule, kind) before the idea is rejected; limits unchanged
            self._replaced.add((case.rule, case.kind))
            got = self._one_case(case.rule, case.kind, f"case {case.id} had to be dropped ({why}); write a different "
                                 f"case of kind {case.kind} that pins the rule", cases)
            run.replaced.append({"case": case.id, "why": why, "replaced": bool(got)})
            if got:
                case.item, case.slots, case.origin = got[0], got[1], "replaced"
                return
        if len(run.dropped) + 1 > math.floor(DROP_SHARE * total):
            raise IdeaFailed("E3", f"dropping {case.id} ({why}) would drop more than {int(DROP_SHARE * 100)}% of "
                                   f"{total} cases")
        left = [c for c in cases if c is not case]
        if (case.rule, case.kind) in required and not any((c.rule, c.kind) == (case.rule, case.kind) for c in left):
            raise IdeaFailed("E3", f"dropping {case.id} ({why}) would leave ({case.rule}, {case.kind}) uncovered")
        cases.remove(case)
        run.dropped.append({"case": case.id, "why": why})
        _capture.record("E.case_dropped", case=case.id, why=why)

    def _settle(self, res: LocalAttempt, runner: StepRunner, idea: Idea, rules: RulesDraft, cases: list[Case],
                ref: RefResult, d_fields: dict[str, Any], base: Path, export_names: list[str], new_idents: set[str],
                run: IdeaRun, pack: ContextPack) -> tuple[list[Case], RefResult, str]:
        total = len(cases)
        required = {(c.rule, c.kind) for c in cases}
        rule_text = {r.id: f"{r.id} ({r.kind}): given {r.given}, when {r.when}, then {r.then}" for r in rules.rules}
        fixed_setup: set[str] = set()
        regression_feedback_used = False
        for _round in range(12):
            _gate.substep("round", {"loop": "E-settle", "round": _round + 1, "cases": len(cases)})  # debug session only
            tests = render_module(cases, self.adapter, self.pkg, pack.importable, new_idents, title=idea.title)
            nop = self._local(res, "nop", b"", tests)
            refrun = self._local(res, "reference", ref.patch, tests)
            if nop.collection_errors or not nop.tests:
                raise IdeaFailed("E2", "the rendered test module does not collect at the pin: "
                                       + "; ".join(nop.collection_errors[:2]) + nop.output_tail[-400:])
            if refrun.collection_errors or not refrun.applied:
                raise IdeaFailed("E2", "with the reference the test module does not collect: "
                                       + "; ".join(refrun.collection_errors[:2]))
            changed = False
            for c in list(cases):
                st = nop.tests.get(c.test_name, ("MISSING", None, "not in report"))
                if c.kind == "guard":
                    if st[0] != "PASSED":
                        self._drop(run, cases, c, f"guard fails at the pin: {st[2][:160]}", total, required - {("*", "guard")})
                        changed = True
                    continue
                if st[0] == "PASSED":  # E4: a behaviour test that already passes at the pin
                    if UNCHANGED.search(rule_text.get(c.rule, "")):
                        c.kind, c.rule = "guard", "*"
                        run.reclassified.append(c.id)
                    else:
                        self._drop(run, cases, c, "passes at the pin but its rule describes new behaviour", total,
                                   required)
                    changed = True
                elif st[1] not in NOP_OK:  # crashes for another reason: its setup is broken (E1 repair)
                    if c.id in fixed_setup:
                        self._drop(run, cases, c, f"setup still broken at the pin: {st[2][:160]}", total, required)
                    else:
                        self._fix_setup(runner, c, st[2], pack, idea)
                        fixed_setup.add(c.id)
                        run.setup_fixes.append(c.id)
                    changed = True
            if changed:
                continue
            fails = [c for c in cases if refrun.tests.get(c.test_name, ("MISSING",))[0] != "PASSED"]
            if not fails:
                lost = self._regression_lost(res, ref.patch)
                if not lost:
                    return cases, ref, tests
                if regression_feedback_used or run.d_reruns >= MAX_D_RERUNS:
                    raise IdeaFailed("E2", f"the reference breaks {len(lost)} existing test(s): {sorted(lost)[:6]}")
                regression_feedback_used = True
                run.d_reruns += 1
                ref = self._reference(res, runner, d_fields, base, export_names, cases, new_idents,
                                      "Your previous implementation broke these existing tests of the repository "
                                      "(keep existing behaviour unchanged):\n"
                                      + "\n".join(f"- {n}: {t[2][:200]}" for n, t in sorted(lost.items())[:8]))
                continue
            hidden_feedback: list[str] = []
            for c in fails:
                st = refrun.tests.get(c.test_name, ("MISSING", None, "missing"))
                arb = self._arbitrate(runner, c, rule_text.get(c.rule, "existing behaviour must not change"), st[2])
                entry = {"case": c.id, "rule": c.rule, "verdict": arb.verdict if arb else "no-answer",
                         "reason": arb.reason if arb else "", "actual": st[2][:300]}
                if arb is None or arb.verdict == "case_ambiguous":
                    self._drop(run, cases, c, "arbitration: ambiguous", total, required)
                    entry["action"] = "dropped"
                elif arb.verdict == "case_contradicts_rule":
                    problem = self._fixed_expect_problem(c, arb.corrected_expect, rule_text.get(c.rule, ""))
                    if problem:
                        self._drop(run, cases, c, f"arbitration (b) rejected: {problem}", total, required)
                        entry["action"] = f"dropped ((b) check failed: {problem})"
                    else:
                        entry["action"] = f"expectation corrected: {c.item.expect.model_dump(exclude_none=True)} -> " \
                                          f"{arb.corrected_expect.model_dump(exclude_none=True)}"  # type: ignore[union-attr]
                        c.item = c.item.model_copy(update={"expect": arb.corrected_expect})
                        c.origin = "arbitration-fixed"
                else:
                    hidden_feedback.append(f"- rule {c.rule}: an implementation following the rules must handle this "
                                           f"input correctly: {json.dumps(c.brief(), ensure_ascii=False)}")
                    entry["action"] = "reference re-drafted with hidden feedback (input and rule only)"
                run.arbitrations.append(entry)
                _capture.record("E3.arbitration", **{k: v for k, v in entry.items() if k != "type"})
            if hidden_feedback:
                if run.d_reruns >= MAX_D_RERUNS:
                    raise IdeaFailed("E3", f"the reference still fails {len(hidden_feedback)} case(s) the arbiter "
                                           f"judged correct after {MAX_D_RERUNS} re-drafts")
                run.d_reruns += 1
                ref = self._reference(res, runner, d_fields, base, export_names, cases, new_idents,
                                      "Your previous implementation was wrong for these inputs (each must behave as "
                                      "its rule says):\n" + "\n".join(hidden_feedback))
        raise IdeaFailed("E", "tests did not settle after 12 rounds")

    def _fix_setup(self, runner: StepRunner, c: Case, failure: str, pack: ContextPack, idea: Idea) -> None:
        def check(fix: SetupFix) -> list[str]:
            trial = Case(c.id, c.rule, c.kind, c.visibility, c.item.model_copy(update={
                "setup": fix.setup, **({"command": fix.command} if fix.command else {})}))
            return case_problems(trial, self.adapter, self.pkg, pack.importable, idea.new_names, self.pin_names,
                                 self.adapter.test_import_roots)

        r = runner.run("E1-setup", {"case": c.as_dict(), "failure": failure[:800], "api_facts": pack.api_facts},
                       SetupFix, check, gap=c.id)
        if r.ok:
            c.item = c.item.model_copy(update={"setup": r.value.setup,
                                               **({"command": r.value.command} if r.value.command else {})})

    def _arbitrate(self, runner: StepRunner, c: Case, rule: str, actual: str) -> Arbitration | None:
        e = c.item.expect.model_dump(exclude_none=True)

        def check(a: Arbitration) -> list[str]:
            if a.verdict == "case_contradicts_rule" and a.corrected_expect is None:
                return ["case_contradicts_rule needs corrected_expect"]
            return []

        r = runner.run("E3-arbitrate", {"rule": rule, "case": c.brief() | {"why": c.item.why}, "expected": e,
                                        "actual": actual[:600]}, Arbitration, check, gap=c.id, best_of=ARBITERS)
        if not r.ok:
            return None
        # majority of the samples (a single local-model verdict can contradict its own reason); ties keep
        # the order implementation_wrong > case_contradicts_rule > case_ambiguous, the least destructive first
        votes = [a for a, _ in r.passing]
        order = ["implementation_wrong", "case_contradicts_rule", "case_ambiguous"]
        best = max(order, key=lambda v: (sum(a.verdict == v for a in votes), -order.index(v)))
        return next(a for a in votes if a.verdict == best)

    @staticmethod
    def _fixed_expect_problem(c: Case, new: Expect | None, rule: str) -> str | None:
        """(b) is allowed only when the corrected expectation is backed by the rule text's own literals."""
        if new is None:
            return "no corrected expectation"
        lits = rule_literals(rule)
        if c.item.type == "call":
            if new.value is not None:
                v = new.value.strip()
                if v.strip("'\"") not in lits and v not in lits:
                    return f"the corrected value {v} is not stated in the rule"
            elif new.raises:
                if new.raises.split(".")[-1] not in rule:
                    return f"the corrected exception {new.raises} is not named in the rule"
                if new.match and new.match not in rule:
                    return f"the corrected message fragment {new.match!r} is not in the rule"
            else:
                return "the corrected expectation is empty"
        else:
            for frag in new.output_contains or []:
                if frag not in rule:
                    return f"the corrected output fragment {frag!r} is not in the rule"
            if new.exit_code is not None and str(new.exit_code) not in lits and new.exit_code != c.item.expect.exit_code:
                return f"the corrected exit code {new.exit_code} is not stated in the rule"
        return None

    def _regression_lost(self, res: LocalAttempt, patch: bytes) -> dict[str, Any]:
        t0 = time.monotonic()
        if self._baseline_pass is None:
            base = self.checker.regression("baseline", b"")
            if base.collection_errors or not base.tests:
                raise IdeaFailed("E2", f"baseline regression run failed: {base.collection_errors[:2]}")
            self._baseline_pass = base.passing()
        run = self.checker.regression(f"{res.attempt_id}-regression", patch)
        res.local_runs.append({**run.summary(), "not_passed": sorted(run.failing())[:30]})
        res.stage_seconds["local_runs"] = round(res.stage_seconds.get("local_runs", 0) + time.monotonic() - t0, 1)
        return {n: run.tests.get(n, ("MISSING", None, "missing")) for n in sorted(self._baseline_pass)
                if run.tests.get(n, ("MISSING",))[0] != "PASSED"}

    # -- F ------------------------------------------------------------------------------------

    def _wrong(self, res: LocalAttempt, runner: StepRunner, idea: Idea, rules: RulesDraft, cases: list[Case],
               ref: RefResult, d_fields: dict[str, Any], base: Path, export_names: list[str], new_idents: set[str],
               run: IdeaRun, pack: ContextPack, api_view: list[dict[str, Any]], tests: str
               ) -> tuple[list[WrongPatch], list[Case], RefResult, str]:
        assert ref.tree is not None
        caught: list[WrongPatch] = []
        survivors: list[tuple[Any, WrongPatch]] = []
        plan = [(r, 0) for r in rules.rules] + ([(rules.rules[0], 1)] if len(rules.rules) == 1 else [])
        src = reference_source(ref.tree)
        for rule, cand in plan:
            wp, status, _ = targeted(runner=runner, rule=rule, other_rules=[x for x in rules.rules if x.id != rule.id],
                                     ref_tree=ref.tree, ref_patch=ref.patch, ref_source=src, editable=self.editable,
                                     checker=self.checker, tests=tests, label=f"{res.attempt_id}-{idea.name}",
                                     candidate=cand)
            if status == "caught" and wp:
                caught.append(wp)
            elif status == "survived" and wp:
                survivors.append((rule, wp))
            run.wrong.append({"rule": rule.id, "candidate": cand, "status": status,
                              "mistake": wp.breaks if wp else None})
            _capture.record("F1.targeted", rule=rule.id, candidate=cand, status=status,
                            mistake=wp.breaks if wp else None)
        fills = 0
        while survivors and fills < MAX_GAP_FILLS:
            fills += 1
            rule, wp = survivors.pop(0)
            existing = [c.as_dict() for c in cases if c.rule == rule.id]
            kinds = required_kinds(rule.kind, len(rules.rules))

            def check(d: OneCase, rid: str = rule.id, ks: list[str] = kinds) -> list[str]:
                p = cases_problems([d.case], rid, [d.case.kind], self.adapter, self.study, pack.importable,
                                   idea.new_names, targets=idea.new_names + idea.changed_names)
                if d.case.kind not in ks:
                    p.append(f"kind must be one of {ks}")
                return p

            if self.tuning.structured_cases and rule.id in self._patterns:
                kind = "boundary" if "boundary" in kinds else kinds[0]
                got = self._one_case(rule.id, kind, f"a careless implementation passes every existing case: "
                                     f"{wp.breaks}", cases)
                r = type("R", (), {"ok": bool(got), "value": type("V", (), {"case": got[0] if got else None})()})()
            else:
                got = None
                r = runner.run("C3-gap", {"idea": idea.model_dump(), "api": api_view, "rule": rule.model_dump(),
                                          "existing_cases": existing, "api_facts": pack.api_facts,
                                          "example": self._ex(EXAMPLE_ONE_CASE)}, OneCase, check,
                               gap=f"{idea.name}/{rule.id}/gap")
            entry: dict[str, Any] = {"round": fills, "rule": rule.id, "ok": r.ok}
            if r.ok:
                counter = {k: sum(1 for c in cases if c.rule == rule.id and c.kind == k) for k in {r.value.case.kind}}
                new = make_cases(rule.id, [r.value.case], counter, origin="gap-fill")[0]
                if got:
                    new.slots = got[1]
                cases.append(new)
                entry["case"] = new.id
                cases, ref, tests = self._settle(res, runner, idea, rules, cases, ref, d_fields, base, export_names,
                                                 new_idents, run, pack)
                again = self._local(res, f"gap-{rule.id}", wp.patch, tests)
                fails = sorted(n for n, t in again.failing().items() if t[1] == "ASSERTION")
                entry["now_caught"] = bool(fails)
                if fails and not again.collection_errors:
                    wp.failing = fails
                    caught.append(wp)
            run.gap_fills.append(entry)
        # a gap fill may have re-drafted the reference or changed the tests: re-verify every targeted patch
        # against the FINAL tests and record its failing tests from that run
        still: list[WrongPatch] = []
        for w in caught:
            again = self._local(res, f"recheck-{w.rule}", w.patch, tests)
            fails = sorted(n for n, t in again.failing().items() if t[1] == "ASSERTION")
            if again.applied and not again.collection_errors and fails:
                w.failing = fails
                still.append(w)
        caught = still
        targeted_n = len(caught)
        mech, log = mechanical(ref_tree=ref.tree, checker=self.checker, tests=tests,
                               label=f"{res.attempt_id}-{idea.name}")
        run.mutants = log
        _capture.decision("F2.mechanical", candidates=log, chosen=[getattr(w, "id", None) or getattr(w, "breaks", None) for w in mech], why="mechanical mutants of the reference; kept when a feature test fails")
        if targeted_n < 2:
            raise IdeaFailed("F", f"only {targeted_n} targeted wrong patch(es) are caught by the tests (need 2); "
                                  f"survived after gap fills: {[w.rule for _, w in survivors]}")
        if not mech:
            raise IdeaFailed("F", f"no mechanical mutant fails a feature test ({len(log)} tried)")
        wrong = []
        for i, w in enumerate(caught + mech, 1):
            w.id = f"w{i}-{w.kind}-{w.rule.lower().replace('*', 'any')}"
            wrong.append(w)
        return wrong, cases, ref, tests


def _guard_rule(changed: list[str]) -> dict[str, str]:
    """The pseudo-rule structured C3 uses for a change cell's guard cases."""
    return {"id": "*", "kind": "guard", "given": "existing behaviour of " + ", ".join(changed),
            "when": "it is used WITHOUT the new feature (no new names, parameters or values)",
            "then": "the result is exactly what the library returns today"}


def _guard_rule_obj(guard_rule: dict[str, str]) -> Any:
    """What C3b-one reads for rule '*': an object whose ``model_dump()`` is the guard rule."""
    return type("G", (), {"model_dump": staticmethod(lambda g=guard_rule: g)})()


def checks_importable(study: dict[str, Any]) -> dict[str, list[str]]:
    return {k: sorted(v) for k, v in checks.pin_import_names(study).items()}


# --- worked examples for the prompts (format only; a different task) ------------------------

EXAMPLE_IDEA = {
    "name": "range-step", "title": "Add a step to pkg.Range",
    "behaviour": "Range(min, max, step=n) accepts only values min, min+n, min+2n, ...",
    "new_names": ["pkg.types.Range(step=)"], "changed_names": [],
    "anchors": ["src/pkg/types.py::Range"], "rule_sketch": ["values not on the step grid fail with BadParameter"],
    "estimated_changed_lines": 20,
    "tags": {"task_type": "feature", "area": "types", "rule_kind": "boundary", "api_surface": "new-parameter",
             "rule_count": 1}}
EXAMPLE_API = {"items": [{"name": "pkg.types.Range", "kind": "parameter",
                          "signature": "def __init__(self, min: int | None = None, max: int | None = None, "
                                       "min_open: bool = False, max_open: bool = False, clamp: bool = False, "
                                       "step: int | None = None) -> None",
                          "summary": "step: only values min + k*step are accepted"}]}
EXAMPLE_RULES = {"rules": [{"id": "R1", "kind": "boundary", "given": "Range(0, 10, step=5)",
                            "when": "converting '7'", "then": "it raises BadParameter with a message containing "
                                                              "'7 is not a multiple of 5'"}]}
EXAMPLE_CASES = {"cases": [
    {"kind": "normal", "type": "call", "setup": "t = pkg.Range(0, 10, step=5)",
     "expr": "t.convert('5', None, None)", "expect": {"value": "5"}, "why": "a value on the grid is accepted"},
    {"kind": "invalid", "type": "call", "setup": "t = pkg.Range(0, 10, step=5)",
     "expr": "t.convert('7', None, None)", "expect": {"raises": "pkg.BadParameter", "match": "not a multiple of 5"},
     "why": "a value off the grid is rejected"},
    {"kind": "boundary", "type": "cli", "command": "@pkg.command()\n@pkg.option('--n', type=pkg.Range(0, 10, step=5))\n"
                                                   "def cli(n):\n    pkg.echo(n)", "args": ["--n", "10"],
     "expect": {"exit_code": 0, "output_contains": ["10"]}, "why": "the upper bound is on the grid"}]}
EXAMPLE_GUARDS = {"cases": [
    {"kind": "guard", "type": "call", "setup": "t = pkg.Range(0, 10)", "expr": "t.convert('7', None, None)",
     "expect": {"value": "7"}, "why": "without the new parameter Range behaves as before"}]}
EXAMPLE_ONE_CASE = {"case": EXAMPLE_CASES["cases"][1]}
EXAMPLE_PATTERN = {"pattern": {"type": "call", "setup": "t = pkg.Range(0, 10, step={step})",
                               "expr": "t.convert({value}, None, None)",
                               "slots": [{"name": "step", "meaning": "the grid step"},
                                         {"name": "value", "meaning": "the text to convert"}]}}
EXAMPLE_VALUES = {"cases": [
    {"kind": "normal", "slots": {"step": 5, "value": "5"}, "expected": {"kind": "returns", "value": 5},
     "why": "a value on the grid is accepted"},
    {"kind": "invalid", "slots": {"step": 5, "value": "7"},
     "expected": {"kind": "raises", "exception": "pkg.BadParameter", "message_fragment": "not a multiple of 5"},
     "why": "a value off the grid is rejected"},
    {"kind": "boundary", "slots": {"step": 5, "value": "10"}, "expected": {"kind": "returns", "value": 10},
     "why": "the upper bound is on the grid"}]}
EXAMPLE_ONE_VALUES = {"case": EXAMPLE_VALUES["cases"][1]}
EXAMPLE_FILL = {"expected": [{"kind": "returns", "value": 0},
                             {"kind": "raises", "exception": "pkg.BadParameter", "message_fragment": "out of range"}]}
