"""``repoforge ops draft`` (v2.0 Stage 1c): a model drafts a whole operation; code decides.

Order: the group's items are split into calibration and held-out **before** drafting (held-out items are never shown
to the drafting model); the model writes every plug-in file; the checks run in order and stop at the first failure;
on a failure the error (held-out still hidden) goes back to the model, up to ``attempts`` times. Every answer is in
the run's decision log, so ``--mode replay`` re-runs the checks with no model.

The plug-in contract (typed, so the Lean check needs no JSON parsing in Lean):
* ``schema.py``: ``FIELDS = {name: type}``, ``INPUT = type``, ``OUTPUT = type``; types are ``str``, ``int``,
  ``bool``, ``list[str]``, ``list[int]``. Read by code from the AST (never executed on the host).
* ``semantics.py``: ``def evaluate(args: dict, value)``; ``raise ValueError`` rejects an input.
* ``laws.py``: ``ARGS`` and ``VALUES`` Hypothesis strategies and ``law_*(evaluate, args, value)`` functions.
* ``cases.py``: ``def derive(args) -> list`` (boundary values); ``mutants.py``: ``def mutants(args)`` ->
  ``[(kind, rule it breaks, new args)]``; ``instruction.yaml``; the factory binding (text; never executed here).
* ``lean/Model.lean``: ``structure Args`` with the same fields, ``def run (a : Args) (v : <INPUT>) : <OUTPUT>``
  and the laws as theorems; core Lean only.
"""

from __future__ import annotations

import ast
import hashlib
import json
import shutil
import subprocess
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from repoforge import catalogue as C
from repoforge.catalogue import sandbox as SB
from repoforge.adapters import world_targets as _A
from repoforge.catalogue.harness_src import HARNESS
from repoforge.world import paths as WP
from repoforge.world.schema import DocsEvidence, WorldGraph, canonical_json

RUNS = C.ROOT / "runs" / "ops"
TYPES = {"str": "String", "int": "Int", "bool": "Bool", "list[str]": "List String", "list[int]": "List Int"}
FILES = {"schema_py": "schema.py", "semantics_py": "semantics.py", "laws_py": "laws.py", "cases_py": "cases.py",
         "mutants_py": "mutants.py", "instruction_yaml": "instruction.yaml", "lean": "lean/Model.lean",
         _A.BINDING_KEY: _A.BINDING_FILE}
CHECKS = ("safety", "schema", "laws", "lean", "gate_a", "factory", "regression")


@dataclass
class DraftSettings:
    run_id: str
    group: str
    from_run: str  # the world update whose operation queue holds the group
    source: str = "local"
    model: str = "gemma4:31b"
    attempts: int = 5
    examples: int = 2000
    lean_n: int = 1000
    started: str = ""
    retry_v: int = 1  # 1: a generic retry prompt (old runs replay unchanged); 2: the retry names the failed check


RETRY_V = 4  # new live drafts (2: the retry names the failed check; 3: no absolute paths in check output;
#              4: the binding is a comment-only Python file, B8 / V20-D30)

def _w(p: Path, obj: Any) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(canonical_json(obj), encoding="utf-8", newline="\n")


# --- the group ------------------------------------------------------------------------------------------------

def load_group(s: DraftSettings) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    upd = WP.ROOT / "runs" / "world" / s.from_run
    p = upd / "world" / "updates" / s.from_run / "09-operations.json"
    if not p.is_file():
        p = upd / "steps" / "09-operations.json"
    ops = json.loads(p.read_text(encoding="utf-8"))
    grp = next((g for g in ops["groups"] if g["purpose"] == s.group), None)
    if grp is None:
        raise ValueError(f"no group {s.group!r} in {s.from_run}; groups: {[g['purpose'] for g in ops['groups']]}")
    g = WorldGraph.load(upd / "world" / "graph")
    caps = {c.id: c for c in g.capabilities}
    ev = {e.id: e for e in g.evidence}
    quotes: dict[str, list[str]] = {}
    for e in g.edges:
        if getattr(e, "kind", "") == "has":
            for x in e.evidence_ids:
                if isinstance(ev.get(x), DocsEvidence):
                    quotes.setdefault(e.capability, []).append(ev[x].excerpt[:300])
    items = []
    for it in sorted({(i["capability"]) for i in grp["items"]}):
        c = caps[it]
        items.append({"id": it, "name": c.name, "rule": c.rule.model_dump(),
                      "examples": [x.model_dump() for x in c.examples], "quotes": sorted(quotes.get(it, []))[:3],
                      "targets": sorted({i["target"] for i in grp["items"] if i["capability"] == it})})
    return grp, items


def split(group: str, items: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Deterministic: order by SHA-256(group, item id); the last third (at least 1 when there are 2+) is held out."""
    order = sorted(items, key=lambda i: hashlib.sha256((group + "|" + i["id"]).encode()).hexdigest())
    k = 0 if len(order) < 2 else max(1, len(order) // 3)
    return order[:len(order) - k], order[len(order) - k:]


# --- the model's question ---------------------------------------------------------------------------------------

SYSTEM = ("You write one new operation for a typed specification language, as a plug-in of small Python files and "
          "one Lean file. Answer with one JSON object that matches the schema, nothing else. Use only the Python "
          "standard library modules math, re, string, itertools, functools, collections, typing, json, operator, "
          "textwrap, enum, and hypothesis.strategies in laws.py. No I/O, no eval, no reflection. Lean: core only, "
          "no imports, no sorry.")

CONTRACT = """Plug-in contract:
- schema.py: FIELDS = {"<arg>": "<type>", ...}; INPUT = "<type>"; OUTPUT = "<type>". Types: str, int, bool, list[str], list[int].
- semantics.py: def evaluate(args: dict, value): returns the OUTPUT for the INPUT value; raise ValueError to reject an input.
- laws.py: from hypothesis import strategies as st; ARGS = st.fixed_dictionaries({...}); VALUES = <strategy of INPUT>;
  def law_<name>(evaluate, args, value): assert <property>   (2 to 4 laws; a ValueError from evaluate is allowed)
- cases.py: def derive(args) -> list of boundary INPUT values.
- mutants.py: def mutants(args) -> list of (kind, "the rule it breaks", new_args)  (each a plausible wrong variant).
- instruction.yaml: summary and a task-instruction template for the operation.
- lean (lean/Model.lean): structure Args where <the same fields, String/Int/Bool/List String/List Int>;
  def run (a : Args) (v : <INPUT type>) : <OUTPUT type>; and each law as a theorem with a complete proof.
- @BINDING_KEY@: how the op maps onto a @BINDING_REPO@ parameter (text; it is not executed in these checks).
- gate_cases: for EVERY example of every item below: {"item": id, "args": JSON object text, "value": JSON text of the
  INPUT, "expected": JSON text of the OUTPUT, or "ValueError" when the example says the input is rejected}."""
CONTRACT = CONTRACT.replace("@BINDING_KEY@", _A.BINDING_KEY).replace("@BINDING_REPO@", _A.BINDING_REPO)
# V20-D30 (B8): the line above calls the binding "text", but every .py file is linted as Python, so a prose binding
# failed the safety check. From retry_v 4 the contract says what the shipped bindings are: a Python file of comments
# and a docstring. Older runs keep the old wording so their recorded prompts replay.
BINDING_TEXT_LINE = (f"- {_A.BINDING_KEY}: how the op maps onto a {_A.BINDING_REPO} parameter (text; it is not "
                     "executed in these checks).")
BINDING_PY_LINE = (f"- {_A.BINDING_KEY}: how the op maps onto a {_A.BINDING_REPO} parameter, as a Python file "
                   f"({_A.BINDING_FILE}) holding only a module docstring and # comments: it is linted as Python "
                   "(no imports, no code) and not executed in these checks.")
assert BINDING_TEXT_LINE in CONTRACT


def contract(retry_v: int = 1) -> str:
    return CONTRACT.replace(BINDING_TEXT_LINE, BINDING_PY_LINE) if retry_v >= 4 else CONTRACT


def schema() -> dict[str, Any]:
    props = {k: {"type": "string"} for k in FILES}
    props["gate_cases"] = {"type": "array", "maxItems": 40, "items": {
        "type": "object", "required": ["item", "args", "value", "expected"], "additionalProperties": False,
        "properties": {"item": {"type": "string"}, "args": {"type": "string"}, "value": {"type": "string"},
                       "expected": {"type": "string"}}}}
    return {"type": "object", "required": [*FILES, "gate_cases"], "additionalProperties": False, "properties": props}


def examples_text() -> str:
    ex = C.SRC_EXT / "count_value"
    return ("Worked example 1 (an existing extension's schema and semantics, for style only; its interface is older "
            "than the contract above):\n" + (ex / "schema.py").read_text(encoding="utf-8")[:1500] + "\n" +
            (ex / "semantics.py").read_text(encoding="utf-8")[:1800] + "\nWorked example 2 (a function op's laws):\n" +
            (C.SRC_EXT / "wrap_bulleted_list" / "laws.py").read_text(encoding="utf-8")[:1800])


def prompt(grp: dict[str, Any], cal: list[dict[str, Any]], retry_v: int = 1) -> str:
    items = json.dumps(cal, indent=1, sort_keys=True)
    return (f"Gap group: {grp['purpose']} ({len(cal)} items shown). Each item is a behaviour that peer libraries "
            f"document (rule, examples, quotes) and that no operation of the language covers yet.\n\n{items}\n\n"
            f"{contract(retry_v)}\n\nThe IR today has core operations for parameters (strip, split, choice, validate, default, "
            "parse, config_lookup, ...) and function ops; this new operation must express the common rule of the "
            f"items above.\n\n{examples_text()}\n\nWrite the whole plug-in.")


# --- checks -----------------------------------------------------------------------------------------------------

def static_schema(src: str) -> tuple[dict[str, str], str, str] | str:
    try:
        tree = ast.parse(src)
    except SyntaxError as exc:
        return f"schema.py: {exc.msg}"
    vals: dict[str, Any] = {}
    for n in tree.body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            try:
                vals[n.targets[0].id] = ast.literal_eval(n.value)
            except ValueError:
                return f"schema.py: {n.targets[0].id} must be a literal"
    f, i, o = vals.get("FIELDS"), vals.get("INPUT"), vals.get("OUTPUT")
    if not isinstance(f, dict) or not f or not all(isinstance(k, str) and k.isidentifier() for k in f):
        return "schema.py: FIELDS must be a non-empty dict of identifier -> type"
    bad = [t for t in [*f.values(), i, o] if t not in TYPES]
    if bad:
        return f"schema.py: unknown types {bad}; use {list(TYPES)}"
    return f, i, o


def conforms(t: str, v: Any) -> bool:
    if t == "str":
        return isinstance(v, str)
    if t == "int":
        return isinstance(v, int) and not isinstance(v, bool)
    if t == "bool":
        return isinstance(v, bool)
    inner = t[5:-1]
    return isinstance(v, list) and all(conforms(inner, x) for x in v)


def lean_lit(t: str, v: Any) -> str:
    if t == "str":
        return lean_str(v)
    if t == "int":
        return str(v) if v >= 0 else f"({v})"
    if t == "bool":
        return "true" if v else "false"
    inner = t[5:-1]
    return "([" + ", ".join(lean_lit(inner, x) for x in v) + "] : List " + TYPES[inner] + ")"


def lean_repr(t: str, v: Any) -> str:
    """What Lean's ``repr`` prints for the value (for the evaluator comparison)."""
    if t == "str":
        return lean_str(v)
    if t in ("int", "bool"):
        return lean_lit(t, v).strip("()")
    inner = t[5:-1]
    return "[" + ", ".join(lean_repr(inner, x) for x in v) + "]"


def lean_str(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t") + '"'


def ascii_ok(v: Any) -> bool:
    if isinstance(v, str):
        return all(32 <= ord(ch) < 127 for ch in v)
    if isinstance(v, list):
        return all(ascii_ok(x) for x in v)
    if isinstance(v, dict):
        return all(ascii_ok(x) for x in v.values())
    return True


def lean_check(model_src: str, typed: tuple[dict[str, str], str, str], inputs: list[list[Any]], work: Path,
               batch: int = 250, shown: Any = None) -> dict[str, Any]:
    """``shown`` rewrites Lean's output before it is recorded (and fed back to the model): from ``retry_v`` 3 it names
    files relative to the attempt (``lean/Model.lean``), never by an absolute local path (V20-D29)."""
    shown = shown or (lambda t: t)
    fields, ti, to = typed
    usable = [x for x in inputs if ascii_ok(x) and all(conforms(fields[k], x[0].get(k)) for k in fields)
              and conforms(ti, x[1]) and conforms(to, x[2])]
    work.mkdir(parents=True, exist_ok=True)
    base = work / "Model.lean"
    base.write_text(model_src, encoding="utf-8", newline="\n")
    p = subprocess.run(["lean", str(base)], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=600)
    if p.returncode != 0:
        return {"ok": False, "stage": "build", "error": shown(p.stdout + p.stderr)[-1200:]}
    if len(usable) < 1000:
        return {"ok": False, "stage": "evaluator", "error": f"only {len(usable)} usable seeded inputs (need 1000; "
                f"{len(inputs)} generated, the rest non-ASCII or off-type)"}
    mism, checked = [], 0
    for b in range(0, len(usable), batch):
        chunk = usable[b:b + batch]
        lines = [f"  IO.println ((repr (run ({{ {', '.join(f'{k} := {lean_lit(fields[k], a[k])}' for k in fields)} }} "
                 f": Args) {lean_lit(ti, v)})).pretty 100000)" for a, v, _ in chunk]
        f = work / f"Check{b // batch}.lean"
        f.write_text(model_src + "\n\ndef main : IO Unit := do\n" + "\n".join(lines) + "\n", encoding="utf-8",
                     newline="\n")
        r = subprocess.run(["lean", "--run", str(f)], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=900)
        if r.returncode != 0:
            return {"ok": False, "stage": "evaluator", "error": shown(r.stdout + r.stderr)[-1200:]}
        got = r.stdout.splitlines()
        for (a, v, want), g in zip(chunk, got, strict=False):
            checked += 1
            if g != lean_repr(to, want):
                mism.append({"args": a, "value": v, "python": lean_repr(to, want), "lean": g})
    ok = not mism and checked >= 1000
    return {"ok": ok, "checked": checked, "mismatches": len(mism), "examples": mism[:5],
            **({} if ok else {"stage": "evaluator"})}


# --- the run ----------------------------------------------------------------------------------------------------

class DraftRun:
    def __init__(self, s: DraftSettings, *, mode: str = "live", model: Any = None) -> None:
        self.s, self.mode = s, mode
        self.dir = RUNS / s.run_id
        self.out = self.dir if mode == "live" else self.dir / "replay"
        if model is None:
            from repoforge.world.llm import WorldModel
            from repoforge.world.update.pipeline import _env_file

            model = WorldModel(mode="live" if mode == "live" else "replay", log_dir=self.dir / "decisions",
                               calls_log=self.dir / "model-calls.jsonl", drafts_root=WP.DRAFTS, lock=WP.LOCK,
                               budget=s.attempts * 2 + 2, env_file=_env_file())
        self.model = model
        self.last_reason: str | None = None

    def ask(self, purpose: str, text: str) -> dict[str, Any] | None:
        def check(d: Any) -> str | None:
            for c in d.get("gate_cases", []):
                for k in ("args", "value"):
                    try:
                        json.loads(c[k])
                    except (ValueError, KeyError):
                        return f"gate_cases {k} is not JSON text"
            return None

        a = self.model.ask(stage="c1", purpose=purpose, system=SYSTEM, prompt=text, schema=schema(), check=check,
                           max_tokens=7000, tries=1)
        self.last_reason = None if a.ok else "; ".join(getattr(a, "reasons", None) or []) or "no valid answer"
        return a.data if a.ok else None

    def retry_text(self, base: str) -> str:
        if self.s.retry_v < 2:
            return base + "\n\nYour previous answer was not valid JSON for the schema. Answer again."
        return (base + "\n\nYour previous answer was rejected: " + str(self.last_reason)[:300] + ". Every \"args\" "
                "and \"value\" in gate_cases is itself JSON text: a string is written with its quotes, for example "
                "\"\\\"abc\\\"\", a number as 3, a list as \"[1, 2]\". Answer again.")

    def shown_paths(self, work: Path) -> Any:
        """How local paths appear in recorded check output. ``retry_v`` 3: relative (``lean/…``). Older runs recorded
        the live run's absolute paths, so a replay maps its own folder back to the live one to rebuild the same
        prompts."""
        if self.s.retry_v >= 3:
            return lambda t: t.replace(str(work) + "\\", "lean/").replace(str(work) + "/", "lean/").replace(str(work), "lean")
        if self.mode != "live":
            return lambda t: t.replace(str(self.out), str(self.dir))
        return None

    def model_check(self) -> None:
        """A live local draft runs only on the model it names (the settings file must configure that model)."""
        if self.mode != "live" or not hasattr(self.model, "_client"):
            return
        self.model._client()
        got = getattr(self.model, "model_name", None)
        if got != self.s.model:
            raise ValueError(f"the settings configure {got}, but this draft asked for {self.s.model}: set "
                             "REPOFORGE_OLLAMA_MODEL (or pass --model to match)")

    def run(self) -> dict[str, Any]:
        if self.mode == "live":
            if (self.dir / "run.json").exists():
                raise ValueError(f"run {self.s.run_id} exists")
            self.model_check()
            self.s.started = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
            self.s.retry_v = RETRY_V
            _w(self.dir / "run.json", asdict(self.s))
        grp, items = load_group(self.s)
        cal, held = split(self.s.group, items)
        _w(self.out / "split.json", {"calibration": [i["id"] for i in cal], "held_out": [i["id"] for i in held],
                                     "rule": "sha256(group|id) order; last third held out"})
        base = prompt(grp, cal, self.s.retry_v)
        attempts = []
        text = base
        final = None
        for n in range(1, self.s.attempts + 1):
            ans = self.ask(f"draft:{self.s.group}:{n}", text)
            if ans is None:
                attempts.append({"attempt": n, "stopped_at": "answer", "error": "no valid structured answer"})
                text = self.retry_text(base)
                continue
            res = self.check(ans, cal, held, n)
            attempts.append(res)
            _w(self.out / "attempts.json", attempts)
            if res["stopped_at"] is None:
                final = res
                break
            err = json.dumps(res["checks"][res["stopped_at"]], sort_keys=True)[:2500]
            text = (base + "\n\nYour previous plug-in (files below) failed the check `" + res["stopped_at"] +
                    "`:\n" + err + "\n\nPrevious files:\n" + json.dumps({k: ans[k] for k in FILES}, indent=1)[:9000] +
                    "\n\nFix it and answer with the whole plug-in again.")
        verdict = self.decide(final, attempts, grp, cal, held)
        _w(self.out / "result.json", verdict)
        return verdict

    def check(self, ans: dict[str, Any], cal: list[dict[str, Any]], held: list[dict[str, Any]], n: int) -> dict:
        d = self.out / "attempts" / str(n)
        op = d / "plugin"
        if op.exists():
            shutil.rmtree(op)
        for k, rel in FILES.items():
            p = op / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(ans[k], encoding="utf-8", newline="\n")
        checks: dict[str, Any] = {}
        res = {"attempt": n, "stopped_at": None, "checks": checks}

        def stop(name: str, info: Any) -> dict[str, Any]:
            checks[name] = info
            res["stopped_at"] = name
            return res

        # 1 safety
        lint = [e for k, rel in FILES.items() if rel.endswith(".py") for e in SB.lint_python(rel, ans[k])]
        lint += SB.lint_lean(ans["lean"])
        if lint:
            return stop("safety", {"ok": False, "lint": lint[:20]})
        checks["safety"] = {"ok": True, "lint": [], "sandbox": "container (see laws)"}
        # 2 types and schema
        typed = static_schema(ans["schema_py"])
        if isinstance(typed, str):
            return stop("schema", {"ok": False, "error": typed})
        fields, ti, to = typed
        cases, bad = [], []
        for c in ans["gate_cases"]:
            a, v = json.loads(c["args"]), json.loads(c["value"])
            exp = c["expected"] if c["expected"] == "ValueError" else _json(c["expected"])
            if not isinstance(a, dict) or set(a) != set(fields) or not all(conforms(fields[k], a[k]) for k in fields):
                bad.append(f"{c['item']}: args do not match FIELDS")
            elif not conforms(ti, v):
                bad.append(f"{c['item']}: value is not {ti}")
            cases.append({"item": c["item"], "args": a, "value": v, "expected": exp})
        cal_ids = {i["id"] for i in cal}
        missing = sorted(cal_ids - {c["item"] for c in cases})
        if bad or missing:
            return stop("schema", {"ok": False, "errors": bad[:10], "items_without_cases": missing})
        try:
            import repoforge.ir.models  # noqa: F401  (the existing IR still loads)
        except Exception as exc:  # noqa: BLE001
            return stop("schema", {"ok": False, "error": f"existing IR does not load: {exc}"})
        checks["schema"] = {"ok": True, "fields": fields, "input": ti, "output": to, "cases": len(cases)}
        # 3 laws, totality, determinism (sandbox)
        h = d / "harness"
        h.mkdir(parents=True, exist_ok=True)
        (h / "harness.py").write_text(HARNESS, encoding="utf-8", newline="\n")
        _w(h / "job.json", {"cases": [c for c in cases if c["item"] in cal_ids], "examples": self.s.examples,
                            "lean_n": self.s.lean_n * 2})
        sb_dir = op.parent / "sandbox-op"
        if sb_dir.exists():
            shutil.rmtree(sb_dir)
        sb_dir.mkdir()
        for f in ("semantics.py", "laws.py", "cases.py", "mutants.py"):
            shutil.copyfile(op / f, sb_dir / f)
        out = self.sandbox(sb_dir, h, d)
        lean_inputs = out.pop("lean_inputs", [])
        _w(d / "sandbox.json", out)
        if not out.get("ok", False) or out.get("stage"):
            return stop("laws", {"ok": False, "sandbox": out})
        law_bad = {k: v for k, v in out["laws"].items() if not v["ok"] or v["examples"] < self.s.examples}
        tot = out["totality"]
        if not out["laws"] or law_bad or tot["problems"]:
            return stop("laws", {"ok": False, "laws": out["laws"], "totality": tot,
                                 "why": "no laws" if not out["laws"] else "a law failed or ran fewer examples"
                                 if law_bad else "not total or not deterministic"})
        checks["laws"] = {"ok": True, "laws": out["laws"], "totality": tot, "mutants": out["mutants"]}
        # 4 Lean
        lc = lean_check(ans["lean"], typed, lean_inputs, d / "lean", shown=self.shown_paths(d / "lean"))
        if not lc["ok"]:
            return stop("lean", lc)
        checks["lean"] = lc
        # 5 Gate A: calibration, then the held-out items through a separate question with the operation frozen
        gate = out["gate"]
        cal_ok = all(g["ok"] for g in gate)
        held_res = self.held_out(ans, typed, held, op, d) if cal_ok else {"status": "not run"}
        checks["gate_a"] = {"calibration": {"agree": sum(g["ok"] for g in gate), "cases": len(gate),
                                            "disagree": [g for g in gate if not g["ok"]][:10]},
                            "held_out": held_res, "op_digest": _digest(op)}
        if not cal_ok or held_res.get("status") != "pass":
            res["stopped_at"] = "gate_a"
            return res
        # 6 factory proof, 7 regression
        checks["factory"] = {"ok": False, "status": "not run", "why": "the chooser menus cannot yet include a "
                             "catalogue plug-in (v2.0 blocker B5)"}
        res["stopped_at"] = "factory"
        return res

    def sandbox(self, op: Path, h: Path, d: Path) -> dict[str, Any]:
        """Replay re-executes the sandbox too (Hypothesis is derandomised, so the result must be the same)."""
        out = SB.run(op, h, d)
        _w(d / "sandbox-result.json", out)
        return out

    def held_out(self, ans: dict[str, Any], typed: tuple, held: list[dict[str, Any]], op: Path, d: Path) -> dict:
        if not held:
            return {"status": "not run", "why": "the group has one item: nothing to hold out"}
        digest = _digest(op)
        q = ("An operation is frozen; you may not change it. Its schema and semantics:\n" + ans["schema_py"] + "\n" +
             ans["semantics_py"] + "\n\nExpress each item below with this operation: for every example give "
             "{item, args (JSON object text), value (JSON text), expected (JSON text, or ValueError)}. Fill the other "
             "plug-in fields with empty strings.\n\n" + json.dumps(held, indent=1, sort_keys=True))
        a2 = self.ask(f"held-out:{self.s.group}:{d.name}", q)
        if a2 is None:
            return {"status": "fail", "why": "no valid answer for the held-out items"}
        fields, ti, _ = typed
        cases = []
        for c in a2["gate_cases"]:
            a, v = json.loads(c["args"]), json.loads(c["value"])
            if not isinstance(a, dict) or set(a) != set(fields) or not conforms(ti, v):
                return {"status": "fail", "why": f"{c['item']}: not expressible with the frozen schema"}
            cases.append({"item": c["item"], "args": a, "value": v,
                          "expected": c["expected"] if c["expected"] == "ValueError" else _json(c["expected"])})
        h = d / "harness-held"
        h.mkdir(parents=True, exist_ok=True)
        (h / "harness.py").write_text(HARNESS, encoding="utf-8", newline="\n")
        _w(h / "job.json", {"cases": cases, "examples": 10, "lean_n": 0})
        out = self.sandbox(op.parent / "sandbox-op", h, d / "held")
        unchanged = _digest(op) == digest
        gate = out.get("gate", [])
        ok = bool(gate) and all(g["ok"] for g in gate) and unchanged
        return {"status": "pass" if ok else "fail", "agree": sum(g["ok"] for g in gate), "cases": len(gate),
                "op_unchanged": unchanged, "disagree": [g for g in gate if not g["ok"]][:10]}

    def decide(self, final: dict | None, attempts: list[dict], grp: dict, cal: list, held: list) -> dict[str, Any]:
        last = final or (attempts[-1] if attempts else None)
        passed = final is not None and final["stopped_at"] is None
        prov = {"group": grp["purpose"], "items": [i["id"] for i in cal + held],
                "split": {"calibration": [i["id"] for i in cal], "held_out": [i["id"] for i in held]},
                "provider": self.s.source, "model": self.s.model, "attempts": len(attempts),
                "checks": {a["attempt"]: {"stopped_at": a.get("stopped_at")} for a in attempts if "attempt" in a},
                "gate_a": (last or {}).get("checks", {}).get("gate_a"), "factory_proof": None, "adopted_by": None,
                "proposed_by": "local model" if self.s.source == "local" else self.s.source}
        _w(self.out / "PROVENANCE.json", prov)
        return {"run": self.s.run_id, "group": self.s.group, "verdict": "candidate" if passed else "rejected",
                "attempts": len(attempts), "stopped_at": [a.get("stopped_at") for a in attempts],
                "note": "nothing enters the catalogue" if not passed else "catalogue candidate (adopt to use)"}


def _json(t: str) -> Any:
    try:
        return json.loads(t)
    except ValueError:
        return t


def _digest(op: Path) -> str:
    h = hashlib.sha256()
    for f in sorted(op.rglob("*")):
        if f.is_file():
            h.update(f.relative_to(op).as_posix().encode() + b"\0" + f.read_bytes() + b"\0")
    return h.hexdigest()


class HumanModel:
    """``--source human --from <dir>``: a person's plug-in folder answers the draft question (same checks; recorded
    as "person"). ``gate_cases.json`` holds the calibration cases; ``held_out_cases.json`` the held-out ones."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def ask(self, *, purpose: str, **_: Any) -> Any:
        from repoforge.world.llm import Answer

        name = "held_out_cases.json" if purpose.startswith("held-out") else "gate_cases.json"
        data = {k: (self.folder / rel).read_text(encoding="utf-8") if (self.folder / rel).is_file() else ""
                for k, rel in FILES.items()}
        data["gate_cases"] = json.loads((self.folder / name).read_text(encoding="utf-8"))
        return Answer(data, True, 1, 0)
