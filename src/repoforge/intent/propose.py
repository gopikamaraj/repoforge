"""Stage 3: proposal as choose-from-lists, an LLM-Modulo loop. The model chooses ids and fills enumerated slots;
code assembles, builds, verifies and returns exact findings for bounded repairs.

Per round: one call picks ``ROUND`` ideas (anchor, target, scenario); then per idea one compile call, up to
``REPAIRS`` repairs, one adaptation, and only then a ``needs_new_op`` request in the promotion gate's case format.
Every request and answer is logged by the record/replay layer; this module writes no time or date.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from repoforge.intent import builder as B
from repoforge.intent import menu as MN
from repoforge.intent import model as M
from repoforge.intent import precheck as PC
from repoforge.intent import verify as V
from repoforge.irloop import common as K
from repoforge.irloop import funnel as F
from repoforge.irloop import llm

ROUND = 10
REPAIRS = 3
SYSTEM = ("You help design one small feature for a software library. You choose only from the lists given to you and "
          "answer only with JSON that follows the schema. Code, not you, decides whether a choice is correct.")


def _obj(props: dict[str, Any]) -> dict[str, Any]:
    return {"type": "object", "properties": props, "required": sorted(props), "additionalProperties": False}


def _enum(values: list[Any]) -> dict[str, Any]:
    return {"enum": list(dict.fromkeys(values))}


class Run:
    def __init__(self, repo: str, out: Path, mode: str, temperature: float = 0.0, seed: int = llm.SEED,
                 log_dir: Path | None = None) -> None:
        self.repo, self.out, self.temperature, self.seed = repo, out, temperature, seed
        self.model = M.load(repo)
        self.brief = (M.OUT / "model" / repo / "brief.txt").read_text(encoding="utf-8")
        self.env = F.Env(repo)
        llm.install(log_dir or out / "log", mode)
        pin = self.env.conf
        self.renders = bool(pin.get("renders_tests"))
        self.pin = {"adapter": pin["adapter"], "commit": pin["pin"], "tag": pin.get("tag") or ""}
        extra = tuple(n for g in K.read_json(pin["gaps"])["gaps"] for n in g.get("free_names") or [])
        self.extra_names = extra
        if self.renders:
            words = self.env.task_words()
            self.menu = MN.menu(lambda n: n not in words and self.env.ctx.novel(n),
                                lambda n: n not in words and n not in self.env.ctx.pin_words(), extra=())
            self.menu = PC.restrict(self.menu, PC.open_rules(self.env, K.sha(K.dumps(self.model))))
        else:  # no spec builder for this adapter: offer its exported symbols; only the idea step can run
            names = sorted(dict.fromkeys(s["name"] for s in self.model["surfaces"] if "." not in s["name"]))[:60]
            self.menu = {"targets": {n: {"text": "exported symbol", "rules": list(MN.RULES)} for n in names},
                         "names": {}, "type_names": []}
        self.anchors = [g["gap_id"] for g in self.model["gaps"] if g["evidence"]] + [
            "extend:" + c["id"] for c in self.model["capabilities"]
            if c["status"] in ("full", "partial") and c["peers"] and c["evidence"]]
        self.used_names: set[str] = set()

    def ask(self, role: str, prompt: str, schema: dict[str, Any], max_tokens: int) -> Any:
        c = llm.ask(role=role, system=SYSTEM, prompt=prompt, schema=schema, max_tokens=max_tokens,
                    temperature=self.temperature, seed=self.seed)
        try:
            return json.loads(c.text)
        except json.JSONDecodeError:
            return None

    # --- step 1: choose ideas ---------------------------------------------------------------------------------------

    def ideas(self, number: int, told: str, count: int) -> list[dict[str, Any]]:
        evidence = [e for g in self.model["gaps"] for e in g["evidence"]] + [
            e for c in self.model["capabilities"] if "extend:" + c["id"] in self.anchors for e in c["evidence"]]
        families = [f[0] for f in K.read_json("world/families.json")["families"]] + \
            [K.read_json("world/families.json")["default"]]
        item = _obj({"anchor": _enum(self.anchors), "family": _enum(families), "interacting_rules": _enum([1, 2, 3]),
                     "target": _enum(list(self.menu["targets"])),
                     "evidence": {"type": "array", "items": _enum(evidence), "minItems": 1, "maxItems": 3},
                     "scenario": {"type": "string", "maxLength": 420}})
        schema = _obj({"ideas": {"type": "array", "items": item, "minItems": count, "maxItems": count}})
        extends = [f"- extend:{c['id']} family={c['family']} ev={','.join(c['evidence'])} :: {c['name']}"
                   for c in self.model["capabilities"] if "extend:" + c["id"] in self.anchors]
        targets = [f"- {k}: {v['text']}; rules: {', '.join(v['rules'])}" for k, v in self.menu["targets"].items()]
        rules = [f"- {r.id}: {r.meaning}" for r in MN.RULES.values()]
        prompt = "\n".join([
            self.brief, "## Existing capabilities you may extend instead of a gap (anchor = extend:...)", *extends,
            "", "## Targets: where a feature can attach, and the rules each allows", *targets,
            "", "## Rules (the only behaviour that can be built)", *rules, "", told, "",
            f"## Task (round {number})",
            f"Propose {count} different feature ideas. For each: anchor (a gap_id above, or extend:... ), the target "
            "it attaches to, the coverage grid cell you aim for (family, number of interacting rules; prefer empty "
            "cells), 1 to 3 evidence ids OF THAT ANCHOR, and a 2-3 sentence user scenario. Each idea must be "
            "buildable from the target's rules, and different from what is already built and from each other."]) + "\n"
        got = self.ask(f"ideas-{number}", prompt, schema, 6000)
        return (got or {}).get("ideas") or []

    # --- step 2 and 3: compile, repair, adapt ------------------------------------------------------------------------

    def names_for(self, target: str) -> dict[str, list[str]]:
        return {r: [n for n in self.menu["names"][r] if n not in self.used_names]
                for r in self.menu["targets"][target]["rules"] if r in self.menu["names"]}

    def free_types(self) -> list[str]:
        return [n for n in self.menu["type_names"] if n not in self.used_names]

    def compile_schema(self, targets: list[str]) -> dict[str, Any]:
        infos = [self.menu["targets"][t] for t in targets]
        rules = [r for i in infos for r in i["rules"]]
        names = [n for t in targets for ns in self.names_for(t).values() for n in ns]
        templates = [t[0] for r in rules if r in MN.TEMPLATES for t in MN.TEMPLATES[r]] + \
            [t[0] for t in MN.E.HELP_TEMPLATES]
        rule = _obj({"rule": _enum(rules), "name": _enum(names + ["none"]),
                     "limit": _enum(["none"] + [str(v) for r in rules for v in MN.RULES[r].limits]),
                     "pattern": _enum(["none"] + list(MN.E.PATTERNS)),
                     "template": _enum(["none"] + templates),
                     "error_class": _enum(["none"] + list(MN.E.ERROR_CLASSES)),
                     "unit": _enum(["none"] + list(MN.UNIT_SETS) + list(MN.E.UNITS))})
        return _obj({"expressible": {"type": "boolean"}, "why_not": {"type": "string", "maxLength": 300},
                     "target": _enum(targets), "param_name": _enum([n for i in infos for n in i["param_names"]]),
                     "type_name": _enum(["none"] + self.free_types()),
                     "rules": {"type": "array", "items": rule, "minItems": 0, "maxItems": 3}})

    def compile_prompt(self, idea: dict[str, Any], targets: list[str], note: str) -> str:
        lines = ["# Turn one feature idea into choices from lists", "", "## Idea", idea.get("scenario") or "",
                 f"Aimed cell: {idea.get('family')} with {idea.get('interacting_rules')} interacting rule(s).", "",
                 "## What the library always does (inserted by code; do not choose it)"]
        lines += [f"- {r['rule']}" for r in self.model["implied_rules"]]
        for t in targets:
            info = self.menu["targets"][t]
            lines += ["", f"## Target {t}: {info['text']}", f"param_name: one of {', '.join(info['param_names'])}"]
            if MN.TARGETS[t]["domain"] == "typed":
                lines.append(f"type_name: one of {', '.join(self.free_types())}")
                lines += [f"Constraint: {a} may only be chosen together with {b}."
                          for a, b in MN.TYPED_REQUIRES.items() if a in info["rules"]]
                lines += [f"Constraint: choose at most one of {', '.join(sorted(g))}." for g in MN.TYPED_EXCLUSIVE
                          if g <= set(info["rules"])]
            names = self.names_for(t)
            for rid in info["rules"]:
                r = MN.RULES[rid]
                slots = []
                if rid in names:
                    slots.append(f"name: {', '.join(names[rid])}")
                if r.limits:
                    slots.append(f"limit: {', '.join(map(str, r.limits))}")
                if rid == "pattern":
                    slots.append(f"pattern: {', '.join(MN.E.PATTERNS)}")
                if "unit" in r.slots:
                    slots.append("unit: " + ", ".join(MN.UNIT_SETS if rid == "units" else MN.E.UNITS))
                if "template" in r.slots:
                    pool = MN.E.HELP_TEMPLATES if rid == "help-show" else MN.TEMPLATES[rid]
                    slots.append("template: " + ", ".join(x[0] for x in pool))
                if "error_class" in r.slots:
                    slots.append("error_class: bad_parameter, usage")
                lines.append(f"- rule {rid}: {r.meaning}. " + ("; ".join(slots) if slots else "no slots"))
        lines += ["", "Choose 1 to 3 rules, each rule at most once, each with its own keyword name where the rule has "
                  "one. Use \"none\" for a slot the rule does not have. Set expressible=false only if no choice of "
                  "these rules serves the scenario, and say in why_not what behaviour is missing."]
        if note:
            lines += ["", note]
        return "\n".join(lines) + "\n"

    def attempt(self, pid: str, idea: dict[str, Any], got: Any, accepted: dict[str, Any], trial: int) \
            -> tuple[list[dict[str, str]], dict[str, Any] | None, list[str], Any]:
        """(findings, spec, slot defaults filled, feature) for one compile answer."""
        if got is None:
            return [{"rule": "answer", "node": "-", "expected": "JSON of the schema", "found": "invalid"}], None, [], None
        if not got.get("expressible", True):
            return [{"rule": "not-expressible", "node": "-", "expected": "a choice of rules",
                     "found": got.get("why_not") or "-"}], None, [], None
        bad = MN.choice_problems(got, self.menu)
        taken = [r.get("name") for r in got.get("rules") or [] if r.get("name") in self.used_names]
        if str(got.get("target")).startswith("type-") and got.get("type_name") in self.used_names:
            taken.append(got["type_name"])
        bad += [{"rule": "menu", "node": "name", "expected": "a name no earlier idea used", "found": n} for n in taken]
        if bad:
            return bad, None, [], None
        try:
            spec, filled = MN.assemble(got, self.pin)
            spec, _ = B.complete(spec, self.pin["adapter"])
        except Exception as exc:  # noqa: BLE001  (a combination the assembler cannot state is a finding)
            return [{"rule": "assemble", "node": "rules", "expected": "a combination code can assemble",
                     "found": f"{type(exc).__name__}: {exc}"[:200]}], None, [], None
        if spec["id"] in {r.id for r in accepted.values()}:
            return [{"rule": "duplicate", "node": "id", "expected": "a new keyword name",
                     "found": spec["id"]}], None, [], None
        found = B.findings(spec, self.pin["adapter"])
        if found:
            return found, spec, filled, None
        rec = V.new_record(f"{pid}-t{trial}", "intent-trial")
        f = V.static_checks(self.env, rec, spec, accepted, self.out / "trials" / rec["pid"])
        if f is None:
            step = rec["steps"][rec["stopped_at"]]
            detail = {k: v for k, v in step.items() if k not in ("ok", "reason", "pin")}
            return [{"rule": f"verify-{rec['stopped_at']}", "node": "-", "expected": "passes " + rec["stopped_at"],
                     "found": f"{rec['stop_reason']} {json.dumps(detail, default=str)[:400]}"}], spec, filled, None
        return [], spec, filled, f

    def compile(self, pid: str, idea: dict[str, Any], accepted: dict[str, Any]) -> dict[str, Any]:
        target = idea["target"]
        history: list[dict[str, Any]] = []
        note = ""
        spec_seen = None
        for trial in range(1 + REPAIRS + 1):
            # bool(): "history and ..." is the history list itself while it is empty, and that turns true once filled
            adapting = trial == 1 + REPAIRS or bool(history and history[-1]["findings"][0]["rule"] == "not-expressible")
            targets = list(self.menu["targets"]) if adapting else [target]
            if adapting:
                note = ("## Closest expressible variant\nThe idea above could not be built. Choose the closest variant "
                        "that still serves the scenario; you may choose another target.\nWhat failed:\n"
                        + json.dumps(history[-1]["findings"], ensure_ascii=False)[:900])
                # a short list keeps the prompt small: the idea's target and the targets of the same parameter kind
                kind = MN.TARGETS[target]["domain"]
                targets = [t for t in self.menu["targets"] if t == target or MN.TARGETS[t]["domain"] in (kind, "typed")]
            got = self.ask(f"{'adapt' if adapting else 'compile'}-{pid}-{trial}",
                           self.compile_prompt(idea, targets, note), self.compile_schema(targets), 900)
            bad, spec, filled, f = self.attempt(pid, idea, got, accepted, trial)
            history.append({"trial": trial, "adapting": bool(adapting), "choice": got, "findings": bad,
                            "slot_defaults": filled})
            if spec is not None:
                spec_seen = spec
            if f is not None:
                self.used_names |= {r.get("name") for r in got.get("rules") or [] if r.get("name") not in (None, "none")}
                if got["target"].startswith("type-"):
                    self.used_names.add(got["type_name"])
                return {"status": "compiled", "trials": history, "spec": spec, "feature": f}
            if adapting:
                break
            note = ("## Your previous answer was rejected by code. Fix exactly these findings.\n"
                    + json.dumps(bad, ensure_ascii=False)[:1200] + "\nPrevious answer: "
                    + json.dumps(got, ensure_ascii=False)[:900])
        return {"status": "failed", "trials": history, "spec": spec_seen, "feature": None}

    # --- only then: ask for a new operation ---------------------------------------------------------------------------

    def request_op(self, pid: str, idea: dict[str, Any], why: str) -> dict[str, Any]:
        param = _obj({"name": {"type": "string"}, "type": _enum(["str", "int", "bool", "list[str]"])})
        case = _obj({"expr": {"type": "string"}, "value": {"type": "string"}})
        schema = _obj({"purpose": {"type": "string", "maxLength": 240}, "op_name": {"type": "string"},
                       "params": {"type": "array", "items": param, "minItems": 1, "maxItems": 4},
                       "returns": _enum(["str", "int", "bool"]),
                       "examples": {"type": "array", "items": case, "minItems": 3, "maxItems": 3}})
        prompt = "\n".join([
            "# A feature idea needs an operation the catalogue lacks", "", idea.get("scenario") or "",
            "What was missing: " + why[:600], "",
            "Describe ONE pure operation that would make it expressible: purpose; op_name (snake_case); typed params; "
            "return type; and 3 examples. Each example is expr = ONE Python call of op_name whose arguments are "
            "LITERALS only (strings, numbers, True/False, lists of strings; no names, no functions), and value = the "
            "Python literal it returns."]) + "\n"
        got = self.ask(f"new-op-{pid}", prompt, schema, 900)
        if got is None:
            return {"valid_cases": 0, "request": None}
        from repoforge.promote.calibrate import Unparsed, parse_case

        good = 0
        for i, e in enumerate(got["examples"]):
            try:
                parse_case({"id": str(i), "setup": "", "expr": e["expr"], "expect": {"value": e["value"]}},
                           got["op_name"])
                good += 1
            except (Unparsed, SyntaxError, ValueError):
                pass
        return {"valid_cases": good, "request": got}


def run(repo: str, n: int, out: Path, mode: str = "live", temperature: float = 0.0, seed: int = llm.SEED,
        log=print, log_dir: Path | None = None, stop=None) -> dict[str, Any]:  # noqa: ANN001
    """Stages 3 and 4 for ``n`` ideas. Writes ``intents/<pid>.json`` (one per idea) and ``intents.json``."""
    r = Run(repo, out, mode, temperature, seed, log_dir=log_dir)
    accepted: dict[str, Any] = {}
    rows: list[dict[str, Any]] = []
    renders = r.renders
    filled_cells: list[str] = []
    for number in range(1, (n + ROUND - 1) // ROUND + 1):
        count = min(ROUND, n - len(rows))
        told = ""
        if rows:
            told = ("## Earlier rounds already filled these (choose others)\n- cells: "
                    + (", ".join(sorted(set(filled_cells))) or "none")
                    + "\n- anchors used: " + ", ".join(sorted({x["idea"]["anchor"] for x in rows}))
                    + f"\n- targets used: {', '.join(sorted({x['idea']['target'] for x in rows}))}")
        ideas = r.ideas(number, told, count)
        for k, idea in enumerate(ideas, 1):
            if stop is not None and stop():  # intents.json is not written: the stage is not finished
                return {"repo": repo, "ideas": len(rows), "stopped": True}
            pid = f"intent-r{number}-{k:02d}"
            rec = V.new_record(pid, "intent", idea=idea)
            result: dict[str, Any] = {"status": "no_code_placement", "trials": [], "spec": None, "feature": None}
            if renders:
                result = r.compile(pid, idea, accepted)
            rec["trials"] = result["trials"]
            rec["compile_status"] = result["status"]
            if result["status"] == "compiled":
                f = V.verify(r.env, r.model, rec, result["spec"], accepted, out, idea=idea)
                if f is not None:
                    accepted[pid] = f
                if rec.get("cell"):
                    filled_cells.append(f"{rec['cell']['family']} x {rec['cell']['interacting']}")
            elif renders:
                last = result["trials"][-1]["findings"]
                # a menu or verification failure is not a missing operation; only "not expressible" asks for one
                if any(t["findings"] and t["findings"][0]["rule"] == "not-expressible" for t in result["trials"]):
                    why = next(t["findings"][0]["found"] for t in result["trials"]
                               if t["findings"][0]["rule"] == "not-expressible")
                    rec["needs_new_op"] = r.request_op(pid, idea, why)
                    rec["no_spec_reason"] = "needs_new_op"
                else:
                    rec["no_spec_reason"] = "repairs_exhausted:" + last[0]["rule"]
                V.verify(r.env, r.model, rec, None, accepted, out, idea=idea)
            else:  # no code placement for this adapter: record how far the idea gets
                ok, why, detail = V.ground(r.env, r.model, rec, idea, [])
                rec["grounding"] = detail
                F.step(rec, "grounded", ok, why)
                F.step(rec, "valid", False, "no_spec_builder_surface_for_this_adapter")
            K.write(out / "intents" / f"{pid}.json", K.dumps(rec))
            rows.append(rec)
            log(f"{pid} {idea['target']} -> {result['status']} {rec['stopped_at'] or 'certified'} "
                f"{rec['stop_reason'] or ''} ({len(result['trials'])} trials)", flush=True)
    K.write(out / "intents.json", K.dumps(rows))
    certified = [x["pid"] for x in rows if x["steps"].get("certified", {}).get("ok")]
    return {"repo": repo, "ideas": len(rows), "certified": certified}
