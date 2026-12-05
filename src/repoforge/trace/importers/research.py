"""Backfill the research track (Phases 0-3): spec-compiled pipelines, replays, blind batches, RQ1 labels, the
Phase 3 mutant study, and the model calls of the code rung.

One trace run per evidence folder (a folder is one scripted run: ``06`` tasks, ``02/replay`` calibration, ``03/B1``
blind batch, ...). Model calls (``model-calls.jsonl`` + the drafter records under ``workspace/*-drafts``) are attached
to the unit whose recorded ``prompt_sha256`` list contains the call's prompt hash; unmatched calls go to one
``<phase>-model-calls`` run.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from repoforge.trace.importers.common import Importer, read_jsonl, try_json
from repoforge.trace.importers.harbor import import_validation

RUNG = {"deterministic": "code", "binding": "code", "deterministic+search": "search", "search": "search",
        "llm": "model", "model": "model", "human-authored": "person", "unresolved": None,
        "advisor": "advisor", "bundle": "advisor"}  # Phase 5: the advisor rung, single edit or bundle

# normalised names for IR gaps and missing bindings named in free text (RQ1 labels, batch notes, dev-set notes)
GAP_KEYS: list[tuple[str, str]] = [
    (r"nargs|variadic|tuple", "nargs"), (r"option.string|decls|option strings", "option-string-check"),
    (r"callback", "callback"), (r"prompt", "prompt"), (r"float.?range|floatrange", "float-range"),
    (r"path obj|path type|filesystem|\bpath\b", "path-type"), (r"decorator", "decorator-reuse"),
    (r"parent context|ctx\.parent|parent ctx", "parent-context"), (r"unknown.option|no such option", "unknown-option-error"),
    (r"help.?option|--help", "help-option"), (r"help|render|show_default|show_envvar|metavar|usage", "help-render"),
    (r"flag_value|activation|activate|flag", "flag-activation"), (r"default_map|config", "default-map"),
    (r"envvar|env var", "envvar"), (r"count", "count-value"), (r"callable default|default.*callable", "callable-default"),
    (r"ctx\.invoke|invoke", "ctx-invoke"), (r"declaration|declare", "declare-check"), (r"merge|shared dest", "merge"),
    (r"choice", "choice"), (r"type infer|type of a multiple|convert_type", "type-inference"),
    (r"resilient", "resilient-parsing"), (r"parser|_flag_needs_value|optional.value", "parser-mechanism"),
    (r"required", "required"), (r"eager", "eager-order"), (r"deprecat", "deprecation"),
]


def gap_key(text: str | None) -> str | None:
    if not text:
        return None
    low = text.lower()
    for pat, key in GAP_KEYS:
        if re.search(pat, low):
            return key
    return "other"


def spec_info(root: Path, spec_rel: str | None) -> dict[str, Any]:
    """ops, adapter (repository) and era read from a spec file with plain regexes (no YAML dependency)."""
    if not spec_rel:
        return {"ops": [], "repo": None, "era": None, "path": None, "title": None}
    p = root / spec_rel
    if not p.is_file():
        return {"ops": [], "repo": None, "era": None, "path": None, "title": None}
    text = p.read_text(encoding="utf-8")
    ops = sorted(set(re.findall(r"^\s*-?\s*op:\s*([a-z_]+)\s*$", text, re.M)))
    repo = re.search(r"^\s*adapter:\s*(\S+)", text, re.M)
    era = re.search(r"^era:\s*['\"]?([\w.]+)", text, re.M) or re.search(r"target era ([\w.]+)", text)
    title = re.search(r"^title:\s*(.+)$", text, re.M)
    return {"ops": ops, "repo": repo.group(1) if repo else None, "era": era.group(1) if era else None, "path": p,
            "title": title.group(1).strip().strip("'\"") if title else None}


class CallRegistry:
    """prompt_sha256 -> where the call belongs (importer, unit, step, round, outcome)."""

    def __init__(self) -> None:
        self.by_sha: dict[str, list[dict[str, Any]]] = {}

    def add_llm(self, imp: Importer, unit_id: str, step: str, llm: dict[str, Any] | None, substep: str) -> None:
        if not isinstance(llm, dict):
            return
        shas = llm.get("prompt_sha256") or []
        log = [e for e in (llm.get("log") or []) if not str(e.get("outcome", "")).startswith("not sent")]
        for i, sha in enumerate(shas):
            entry = log[i] if i < len(log) else {}
            self.by_sha.setdefault(sha, []).append({"imp": imp, "unit": unit_id, "step": step, "substep": substep,
                                                    "round": entry.get("round", i + 1), "entry": entry})


def _rung_status(rung: str | None) -> str:
    return "pass" if RUNG.get(rung or "") else "fail"


class ResearchRun(Importer):
    def __init__(self, root: Path, phase: str, folder: Path, trace_root: Path | str | None, reg: CallRegistry,
                 run_id: str, val_roots: list[Path], prompt_doc: str | None = None, writer: Any = None) -> None:
        self.flow = phase
        try:
            label = folder.relative_to(root).as_posix()
        except ValueError:
            label = folder.as_posix()
        super().__init__(root, run_id, trace_root, label=label, writer=writer)
        self.folder, self.reg, self.val_roots, self.prompt_doc = folder, reg, val_roots, prompt_doc
        self.repos: set[str] = set()
        self.models: set[str] = set()
        self.seen_units: set[str] = set()

    def run_fields(self) -> dict[str, Any]:
        # What no research run saved (docs/trace/INVENTORY.md): the search's individual tries (only counts and the
        # winning hole values) and per-step timings inside a pipeline. Phase 3 also saved every prompt and answer.
        if self.w.run_id.endswith("model-calls"):
            return {"prompt_doc": self.prompt_doc, "models": sorted(self.models)}
        self.missing += ["individual search tries (only counts and the chosen fillings)",
                         "per-step timings inside a pipeline or replay"]
        return {"prompt_doc": self.prompt_doc, "models": sorted(self.models),
                "settings": {"evidence": self.label, "repos": sorted(self.repos)},
                "completeness_cap": 0.85 if self.flow == "phase3" else 0.75}

    # -- spec + compile (shared by pipelines and replays) ----------------------------------------------

    def _spec_step(self, uid: str, info: dict[str, Any], provenance: str | None) -> None:
        if info.get("path"):
            self.step(uid, "spec", "pass", rung="person" if (provenance or "human").startswith("human") else "code",
                      substep="IR spec", outputs=[self.art(info["path"], "ir")], metrics={"ops": info["ops"]})
        else:
            self.not_recorded(uid, "spec", "spec file not found at the recorded path")

    def _compile_step(self, uid: str, comp: dict[str, Any], *, step: str = "code", substep: str = "compile ladder",
                      patch: Path | None = None) -> str | None:
        rung_raw = comp.get("rung") or ("deterministic" if comp.get("produced") else "unresolved")
        if rung_raw == "deterministic" and any(h.get("rung") == "search" for h in comp.get("holes") or []):
            rung_raw = "search"
        produced = comp.get("produced", comp.get("patch") is not None)
        why = "; ".join(f"{u.get('binding') or u.get('unit') or u.get('hole')}: {u.get('why') or ''}"
                        for u in comp.get("unresolved") or [])[:2000]
        llm = comp.get("llm") or {}
        rounds = llm.get("rounds")
        status = "pass" if produced else "fail"
        code = None
        if not produced:
            if llm and llm.get("log"):
                last = [e for e in llm["log"] if e.get("outcome")][-1:]
                why = (why + "; last model round: " + (last[0].get("outcome") + " " + str(last[0].get("why") or
                       last[0].get("first_failure") or "")) if last else why)
                code = "binding_missing" if not llm.get("rounds") else None
            else:
                code = "binding_missing"
        self.step(uid, step, status, substep=substep, rung=RUNG.get(rung_raw) or ("model" if llm else "code"),
                  reason_code=code, reason_text=why or (None if produced else "no patch produced"),
                  outputs=[self.art(patch, "patch")] if patch else [],
                  metrics={"tries": comp.get("tries"), "seconds": comp.get("seconds"),
                           "determinism": comp.get("determinism"), "rung": rung_raw, "model_rounds": rounds,
                           "holes": [{k: h.get(k) for k in ("unit", "hole", "rung", "value")}
                                     for h in (comp.get("holes") or [])][:20]},
                  round=rounds)
        if llm:
            self.reg.add_llm(self, uid, step, llm, substep)
        return rung_raw

    def _bindings(self, key: str, info: dict[str, Any], comp: dict[str, Any], rung_raw: str | None, kind: str) -> None:
        repo = info.get("repo")
        if repo:
            self.repos.add(repo)
        kind_of = {"code": "deterministic", "search": "search", "model": "model"}.get(RUNG.get(rung_raw or "") or "",
                                                                                     "none")
        units = sorted({h.get("unit") for h in comp.get("holes") or [] if h.get("unit")} |
                       {b.get("unit") for b in comp.get("bindings") or [] if b.get("unit")})
        anchors = sorted({a for b in comp.get("bindings") or [] for a in (b.get("anchors") or [])})
        for op in info.get("ops") or []:
            self.fact("binding", f"{op}|{repo}", op=op, repo=repo, binding_kind=kind_of, units=units, anchors=anchors,
                      source=kind, ref=key)
            self.fact("op", op, op=op, repo=repo, ref=key, source=kind)

    # -- replays ---------------------------------------------------------------------------------------

    def replay(self, path: Path, d: dict[str, Any], *, batch_row: dict[str, Any] | None = None,
               round: int | None = None) -> str:
        sha = (d.get("commit") or path.stem)[:8]
        info = spec_info(self.root, d.get("spec"))
        uid = f"{self.run_id}:commit:{sha}" + (f":r{round}" if round else "")
        verdict = d.get("verdict")
        self.unit(uid, "commit", f"{sha} {info.get('title') or ''}".strip(), commit=d.get("commit"),
                  parent=d.get("parent"), verdict=verdict, era=info.get("era"), ops=info.get("ops"),
                  batch_class=(batch_row or {}).get("class"), note=(batch_row or {}).get("note"))
        self._spec_step(uid, info, d.get("spec_provenance"))
        fa = d.get("faithful") or {}
        if fa:
            ok = bool(fa.get("ok"))
            txt = None
            if not ok:
                txt = ("spec not faithful: failing at commit " + str((fa.get("failing_at_commit") or [])[:5]) +
                       f"; behaviour failing at parent {fa.get('behaviour_failing_at_parent_count')}")
            self.step(uid, "replay", "pass" if ok else "fail", substep="faithful (spec vs commit)", rung="code",
                      reason_code=None if ok else "spec_unfaithful", reason_text=txt,
                      metrics={k: fa.get(k) for k in ("tests", "derived_cases", "at_commit", "at_parent")})
        else:
            self.not_recorded(uid, "replay", "faithfulness not recorded")
        comp_block = d.get("complete") or {}
        comp = comp_block.get("compile") or {}
        rung_raw = None
        patch = path.with_suffix(".diff")
        if comp:
            rung_raw = self._compile_step(uid, comp, patch=patch if patch.is_file() else None)
        elif verdict == "not-yet":
            pass
        cok = bool(comp_block.get("ok"))
        if comp_block.get("checked") or comp:
            code, txt = None, None
            if not cok:
                ps = comp_block.get("parent_suite") or {}
                if not comp.get("produced", True):
                    code, txt = "binding_missing", "no compiled patch"
                elif ps.get("regressions"):
                    code, txt = "regression", f"parent suite regressions: {ps['regressions'][:5]}"
                elif comp_block.get("spec_tests_failing"):
                    code, txt = "public_case_fail", f"spec tests failing: {comp_block['spec_tests_failing'][:5]}"
                else:
                    code, txt = "spec_incomplete", f"not complete: {d.get('completeness_basis') or ''}"
            self.step(uid, "replay", "pass" if cok else "fail", substep="complete (patch vs upstream tests)",
                      rung=RUNG.get(rung_raw or "") or "code", reason_code=code, reason_text=txt,
                      metrics={"basis": d.get("completeness_basis"), "upstream": d.get("upstream")})
        if verdict == "behaviour-preserving":
            self.step(uid, "replay", "skip", substep="verdict", reason_code="behaviour_preserving",
                      reason_text="behaviour-preserving commit", expected=False)
        bkey = gap_key((batch_row or {}).get("note")) if (batch_row or {}).get("class") else None
        missing_ops = [bkey] if (batch_row or {}).get("class") == "IR gap" and bkey else []
        missing_b = sorted({{"llm": "no binding (model rung also failed)"}.get(u.get("binding") or "", u.get("binding")
                            or u.get("unit") or "?") for u in comp.get("unresolved") or []})
        if (batch_row or {}).get("class") == "binding gap":
            missing_b = sorted(set(missing_b) | {f"{bkey}"})
        self.fact("replay", d.get("commit") or sha, commit=d.get("commit"), sha=sha, era=info.get("era"),
                  ops=info.get("ops"), missing_ops=missing_ops, missing_bindings=missing_b, faithful=fa.get("ok"),
                  complete=comp_block.get("ok"), verdict=verdict, rung=rung_raw, repo=info.get("repo"),
                  failure_class=(batch_row or {}).get("class"), note=(batch_row or {}).get("note"), unit=uid,
                  multi_site=bool(re.search(r"two sites|more than 3 anchors|six.site|multi.site",
                                            (batch_row or {}).get("note") or "")))
        if comp:
            self._bindings(sha, info, comp, rung_raw, "replay")
        return uid

    def no_spec_commit(self, sha: str, row: dict[str, Any], *, label: str | None = None) -> None:
        """A commit that got no spec (IR gap / out of reach): recorded from its class and note."""
        uid = f"{self.run_id}:commit:{sha[:8]}"
        cls = row.get("class") or row.get("failure_class") or row.get("verdict")
        note = row.get("note") or row.get("failure_note") or row.get("missing")
        self.unit(uid, "commit", label or f"{sha[:8]} {row.get('subject') or ''}".strip(), commit=sha,
                  batch_class=cls, note=note)
        key = row.get("missing") or gap_key(note)
        code = {"IR gap": "ir_gap", "binding gap": "binding_missing", "version gap": "era_mismatch",
                "spec error": "spec_unfaithful"}.get(cls or "", None)
        if code is None and str(cls).startswith("not encodable"):
            code = "ir_gap"
        self.step(uid, "spec", "fail" if code else "skip", rung="person", substep="no spec written",
                  reason_code=code or "not_attempted", reason_text=f"{cls}: {note}")
        self.fact("replay", sha, commit=sha, sha=sha[:8], era=row.get("parent_version"), ops=row.get("ops") or [],
                  missing_ops=[key] if code == "ir_gap" and key else [],
                  missing_bindings=[key] if code == "binding_missing" and key else [], faithful=None, complete=None,
                  verdict=row.get("verdict") or "no spec", failure_class=cls, note=note, unit=uid)

    # -- pipelines -------------------------------------------------------------------------------------

    def pipeline(self, pdir: Path, d: dict[str, Any], *, round: int | None = None) -> str:
        fid = d.get("feature") or pdir.name
        info = spec_info(self.root, d.get("spec"))
        uid = f"{self.run_id}:spec:{fid}"
        ref = d.get("reference") or {}
        self.unit(uid, "spec", fid, cell=None, title=info.get("title"), ops=info.get("ops"),
                  contract=(d.get("contract") or {}).get("dir"), mutant_kill_rate=d.get("mutant_kill_rate"))
        self._spec_step(uid, info, d.get("spec_provenance"))
        comp = {**ref, "produced": ref.get("produced")}
        rung_raw = self._compile_step(uid, comp, patch=pdir / "reference.diff" if (pdir / "reference.diff").is_file()
                                      else None)
        tests = d.get("tests") or {}
        if tests:
            self.step(uid, "oracle", "pass", rung="code", substep="interpreter-derived cases",
                      metrics={k: tests.get(k) for k in ("derived_cases", "public", "guards", "differential_rows")})
        else:
            self.not_recorded(uid, "oracle", "derived cases not recorded (pipeline stopped before tests)")
        dock = d.get("docker") or {}
        if dock:
            rf = dock.get("reference_failing") or []
            self.step(uid, "tests", "pass" if not rf else "fail", rung="code", substep="render + Docker pin/reference",
                      reason_code=None if not rf else "public_case_fail",
                      reason_text=None if not rf else f"reference fails {len(rf)}: {rf[:5]}",
                      outputs=[self.art(pdir / "test_feature.py", "test")],
                      metrics={"pin": dock.get("pin"), "reference": dock.get("reference")})
        elif ref.get("produced"):
            self.not_recorded(uid, "tests", "Docker sanity not recorded")
        for m in d.get("mutants") or []:
            self._mutant(uid, pdir, m)
        ins = d.get("instruction")
        if ins is not None:
            leaks = ins.get("leaks") or []
            self.step(uid, "instruction", "pass" if not leaks else "fail", rung="code", substep="render + leak check",
                      reason_code="leak" if leaks else None, reason_text="; ".join(map(str, leaks))[:800] or None,
                      outputs=[self.art(pdir / "instruction.md", "instruction")])
        con = d.get("contract")
        if con:
            self.step(uid, "build", "pass", rung="code", substep="contract", metrics=con)
        elif ref.get("produced") and ins is not None:
            kr = d.get("mutant_kill_rate") or {}
            if kr.get("killed", 0) < 2:  # the pipeline's own stop: fewer than 2 killed mutants, no contract
                self.step(uid, "build", "fail", rung="code", substep="contract", reason_code="mutant_survived",
                          reason_text=f"no contract: fewer than 2 killed mutants ({kr})")
            else:  # run with --no-contract (regression re-runs): nothing to build, not a failure
                self.step(uid, "build", "skip", rung="code", substep="contract not requested (--no-contract)",
                          expected=False)
        tb = pdir / "task-build.txt"
        if tb.is_file():
            self.step(uid, "build", "pass", rung="code", substep="task build", outputs=[self.art(tb, "log")])
        self._validate(uid, pdir, fid)
        self._bindings(fid, info, comp, rung_raw, "task")
        self.fact("task", fid, ops=info.get("ops"), repo=info.get("repo"), unit=uid,
                  rungs={"spec": "person", "reference": RUNG.get(rung_raw or "") or "none", "tests": "code",
                         "oracle": "code", "instruction": "code",
                         "wrong": sorted({RUNG.get(m.get("rung") or "") or "none" for m in d.get("mutants") or []
                                          if m.get("outcome") == "killed"})},
                  contract=bool(con), code_sites=self._sites(pdir / "reference.diff"))
        return uid

    @staticmethod
    def _sites(diff: Path) -> list[str]:
        if not diff.is_file():
            return []
        sites = set()
        cur = None
        for line in diff.read_text(encoding="utf-8").splitlines():
            if line.startswith("+++ "):
                cur = line[4:].removeprefix("b/")
            elif line.startswith("@@") and cur:
                fn = re.search(r"@@.*@@\s*(?:def|class)\s+(\w+)", line)
                sites.add(f"{cur}::{fn.group(1)}" if fn else cur)
        return sorted(sites)

    def _mutant(self, parent: str, pdir: Path, m: dict[str, Any]) -> None:
        mid = m.get("id") or "?"
        uid = f"{parent}:mutant:{mid}"
        self.unit(uid, "mutant", mid, parent=parent, kind_=m.get("kind"), node=m.get("node"), breaks=m.get("breaks"))
        out = str(m.get("outcome") or "")
        rung = RUNG.get(m.get("rung") or "") or ("model" if m.get("llm") else "code")
        if out.startswith("killed"):
            st, code, txt = "pass", None, None
        elif out.startswith("survived"):
            st, code, txt = "fail", "mutant_survived", f"survived: {m.get('breaks')}"
        elif out.startswith("equivalent") or out.startswith("identical"):
            st, code, txt = "skip", "mutant_equivalent", out
        elif out.startswith("did not compile"):
            why = (m.get("llm") or {}).get("why")
            st, code, txt = "fail", "mutant_no_binding", out + (f"; model: {why}" if why else "")
        else:
            st, code, txt = "skip", None, out or None
        diff = pdir / "mutants" / f"{mid}.diff"
        self.step(uid, "mutants", st, substep=m.get("kind"), rung=rung, reason_code=code, reason_text=txt,
                  outputs=[self.art(diff, "patch")] if diff.is_file() else [],
                  metrics={"counts": m.get("counts"), "failing": (m.get("failing") or [])[:8],
                           "tries": m.get("tries")})
        if m.get("llm"):
            self.reg.add_llm(self, uid, "mutants", m["llm"], "model-written wrong patch")

    def _validate(self, uid: str, pdir: Path, fid: str) -> None:
        tv = pdir / "task-validate.txt"
        if not tv.is_file():
            return
        text = tv.read_text(encoding="utf-8", errors="replace")
        m = re.search(r"evidence:\s*(\S+)", text)
        rep = None
        vdir = None
        if m:
            for r in self.val_roots:
                cand = r / m.group(1)
                rep = try_json(cand / "validation.json")
                if isinstance(rep, dict):
                    vdir = cand
                    break
        if isinstance(rep, dict):
            import_validation(self, uid, rep, vdir)
        else:
            vm = re.search(r"\b(ACCEPTED|REJECTED)\b", text)
            self.step(uid, "validate", "pass" if vm and vm.group(1) == "ACCEPTED" else "fail", rung="harbor",
                      substep="verdict (console only)", outputs=[self.art(tv, "log")],
                      reason_text=None if vm and vm.group(1) == "ACCEPTED" else "see task-validate.txt")
            self.missing.append("Harbor validation.json (only the console output was found)")

    # -- Phase 3 mutant study --------------------------------------------------------------------------

    def mutant_study(self, task_dir: Path) -> None:
        tid = task_dir.name
        tu = self.unit(f"{self.run_id}:spec:{tid}", "spec", tid)
        for mj in sorted(task_dir.glob("*.json")):
            d = try_json(mj) or {}
            mid = d.get("mutant") or mj.stem
            uid = self.unit(f"{tu}:mutant:{mid}", "mutant", mid, parent=tu, kind_=d.get("kind"), breaks=d.get("breaks"))
            det = d.get("deterministic") or {}
            if det:
                ok = bool(det.get("accepted"))
                self.step(uid, "mutants", "pass" if ok else "fail", substep="deterministic",
                          rung=RUNG.get(det.get("rung") or "") or "code",
                          reason_code=None if ok else ("mutant_no_binding" if not det.get("compiled") else None),
                          reason_text=None if ok else (
                              "no binding compiles it" if not det.get("compiled") else
                              (f"patch fails the mutated spec's tests (first: {det.get('first_mutant_failure')})"
                               if not det.get("passes_mutant_tests") else
                               "passes every original test (not a wrong solution)")),
                          outputs=[self.art(mj.with_suffix("").with_suffix(".det.diff"), "patch")
                                   if mj.with_name(mj.stem + ".det.diff").is_file() else None])
            mod = d.get("model") or {}
            if mod:
                ok = bool(mod.get("accepted"))
                mdiff = mj.with_name(mj.stem + ".model.diff")
                self.step(uid, "mutants", "pass" if ok else "fail", substep="model", rung="model",
                          reason_text=None if ok else (mod.get("why") or "not accepted"),
                          outputs=[self.art(mdiff, "patch")] if mdiff.is_file() else [],
                          metrics={k: mod.get(k) for k in ("rounds", "calls", "tokens_in", "tokens_out")},
                          round=mod.get("rounds"))
                self.reg.add_llm(self, uid, "mutants", mod, "model-written wrong patch")


# -- discovery ------------------------------------------------------------------------------------------


def _is_replay(d: Any) -> bool:
    return isinstance(d, dict) and "verdict" in d and ("commit" in d or "faithful" in d) and "feature" in d


def _slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower()


PROMPT_DOCS = {"phase0": "docs/research overnight-research-phase0-prompt.md",
               "phase1": "Phase 1 prompt (docs/research/phase1)", "phase2": "Phase 2 prompt (docs/research/phase2)",
               "phase3": "Phase 3 prompt (docs/research/phase3)"}


def research_runs(root: Path, phase: str, trace_root: Path | str | None, val_roots: list[Path],
                  reg: CallRegistry, only: str | None = None) -> list[ResearchRun]:
    """Create and fill one ResearchRun per evidence folder of ``phase`` (not finished: calls are added later)."""
    ev = root / "docs" / "research" / phase / "evidence"
    runs: list[ResearchRun] = []
    if not ev.is_dir():
        return runs

    def mk(folder: Path) -> ResearchRun | None:
        rid = f"{phase}-{_slug(folder.relative_to(ev).as_posix())}"
        if only and rid != only:
            return None
        r = ResearchRun(root, phase, folder, trace_root, reg, rid, val_roots, PROMPT_DOCS.get(phase))
        runs.append(r)
        return r

    batch_dirs = {p.parent for p in ev.rglob("summary.json") if isinstance((try_json(p) or {}).get("rows"), list)}
    # blind batches: summary rows + their replays
    for bdir in sorted(batch_dirs):
        r = mk(bdir)
        if r is None:
            continue
        summ = try_json(bdir / "summary.json") or {}
        done: set[str] = set()
        for rnd, sub in enumerate(("first", "repaired"), start=1):
            for f in sorted((bdir / sub).glob("*.json")) if (bdir / sub).is_dir() else []:
                d = try_json(f)
                if _is_replay(d):
                    row = next((x for x in summ["rows"] if (d.get("commit") or "").startswith(x.get("sha", "~"))), {})
                    r.replay(f, d, batch_row=row, round=rnd if sub == "repaired" else None)
                    done.add((d.get("commit") or "")[:8])
        for row in summ["rows"]:
            if row.get("sha", "")[:8] not in done:
                r.no_spec_commit(row["sha"], row)
    # folders of replay records
    seen_dirs: set[Path] = set()
    for f in sorted(ev.rglob("*.json")):
        if f.parent in seen_dirs or any(b in f.parents for b in batch_dirs):
            continue
        d = try_json(f)
        if not _is_replay(d):
            continue
        seen_dirs.add(f.parent)
        r = mk(f.parent)
        if r is None:
            continue
        for g in sorted(f.parent.glob("*.json")):
            dd = try_json(g)
            if _is_replay(dd):
                r.replay(g, dd)
    # folders of pipelines: <folder>/<id>/pipeline.json
    pfolders = sorted({p.parent.parent for p in ev.rglob("pipeline.json")})
    for folder in pfolders:
        r = mk(folder)
        if r is None:
            continue
        for p in sorted(folder.glob("*/pipeline.json")):
            d = try_json(p)
            if isinstance(d, dict):
                r.pipeline(p.parent, d)
    # Phase 0 RQ1 labels
    ann = try_json(ev / "07" / "annotations.json")
    if isinstance(ann, list):
        r = mk(ev / "07")
        if r is not None:
            for row in ann:
                v = row.get("verdict") or ""
                if v == "encodable":
                    uid = r.unit(f"{r.run_id}:commit:{row['sha'][:8]}", "commit", f"{row['sha'][:8]} {row.get('subject')}",
                                 commit=row["sha"], verdict=v)
                    r.step(uid, "spec", "pass", rung="person", substep="RQ1 hand label", metrics={"ops": row.get("ops")})
                    r.fact("replay", row["sha"], commit=row["sha"], sha=row["sha"][:8], ops=row.get("ops") or [],
                           missing_ops=[], missing_bindings=[], verdict="encodable (hand label)", unit=uid)
                else:
                    r.no_spec_commit(row["sha"], {**row, "class": "IR gap" if v.startswith("not") else "partial",
                                                  "note": row.get("note")})
    # Phase 2 dev set: failure classes of every dev commit
    dev = try_json(ev / "dev-set.json")
    if isinstance(dev, dict) and isinstance(dev.get("commits"), list):
        r = mk(ev / "dev-set")
        if r is not None:
            for row in dev["commits"]:
                if row.get("failure_class"):
                    r.no_spec_commit(row.get("full") or row["sha"], row)
    # Phase 3 mutant study
    for sub in ("tasks", "dev"):
        mdir = ev / "03" / sub
        if mdir.is_dir():
            r = mk(mdir)
            if r is not None:
                for tdir in sorted(p for p in mdir.iterdir() if p.is_dir()):
                    r.mutant_study(tdir)
    return runs


def attach_calls(log: Path, drafts_root: Path, runs: list[ResearchRun], reg: CallRegistry, root: Path,
                 phase: str, trace_root: Path | str | None) -> ResearchRun | None:
    """Every line of a model-calls.jsonl, with its drafter record, into the run of the unit it belongs to."""
    rows = read_jsonl(log)
    if not rows:
        return None
    orphan = ResearchRun(root, phase, log.parent, trace_root, reg, f"{phase}-model-calls", [],
                         PROMPT_DOCS.get(phase))
    orphan.label = f"{log.relative_to(root).as_posix()} (calls not linked to a unit)"
    used_orphan = False
    taken: dict[str, int] = {}
    for row in rows:
        sha = row.get("prompt_sha256")
        targets = reg.by_sha.get(sha or "", [])
        i = taken.get(sha or "", 0)
        tgt = targets[min(i, len(targets) - 1)] if targets else None
        taken[sha or ""] = i + 1
        rec = drafts_root / row["record"] if row.get("record") else None
        entry = (tgt or {}).get("entry") or {}
        outcome = entry.get("outcome")
        accepted = None if tgt is None else outcome == "accepted"
        reason = None
        if tgt is not None and not accepted:
            reason = f"{outcome}: {entry.get('why') or entry.get('first_failure') or ''}".strip(": ")
            if entry.get("cut_at_output_cap"):
                reason = "answer cut at the output cap; " + reason
        imp = tgt["imp"] if tgt else orphan
        if tgt is None:
            used_orphan = True
            uid = f"{orphan.run_id}:attempt:{row.get('attempt')}"
            if uid not in orphan.seen_units:
                orphan.seen_units.add(uid)
                imp.unit(f"{orphan.run_id}:attempt:{row.get('attempt')}", "attempt", str(row.get("attempt")),
                         stage=row.get("stage"), purpose=row.get("purpose"))
        else:
            uid = tgt["unit"]
        if row.get("model"):
            imp.models.add(row["model"])
        cid = None
        if rec is not None and rec.is_file():
            cid = imp.drafter_call(rec, unit_id=uid, step=(tgt or {}).get("step"), substep=(tgt or {}).get("substep")
                                   or f"stage {row.get('stage')} {row.get('purpose')}",
                                   accepted=accepted, reason_text=reason, round=(tgt or {}).get("round"),
                                   validator="replay / oracle tests (code)")
        if cid is None:
            imp.model_call(unit_id=uid, step=(tgt or {}).get("step"), substep=(tgt or {}).get("substep"),
                           role=row.get("purpose") or "patch", model=row.get("model"), system=None, prompt=None,
                           response=None, params={"seed": row.get("seed"), "temperature": row.get("temperature")},
                           tokens_in=row.get("tokens_in"), tokens_out=row.get("tokens_out"),
                           duration_ms=int((row.get("latency_s") or 0) * 1000), accepted=accepted,
                           reason_text=reason, round=(tgt or {}).get("round"), status=row.get("result"),
                           t_start=row.get("at"))
            imp.missing.append("prompt/response record for some calls")
    if not used_orphan:
        import shutil

        shutil.rmtree(orphan.w.dir, ignore_errors=True)
        return None
    return orphan
