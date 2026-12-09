"""``factory run --chooser ...``: set B. World gap -> choice from code lists -> spec by code -> gates -> code by
bindings and search -> strength -> Lean -> (Docker) two builds and the official validation.

A model, if one is used, only fills ``{gap, target, rules}``. Records carry no time, date, path or URL, so a replay
from the decision log writes the same bytes.
"""

from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path
from typing import Any

import yaml

from repoforge.intent import builder as B
from repoforge.intent import chooser as CH
from repoforge.intent import gates as G
from repoforge.intent import menu as MN
from repoforge.intent import model as M
from repoforge.intent import precheck as PC
from repoforge.intent import space, strength, verify as V
from repoforge.irloop import common as K
from repoforge.irloop import funnel as F

OUT = K.ROOT / "docs" / "research" / "factory-set"
MODEL_NAME = "gemma4:31b"
MODEL_TRIALS = 4       # one choice and up to three repairs
HEURISTIC_TRIES = 4    # ranked candidates the deterministic chooser may try for one idea
# v1.9 (V19-D27): a candidate stopped at a cheap gate, before any test, code or Lean work, does not use up one of
# those tries; such stops have their own cap
CHEAP_STOPS = ("choice", "valid", "distinct")
CHEAP_TRIES = 40
CHOOSERS = ("auto", "model", "heuristic", "cloud")


def run_dir(run_id: str, replay: bool = False) -> Path:
    return K.ROOT / ".repoforge" / "setb-replay" / run_id if replay else OUT / "runs" / run_id


def tasks_dir(run_id: str, replay: bool = False) -> Path:
    base = run_dir(run_id, True) / "tasks-factory" if replay else K.ROOT / "tasks-factory"
    return base / "no-model-yield" if run_id.startswith("nm") else base


def _scrub(text: str) -> str:
    return str(text).replace(str(K.ROOT), "<root>").replace(K.ROOT.as_posix(), "<root>")[:600]


#: run ids with these prefixes are development (smoke), a measurement of the model-free path on its own (nm), or made
#: by a visitor on the live page (ui-, v1.9 Stage 8, never counted): they are not told about set B and set B is not told
#: about them (they still skip every committed task)
APART = ("smoke", "nm", "ui-")


def previous_tasks(before: str, repo: str) -> list[dict[str, Any]]:
    """Set B as it stands: every candidate of an earlier run that passed every gate and has not failed a build.

    v1.9 (V19-D4): plus every committed factory task (``examples/factory-set``, ``examples/factory-run``), so a run
    never re-creates a task that already exists, whatever run folders are present."""
    from repoforge.intent import skip

    out = skip.committed_tasks(K.repo_conf(repo))
    if before.startswith(APART):  # a page-made run: the committed tasks only, v1.9's included (V19-D25)
        return out + skip.committed_v19(K.repo_conf(repo))
    for run in sorted((OUT / "runs").glob("*")):
        if run.name == before or run.name.startswith(APART) or not (run / "run.json").exists():
            continue
        for path in sorted((run / "candidates").glob("*.json")):
            rec = K.read_json(path)
            built = run / "code" / rec["pid"] / "build.json"
            if rec["status"] == "ready" and not (built.exists() and not K.read_json(built)["accepted"]):
                out.append({"run": run.name, "pid": rec["pid"], "rules": rec["rules"], "target": rec["target"],
                            "cell": rec["cell"], "type_name": rec["type_name"],
                            "spec": f"docs/research/factory-set/runs/{run.name}/specs/{rec['pid']}.ir.yaml",
                            "functions": rec["functions"], "lines": rec["line_elements"]})
    return out


class Factory:
    def __init__(self, repo: str, run_id: str, settings: dict[str, Any], replay: bool, log: Any = print) -> None:
        from repoforge.ir.models import Feature

        self.repo, self.run_id, self.settings, self.replay, self.log = repo, run_id, settings, replay, log
        self.out = run_dir(run_id, replay)
        self.original = run_dir(run_id)
        self.model = M.load(repo)
        self.env = F.Env(repo)
        from repoforge.intent import skip

        words = self.env.task_words() | skip.committed_words()  # v1.9 (V19-D4): set B's names are not new
        self.is_new = lambda n: n not in words and self.env.ctx.novel(n)
        menu = MN.menu(self.is_new, lambda n: True)
        self.menu = PC.restrict(menu, PC.open_rules(self.env, K.sha(K.dumps(self.model)), log=lambda *a, **k: None))
        self.pin = {"adapter": self.env.conf["adapter"], "commit": self.env.conf["pin"],
                    "tag": self.env.conf.get("tag") or ""}
        self.gaps = G.open_gaps(self.model)
        if settings.get("gap"):  # v2.0: "Use this gap" from the World engine page
            only = [g for g in self.gaps if g.get("capability_id") == settings["gap"]]
            if only:
                self.gaps = only
                log(f"gap requested: {settings['gap']} (the chooser's menu holds only this gap)")
            else:
                log(f"gap requested: {settings['gap']} is not an open gap in this repo model; the chooser picks "
                    "from all open gaps")
        self.taken: list[dict[str, Any]] = list(settings["taken"])
        self.rejected: list[dict[str, Any]] = []  # v1.9 (V19-D21): model answers code rejected in this run
        self.features: dict[str, Any] = {}
        for t in self.taken:
            self.features[t["pid"]] = Feature.model_validate(yaml.safe_load((K.ROOT / t["spec"]).read_text("utf-8")))
        self._cells: dict[str, tuple[str, str]] = {}

    # --- what is already filled --------------------------------------------------------------------------------------

    def rule_sets(self) -> list[frozenset[str]]:
        return [frozenset(t["rules"]) for t in self.taken]

    def cells(self) -> list[str]:
        mine = {f"{t['cell']['family']} x {t['cell']['interacting']}" for t in self.taken}
        return sorted(mine | set(self.model["coverage"]["counted_cells"]))

    def families(self) -> list[str]:
        return sorted({t["cell"]["family"] for t in self.taken})

    def cell_of(self, choice: dict[str, Any]) -> tuple[str, str]:
        from repoforge.ir.models import Feature
        from repoforge.irloop import brief as BR

        key = K.dumps(choice)
        if key not in self._cells:
            spec, _ = self.assemble(choice)
            self._cells[key] = BR.cell_of(Feature.model_validate(spec))
        return self._cells[key]

    def assemble(self, choice: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        used = {t["type_name"] for t in self.taken}
        full = space.finish({"expressible": True, "why_not": "", "target": choice["target"],
                             "rules": CH.rows(choice["rules"])}, lambda n: n not in used and self.is_new(n))
        spec, _ = MN.assemble(full, self.pin)
        spec, _ = B.complete(spec, self.pin["adapter"])
        spec["provenance"] = "world-gap"
        return spec, full

    # --- one candidate through every gate before Docker ---------------------------------------------------------------

    def evaluate(self, pid: str, choice: dict[str, Any], who: str) -> dict[str, Any]:
        """Returns the record; ``status`` is ready, or the gate it stopped at with the findings."""
        from repoforge.adapters.click_bindings.instruction_style import STYLE
        from repoforge.generation.checks import instruction_leaks
        from repoforge.intent import code as C
        from repoforge.irloop import stages as ST
        from repoforge.lean import certify as LEAN
        from repoforge.stepper.flows.spec_compiled import load_pipeline
        from repoforge.synth.cases import derive_cases, differential_rows
        from repoforge.synth.compile import compile_feature
        from repoforge.synth.instruction import render_instruction

        rec: dict[str, Any] = {"pid": pid, "run_id": self.run_id, "chooser": who, "choice": choice, "status": None,
                               "findings": [], "steps": {}, "stopped_at": None, "stop_reason": None}

        def stop(gate: str, *findings: Any) -> dict[str, Any]:
            rec["status"], rec["findings"] = gate, [_scrub(x) for x in findings]
            return rec

        bad = CH.problems(choice, self.menu, self.gaps, self.rule_sets())
        if bad:
            return stop("choice", *bad)
        gap = next(g for g in self.gaps if g["gap_id"] == choice["gap"])
        spec, full = self.assemble(choice)
        found = B.findings(spec, self.pin["adapter"])
        if found:
            return stop("valid", json.dumps(found)[:500])
        found = G.default_problems(spec)  # v1.9 E3
        if found:
            return stop("valid", *found)
        rec.update(target=choice["target"], rules=sorted(r["rule"] for r in choice["rules"]),
                   type_name=full["type_name"], param_name=full["param_name"],
                   gap={"gap_id": gap["gap_id"], "name": gap["name"], "family": gap["family"],
                        "peers": gap["peers"], "evidence": gap["evidence"]})
        others = {t: f for t, f in self.features.items()}
        work = self.out / "work" / pid
        work.mkdir(parents=True, exist_ok=True)
        trial: dict[str, Any] = {"steps": {}, "stopped_at": None, "stop_reason": None}
        f = V.static_checks(self.env, trial, spec, others, work)
        rec["steps"] = trial["steps"]
        if f is None:
            step = trial["steps"][trial["stopped_at"]]
            return stop(trial["stopped_at"], trial["stop_reason"],
                        json.dumps({k: v for k, v in step.items() if k not in ("ok", "reason", "pin")}, default=str))
        from repoforge.intent import brief_cell

        rec["cell"] = brief_cell(f)
        rec["distance_to_counted"] = trial["steps"]["distinct"]["ir_distance_to_counted"]
        rec["max_struct_set_b"] = trial["steps"]["distinct"]["struct_proposals"]
        bad = G.pure_problems(spec, full, self.pin) + G.name_problems(f, full, lambda n: n not in {
            t["type_name"] for t in self.taken} and self.is_new(n))
        if bad:
            return stop("purity_or_names", *bad)
        invariants = _guard_spec(f)
        if invariants:
            return stop("guardrail", *invariants)

        pipe = load_pipeline()
        cases = derive_cases(f)
        extra = strength.boundary_cases(f, cases)
        cases = cases + extra
        instruction = render_instruction(f, cases, STYLE)
        bad = G.instruction_problems(f, instruction) + [str(x) for x in instruction_leaks(instruction)]
        if bad:
            return stop("instruction", *bad)
        scratch = K.ROOT / "workspace" / "setb-scratch"
        ref = compile_feature(f, self.env.checkout, scratch)
        if ref.patch is None:
            return stop("code", json.dumps(ref.unresolved, default=str)[:500])
        same = C.distinct_code(self.env, ref.patch, {t["pid"]: (set(t["functions"]), set(t["lines"]))
                                                     for t in self.taken})
        rec["distinct_code"] = {k: same[k] for k in ("ok", "function_level", "changed_line")}
        if not same["ok"]:
            return stop("distinct_code", json.dumps(rec["distinct_code"]))
        fns, lines = ST.diff_elements(ref.patch, self.env.conf)
        rec["functions"], rec["line_elements"] = sorted(fns), sorted(lines)
        rec["code"] = {"rung": ref.rung, "holes": ref.holes, "model": None}

        tests = pipe.render_module(f, cases, differential_rows(f))
        result = strength.local_run(self.env.checkout, tests, ref.patch)
        if not result["applied"] or result["failing"]:
            return stop("reference_fails_locally", json.dumps(result["failing"][:6]))
        rec["tests"] = {"tests": result["tests"], "cases": len(cases), "boundary_cases": len(extra),
                        "sha256": K.sha(tests)}
        wrong, patches = [], {}
        for m in strength.wrong_candidates(f):
            built = compile_feature(m.feature, self.env.checkout, scratch)
            if built.patch is None or built.patch == ref.patch:
                wrong.append({"id": m.id, "kept": False, "why": "no code" if built.patch is None else "same code"})
                continue
            run = strength.local_run(self.env.checkout, tests, built.patch)
            count = strength.feature_failing(run["failing"])
            kept = run["applied"] and count >= strength.MIN_FAILING
            wrong.append({"id": m.id, "kept": kept, "feature_failing_local": count,
                          **({} if kept else {"why": f"fails fewer than {strength.MIN_FAILING} feature tests"})})
            if kept:
                patches[m.id] = built.patch
        rec["wrong"] = wrong
        if len(patches) < 2:
            return stop("strength", f"{len(patches)} wrong solutions fail at least {strength.MIN_FAILING} tests")
        bad = G.code_problems({"solution": ref.patch, **patches}, tests)
        if bad:
            return stop("guardrail", *bad)

        spec_path = self.out / "specs" / f"{pid}.ir.yaml"
        model = MODEL_NAME if who == "model" else (rec.get("cloud_model") or "cloud") if who == "cloud" else "none"
        head = (f"# Set B candidate {pid}. Source: world-gap {gap['gap_id']}. Run: {self.run_id}.\n"
                f"# Chosen by: {who} (model: {model}): the gap, the attach point and the rules, from code-made lists.\n"
                "# Names, this specification, tests, wrong solutions and code: produced by code. Do not edit.\n")
        K.write(spec_path, head + yaml.safe_dump(spec, sort_keys=False, allow_unicode=True, width=110,
                                                 default_flow_style=None))
        K.write(self.out / "code" / pid / "reference.diff", ref.patch)
        for name, patch in patches.items():
            K.write(self.out / "code" / pid / "wrong" / f"{name}.diff", patch)
        lean = LEAN.certify_into(f.id, spec_path, tests, [], {}, work / "lean")
        rec["lean"] = {k: lean.get(k) for k in ("status", "certificates", "checked", "failed", "why")}
        if lean["status"] != "certified":
            spec_path.unlink()
            shutil.rmtree(self.out / "code" / pid)
            return stop("lean", lean["status"], lean.get("why") or "")
        rec["task"], rec["model"] = f.id, model
        rec["decisions"] = {"gap": who, "attach_point": who, "rules": who, "names": "code",
                            "message_templates": "code", "specification": "code", "tests": "code",
                            "wrong_solutions": "code", "reference_code": "code"}
        rec["status"] = "ready"
        self.features[pid] = f
        self.taken.append({"run": self.run_id, "pid": pid, "rules": rec["rules"], "target": rec["target"],
                           "cell": rec["cell"], "type_name": rec["type_name"], "spec": "",
                           "functions": rec["functions"], "lines": rec["line_elements"]})
        return rec

    # --- the chooser chain --------------------------------------------------------------------------------------------

    def model_trials(self, pid: str, who: str, trail: list[dict[str, Any]]) -> dict[str, Any] | None:
        from repoforge.irloop import llm

        if who == "model":
            llm.install(self.original / "log", "replay" if self.replay else "live")
        note = ""
        gaps = CH.model_gaps(self.gaps)  # v1.9 (V19-D21)
        for trial in range(MODEL_TRIALS):
            text = CH.prompt(self.menu, gaps, self.rule_sets(), self.cells(),
                             "\n\n".join(x for x in (CH.rejected_note(self.rejected), note) if x), self.repo)
            try:
                if who == "model":
                    answer = CH.parse(llm.ask(role=f"setb-{pid}-{trial}", system=CH.SYSTEM, prompt=text,
                                              schema=CH.schema(self.menu, gaps), max_tokens=500).text)
                else:
                    from repoforge.intent import cloud

                    answer = cloud.ask(self.original / "log", f"setb-{pid}-{trial}", CH.SYSTEM, text,
                                       CH.schema(self.menu, gaps), replay=self.replay,
                                       prefer=self.settings.get("provider"))
            except llm.EndpointDown:
                trail.append({"chooser": who, "trial": trial, "stopped": "endpoint_down"})
                return None
            rec = self.evaluate(pid, answer, who)
            if who == "cloud":
                from repoforge.intent import cloud

                rec["cloud_model"] = f"{cloud.LAST.get('provider')}:{cloud.LAST.get('model')}"
            trail.append({"chooser": who, "trial": trial, "choice": answer, "status": rec["status"],
                          "findings": rec["findings"]})
            self.log(f"  {pid} {who} trial {trial}: {rec['status']} {rec.get('rules') or ''}", flush=True)
            if rec["status"] == "ready":
                return rec
            if isinstance(answer, dict):
                self.rejected.append({"target": str(answer.get("target")), "gap": str(answer.get("gap")),
                                      "rules": [str(r.get("rule")) for r in answer.get("rules") or []
                                                if isinstance(r, dict)],
                                      "why": f"{rec['status']}: " + "; ".join(rec["findings"])[:160]})
            note = ("## Your previous answer was rejected by code. Choose differently.\nAnswer: "
                    + json.dumps(answer, ensure_ascii=False)[:600] + "\nStopped at " + str(rec["status"]) + ": "
                    + "; ".join(rec["findings"])[:500])
        return None

    def heuristic_trials(self, pid: str, trail: list[dict[str, Any]], tried: list[str]) -> dict[str, Any] | None:
        uses: dict[str, int] = {}
        for t in self.taken:
            uses[t["target"]] = uses.get(t["target"], 0) + 1
        choices = CH.ranked(self.menu, self.gaps, self.rule_sets(), self.cells(), self.families(), self.cell_of, uses)
        done = cheap = 0
        for choice in choices:
            key = K.dumps(choice)
            if key in tried:
                continue
            tried.append(key)
            rec = self.evaluate(pid, choice, "heuristic")
            n = done + cheap
            trail.append({"chooser": "heuristic", "trial": n, "choice": choice, "status": rec["status"],
                          "findings": rec["findings"]})
            self.log(f"  {pid} heuristic {n}: {rec['status']} {rec.get('rules') or ''}", flush=True)
            if rec["status"] == "ready":
                return rec
            if rec["status"] in CHEAP_STOPS:
                cheap += 1
                if cheap >= CHEAP_TRIES:
                    break
                continue
            done += 1
            if done >= HEURISTIC_TRIES:
                break
        return None

    def idea(self, pid: str, tried: list[str]) -> dict[str, Any]:
        chooser, trail = self.settings["chooser"], []
        rec = None
        # auto: the local endpoint, then a cloud key if one is present, then code's own ranking
        if chooser in ("auto", "model"):
            rec = self.model_trials(pid, "model", trail)
        if rec is None and chooser in ("auto", "cloud") and self.settings["allow_cloud"]:
            rec = self.model_trials(pid, "cloud", trail)
        if rec is None and chooser in ("auto", "heuristic"):
            rec = self.heuristic_trials(pid, trail, tried)
        if rec is None:
            rec = {"pid": pid, "run_id": self.run_id, "status": "no_candidate"}
        rec["trail"] = trail
        K.write(self.out / "candidates" / f"{pid}.json", K.dumps(rec))
        return rec


def _guard_spec(f: Any) -> list[str]:
    from repoforge.ir import policy
    from repoforge.synth.cases import derive_cases
    from repoforge.world import guard as GU

    pol = GU.load_policy(K.ROOT / "world" / "policy.toml")
    inv = GU.invariants(f, pol, [c.inv for c in derive_cases(f)])
    return [f"{k}: {v[:2]}" for k, v in inv.items() if v] + [str(x) for x in policy.secret_echo(f)]


def run(repo: str, ideas: int, run_id: str, *, chooser: str = "auto", allow_cloud: bool = False, replay: bool = False,
        through: str = "build", minutes: float | None = None, log: Any = print,
        provider: str | None = None, validate: str = "full", gap: str | None = None) -> dict[str, Any]:
    """Ideas one at a time, then the builds. What is finished is kept, so the same command continues the run."""
    from repoforge.intent import setb_build
    from repoforge.stepper import capture

    if chooser not in CHOOSERS:
        raise SystemExit(f"--chooser must be one of {', '.join(CHOOSERS)}")
    if validate not in ("quick", "full"):
        raise SystemExit("--validate must be quick or full")
    original, out = run_dir(run_id), run_dir(run_id, replay)
    t0 = time.monotonic()
    out_of_time = lambda: minutes is not None and time.monotonic() - t0 > minutes * 60  # noqa: E731
    if replay:
        if not (original / "run.json").exists():
            raise SystemExit(f"no set-B run {run_id} to replay")
        settings = K.read_json(original / "run.json")
    elif (original / "run.json").exists():
        settings = K.read_json(original / "run.json")
    else:
        from repoforge.intent import cloud

        if chooser == "cloud" and not cloud.available(provider):
            raise SystemExit("--chooser cloud needs a key: set " + (cloud.KEY_NAME[provider] if provider
                                                                    else " or ".join(cloud.KEY_NAME.values())))
        # --chooser cloud is the explicit choice; under auto a cloud key that is present is used (after the local model)
        use_cloud = allow_cloud or chooser == "cloud" or (chooser == "auto" and cloud.available(provider))
        settings = {"repo": repo, "ideas": ideas, "chooser": chooser, "allow_cloud": use_cloud,
                    "provider": provider, "validate": validate, "taken": previous_tasks(run_id, repo)}
        if gap:
            settings["gap"] = gap
    K.write(out / "run.json", K.dumps(settings))
    fac = Factory(settings["repo"], run_id, settings, replay, log)
    complete = True
    records = []
    tried: list[str] = []
    with capture.substep("factory-stage", "setb-choose-and-gate", chooser=settings["chooser"]):
        for i in range(1, settings["ideas"] + 1):
            pid = f"{run_id}-{i:02d}"
            path = out / "candidates" / f"{pid}.json"
            if path.exists():
                rec = K.read_json(path)
                tried += [K.dumps(t["choice"]) for t in rec["trail"] if t["chooser"] == "heuristic"]
                if rec["status"] == "ready":
                    from repoforge.ir.models import Feature

                    fac.features[pid] = Feature.model_validate(
                        yaml.safe_load((out / "specs" / f"{pid}.ir.yaml").read_text("utf-8")))
                    fac.taken.append({"run": run_id, "pid": pid, "rules": rec["rules"], "target": rec["target"],
                                      "cell": rec["cell"], "type_name": rec["type_name"], "spec": "",
                                      "functions": rec["functions"], "lines": rec["line_elements"]})
            elif out_of_time():
                complete = False
                break
            else:
                rec = fac.idea(pid, tried)
                log(f"{pid}: {rec['status']} {rec.get('rules') or ''} ({rec.get('chooser') or '-'})", flush=True)
            records.append(rec)
            if rec["status"] == "no_candidate" and settings["chooser"] == "heuristic" and not rec["trail"]:
                break  # the deterministic chooser has nothing left to offer
    built: dict[str, Any] = {}
    if through == "build" and complete:
        for key in ("REPOFORGE_ENV_FILE", "P4_ENV_FILE"):  # no model from here on
            os.environ.pop(key, None)
        for rec in records:
            if rec["status"] != "ready":
                continue
            path = out / "code" / rec["pid"] / "build.json"
            if path.exists():
                built[rec["pid"]] = K.read_json(path)
                continue
            if out_of_time():
                complete = False
                break
            with capture.substep("factory-stage", "setb-build-validate", candidate=rec["pid"]):
                try:
                    built[rec["pid"]] = setb_build.build(fac, rec)
                except Exception as exc:  # noqa: BLE001  (recorded: the candidate is not validated)
                    built[rec["pid"]] = {"pid": rec["pid"], "accepted": False, "stop": "build_error",
                                         "error": _scrub(f"{type(exc).__name__}: {exc}")}
                    K.write(path, K.dumps(built[rec["pid"]]))
            ok = "QUICK_OK" if settings.get("validate") == "quick" else "ACCEPTED"  # v1.9: quick is never ACCEPTED
            log(f"build {rec['pid']}: {ok if built[rec['pid']]['accepted'] else built[rec['pid']]['stop']}", flush=True)
    summary = {k: settings[k] for k in ("repo", "ideas", "chooser", "allow_cloud")}
    summary["validation"] = settings.get("validate") or "full"   # quick results are marked as such in the report
    ready = [r for r in records if r["status"] == "ready"]
    summary.update(complete=complete, run_id=run_id, candidates=len(records), ready=len(ready),
                   by_chooser={w: sum(1 for r in ready if r["chooser"] == w) for w in ("model", "heuristic", "cloud")},
                   stops={s: sum(1 for r in records for t in r["trail"] if t.get("status") == s)
                          for s in sorted({t.get("status") for r in records for t in r["trail"]} - {"ready", None})},
                   accepted=sorted(b["task"] for b in built.values() if b.get("accepted")))
    K.write(out / "summary.json", K.dumps(summary))
    return summary


def compare(run_id: str) -> dict[str, Any]:
    """Is the replay byte-identical: records, specs, patches, build records, packages and contracts."""
    def files(root: Path) -> dict[str, str]:
        found = {}
        for name in ("run.json", "summary.json"):
            if (root / name).is_file():
                found[name] = K.sha((root / name).read_bytes())
        for sub in ("candidates", "specs", "code"):
            for p in sorted((root / sub).rglob("*")):
                if p.is_file() and p.name != "timings.json":
                    found[p.relative_to(root).as_posix()] = K.sha(p.read_bytes())
        return found

    def packages(root: Path, tasks: list[str]) -> dict[str, str]:
        found = {}
        for t in tasks:
            for p in sorted((root / t).rglob("*")):
                if p.is_file() and "evidence" not in p.parts and p.name != "repoforge-build.json":
                    found[p.relative_to(root).as_posix()] = K.sha(p.read_bytes())
        return found

    a, b = files(run_dir(run_id)), files(run_dir(run_id, True))
    tasks = K.read_json(run_dir(run_id) / "summary.json")["accepted"]
    pa, pb = packages(tasks_dir(run_id), tasks), packages(tasks_dir(run_id, True), tasks)
    differ = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    pdiffer = sorted(k for k in set(pa) | set(pb) if pa.get(k) != pb.get(k))
    return {"records_compared": len(a), "records_differ": differ, "package_files_compared": len(pa),
            "package_files_differ": pdiffer, "identical": bool(a) and not differ and not pdiffer}
