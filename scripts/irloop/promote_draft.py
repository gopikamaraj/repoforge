"""Stage 4: the model drafts one function-surface operation; code only stores the text and checks it.

Checks, in order, per draft round (feedback goes back to the model; at most ROUNDS rounds):
 1. screening: the Python may import only a short list and the Lean may not run anything (no #eval, IO, macros);
 2. Python laws and unit tests (pytest, isolated process);
 3. Lean: the definition and law proofs compile, with no sorry / admit / native_decide / axiom, standard axioms only;
 4. cross-check Lean against Python on 1,000 seeded inputs.
Then Gate A, with ``repoforge.promote.gate.run`` unchanged (its data folders pointed at this run's draft): the
calibration items first, the operation frozen, then the held-out item. Nothing is registered in the catalogue here.

usage: promote_draft.py [--mode live|replay]
"""

from __future__ import annotations

import ast
import json
import os
import random
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

from repoforge.irloop import common as K
from repoforge.irloop import llm

OUT = K.RESEARCH / "promotion"
ROUNDS = 4
SEED = 20261201
LEAN_DIR = K.ROOT / "lean"
ALLOWED_IMPORTS = {"__future__", "re", "typing", "math", "string", "dataclasses", "hypothesis", "semantics"}
BAD_NAMES = {"eval", "exec", "compile", "open", "__import__", "input", "globals", "locals", "getattr", "setattr",
             "vars", "breakpoint", "exit", "quit"}
LEAN_BANNED = re.compile(r"\b(sorry|admit|native_decide|axiom|unsafe|implemented_by|extern|initialize|run_cmd|run_tac|"
                         r"run_elab|elab|macro|macro_rules|syntax|IO|import)\b|#\w+")
PY_TYPES = {"str": "String", "int": "Int", "bool": "Bool", "list[str]": "List String"}
SYSTEM = "You design one small pure operation for a software library. You answer only with JSON that follows the schema."


def screen_python(src: str) -> list[str]:
    try:
        tree = ast.parse(src)
    except SyntaxError as exc:
        return [f"syntax error line {exc.lineno}: {exc.msg}"]
    bad = []
    for n in ast.walk(tree):
        mods = [a.name for a in n.names] if isinstance(n, ast.Import) else (
            [n.module or ""] if isinstance(n, ast.ImportFrom) else [])
        bad += [f"import of {m!r} is not allowed" for m in mods if m.split(".")[0] not in ALLOWED_IMPORTS]
        if isinstance(n, ast.Name) and n.id in BAD_NAMES:
            bad.append(f"name {n.id!r} is not allowed")
        if isinstance(n, ast.Attribute) and n.attr.startswith("__"):
            bad.append(f"attribute {n.attr!r} is not allowed")
    return sorted(set(bad))


def screen_lean(src: str) -> list[str]:
    code = re.sub(r"/-.*?-/", "", src, flags=re.S)
    code = re.sub(r"--[^\n]*", "", code)
    return sorted({f"banned in Lean: {m.group(0)}" for m in LEAN_BANNED.finditer(code)})


def draft_schema() -> dict[str, Any]:
    text = {"type": "string"}
    return {"type": "object", "properties": {
        "a_op_name": text, "b_summary": text,
        "c_params": {"type": "array", "minItems": 1, "maxItems": 4, "items": {"type": "object", "properties": {
            "name": text, "type": {"enum": list(PY_TYPES)}}, "required": ["name", "type"]}},
        "d_returns": {"enum": ["str", "int", "bool"]},
        "e_semantics_py": text, "f_laws_py": text, "g_unit_tests_py": text, "h_lean_def": text, "i_lean_laws": text},
        "required": ["a_op_name", "b_summary", "c_params", "d_returns", "e_semantics_py", "f_laws_py",
                     "g_unit_tests_py", "h_lean_def", "i_lean_laws"]}


def draft_prompt(items: list[dict[str, Any]], feedback: str, previous: str) -> str:
    p = ["Several feature proposals for a command-line library say they need an operation the catalogue lacks.",
         "Draft ONE pure operation that covers them. These are the proposals (calibration only):"]
    for it in items:
        p.append(json.dumps(it["new_op"], ensure_ascii=False))
    p += ["", "Fields of your answer:",
          "- a_op_name: snake_case. b_summary: one sentence.",
          "- c_params: the operation's parameters; types only str, int, bool, list[str]. Rules passed to the "
          "operation must be encoded with these types (for example one str per rule).",
          "- d_returns: str, int or bool.",
          "- e_semantics_py: a Python module defining `def evaluate(bound: dict) -> <returns>` where bound maps "
          "parameter names to values. Pure and total: it returns a value for every input of those types, never "
          "raises. Only the modules re, typing, math, string, dataclasses may be imported.",
          "- f_laws_py: pytest module with at least 3 laws as `test_law_*` functions using hypothesis "
          "(`from hypothesis import given, strategies as st`; `from semantics import evaluate`).",
          "- g_unit_tests_py: pytest module with `test_*` functions on fixed inputs (`from semantics import evaluate`).",
          "- h_lean_def: Lean 4 (v4.36, core library only, no Mathlib) code that defines `def apply` with the same "
          "parameters in the same order (String, Int, Bool, List String) and result type (String, Int, Bool), "
          "computing exactly what evaluate computes on ASCII input. No imports, no namespace line, no #eval.",
          "- i_lean_laws: Lean 4 `theorem` statements about apply for all inputs (the same laws), each with a full "
          "proof. No sorry, admit, native_decide or axiom."]
    if feedback:
        p += ["", "Your previous draft failed these checks:", feedback[:5000], "", "Previous draft:", previous[:6000]]
    return "\n".join(p) + "\n"


def run_pytest(work: Path, files: list[str]) -> tuple[bool, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("OLLAMA", "REPOFORGE"))}
    env.update(PYTHONPATH=str(work), PYTHONDONTWRITEBYTECODE="1")
    try:
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--rootdir", str(work),
                            "-c", os.devnull, "--hypothesis-seed", str(SEED), *files], cwd=work, env=env,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    except subprocess.TimeoutExpired:
        return False, "pytest did not finish in 300 s"
    return r.returncode == 0, (r.stdout + r.stderr)[-2500:]


def lean_run(path: Path, timeout: int = 600) -> tuple[int, str]:
    from repoforge.lean import certify as C

    try:
        r = subprocess.run([C.lake(), "env", "lean", str(path)], cwd=LEAN_DIR, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        return 1, "Lean did not finish in time"
    return r.returncode, re.sub(r"\x1b\[[0-9;]*m", "", r.stdout + r.stderr)


def lean_module(d: dict[str, Any]) -> str:
    return f"namespace IrLoopOp\n\n{d['h_lean_def'].strip()}\n\n{d['i_lean_laws'].strip()}\n\nend IrLoopOp\n"


def check_lean(d: dict[str, Any]) -> dict[str, Any]:
    from repoforge.lean import certify as C

    probe = LEAN_DIR / ".lake" / "irloop" / "Op.lean"
    names = re.findall(r"^\s*theorem\s+([\w']+)", d["i_lean_laws"], re.M)
    src = lean_module(d) + "".join(f"#print axioms IrLoopOp.{n}\n" for n in names)
    K.write(probe, src)
    code, out = lean_run(probe)
    flat = re.sub(r"\s+", " ", out)
    axioms = {}
    for m in re.finditer(r"'([\w.']+)' (?:depends on axioms: \[([^\]]*)\]|does not depend on any axioms)", flat):
        axioms[m.group(1).rsplit(".", 1)[-1]] = sorted(x.strip() for x in (m.group(2) or "").split(",") if x.strip())
    standard = all(set(a) <= C.STANDARD_AXIOMS for a in axioms.values())
    ok = code == 0 and bool(names) and set(names) <= set(axioms) and standard
    return {"ok": ok, "theorems": names, "axioms": axioms, "errors": out[:2500] if not ok else ""}


def random_value(rng: random.Random, t: str) -> Any:
    words = ["", "a", "ab", "abc", "data.txt", "data.jpg", "3", "10", "-1", "int", "range:1:5", "nonempty",
             "regex:[a-z]+", "len:3", " ", "x_1"]
    if t == "str":
        return rng.choice(words) if rng.random() < 0.7 else "".join(rng.choice("abc123.:_- ") for _ in range(rng.randrange(8)))
    if t == "int":
        return rng.randrange(-20, 21)
    if t == "bool":
        return rng.random() < 0.5
    return [random_value(rng, "str") for _ in range(rng.randrange(4))]


def lean_lit(v: Any) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return f"({v} : Int)"
    if isinstance(v, str):
        return json.dumps(v)
    return "[" + ", ".join(lean_lit(x) for x in v) + "]"


def crosscheck(d: dict[str, Any], work: Path, n: int = 1000) -> dict[str, Any]:
    rng = random.Random(SEED)
    params = d["c_params"]
    inputs = [[random_value(rng, p["type"]) for p in params] for _ in range(n)]
    runner = work / "run_py.py"
    K.write(runner, "import json,sys\nfrom semantics import evaluate\nnames=" + repr([p["name"] for p in params]) +
            "\nfor row in json.load(open(sys.argv[1],encoding='utf-8')):\n    try: print(json.dumps(evaluate(dict(zip(names,row)))))\n"
            "    except Exception as e: print(json.dumps('<raised '+type(e).__name__+'>'))\n")
    K.write(work / "inputs.json", json.dumps(inputs))
    env = {k: v for k, v in os.environ.items() if not k.startswith(("OLLAMA", "REPOFORGE"))}
    env.update(PYTHONPATH=str(work), PYTHONDONTWRITEBYTECODE="1", PYTHONHASHSEED="0")
    py = subprocess.run([sys.executable, str(runner), "inputs.json"], cwd=work, env=env, capture_output=True, text=True,
                        timeout=300).stdout.splitlines()
    probe = LEAN_DIR / ".lake" / "irloop" / "Cross.lean"
    body = lean_module({**d, "i_lean_laws": ""})
    body += "".join(f"#eval IrLoopOp.apply {' '.join(lean_lit(v) for v in row)}\n" for row in inputs)
    K.write(probe, body)
    code, out = lean_run(probe, 900)
    lines = [x for x in out.splitlines() if x.strip()]
    if code != 0 or len(lines) != n or len(py) != n:
        return {"ok": False, "inputs": n, "error": f"lean exit {code}, {len(lines)} lean lines, {len(py)} python lines: "
                                                   + out[:800]}

    def lean_value(s: str) -> Any:
        try:
            return json.loads(s)
        except json.JSONDecodeError:
            return s

    bad = [{"input": inputs[i], "python": json.loads(py[i]), "lean": lean_value(lines[i])} for i in range(n)
           if json.loads(py[i]) != lean_value(lines[i])]
    return {"ok": not bad, "inputs": n, "seed": SEED, "disagreements": len(bad), "examples": bad[:5]}


def cases_schema(d: dict[str, Any]) -> dict[str, Any]:
    text = {"type": "string"}
    return {"type": "object", "properties": {"cases": {"type": "array", "minItems": 3, "maxItems": 3, "items": {
        "type": "object", "properties": {"a_expr": text, "b_value": text}, "required": ["a_expr", "b_value"]}}},
        "required": ["cases"]}


def cases_for(d: dict[str, Any], item: dict[str, Any], pid: str) -> list[dict[str, Any]]:
    sig = ", ".join(f"{p['name']}: {p['type']}" for p in d["c_params"])
    prompt = "\n".join([
        f"An operation `{d['a_op_name']}({sig}) -> {d['d_returns']}` was defined: {d['b_summary']}",
        "Restate the three examples of this proposal as calls of that operation. a_expr is one Python call with literal "
        "arguments only; b_value is the Python literal the proposal's example output means for that return type "
        "(keep the proposal's meaning; do not change what it expects).",
        json.dumps(item["new_op"], ensure_ascii=False)]) + "\n"
    c = llm.ask(role=f"cases-{pid}", system=SYSTEM, prompt=prompt, schema=cases_schema(d), max_tokens=1500)
    try:
        rows = json.loads(c.text)["cases"]
    except (json.JSONDecodeError, KeyError):
        rows = []
    return [{"id": f"{pid}-{i}", "setup": "", "expr": r["a_expr"], "expect": {"value": r["b_value"]}}
            for i, r in enumerate(rows, 1)]


def gate_a(d: dict[str, Any], work: Path, demand: dict[str, Any], items: dict[str, Any]) -> dict[str, Any]:
    """``promote.gate.run`` unchanged: only the folders it reads are pointed at this run's draft."""
    import importlib.util

    from repoforge.ir import extensions as X
    from repoforge.promote import gate as G
    from repoforge.promote import paths as P

    name = d["a_op_name"]
    spec = importlib.util.spec_from_file_location("irloop_semantics", work / "semantics.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]  (screened above)

    class Op(X.FunctionOp):
        def evaluate(self, bound: dict[str, Any], a: Any) -> Any:
            try:
                return mod.evaluate(bound)
            except Exception as exc:  # noqa: BLE001
                raise __import__("repoforge.ir.function", fromlist=["Unsupported"]).Unsupported(str(exc)) from None

    Op.name = name
    Op.Args = __import__("pydantic").create_model("NoArgs")
    X.FUNCTION_NAMES = (*X.FUNCTION_NAMES, name)
    X._LOADED_FN[name] = Op()
    root = work.parent / "gate"
    P.ROOT, P.DATA = K.ROOT, root
    G.OPS_ROOT = work.parent / "op"
    rows = []
    for role, pids in (("calibration", demand["calibration"]), ("held-out", [demand["held_out"]])):
        for pid in pids:
            fspec = {"id": pid, "kind": "function", "owner": "click", "name": name, "summary": d["b_summary"],
                     "params": [{"name": p["name"], "type": p["type"]} for p in d["c_params"]],
                     "ops": [{"id": "r", "op": "extension", "ext": name, "args": {}}], "returns": "r"}
            cases = cases_for(d, items[pid], pid)  # the held-out item is restated only after the draft is final
            K.write(root / "specs" / f"{pid}.json", K.dumps(fspec))
            K.write(root / "cases" / f"{pid}.json", K.dumps({"cases": cases}))
            rows.append({"id": pid, "role": role, "spec": (root / "specs" / f"{pid}.json").relative_to(K.ROOT).as_posix(),
                         "cases": (root / "cases" / f"{pid}.json").relative_to(K.ROOT).as_posix()})
    surface = G.SURFACE
    # the digest covers the op package and the function surface, as the gate does
    G.OPS_ROOT.mkdir(parents=True, exist_ok=True)
    group = {"group": "g:irloop", "op": name, "frozen_commit": None, "items": rows}
    K.write(G.group_file("g:irloop"), K.dumps(group))
    K.write(G.OPS_ROOT / name / "semantics.py", (work / "semantics.py").read_text(encoding="utf-8"))
    group["frozen_digest"] = G.op_digest(name)
    K.write(G.group_file("g:irloop"), K.dumps(group))
    assert surface.is_file()
    return G.run("g:irloop")


def main() -> None:
    mode = sys.argv[sys.argv.index("--mode") + 1] if "--mode" in sys.argv else "live"
    demand = K.read_json("docs/research/ir-loop/promotion/demand.json")
    rows = {r["pid"]: r["item"] for r in K.read_json("docs/research/ir-loop/propose/click-v2/proposals.json")}
    llm.install(OUT / "log", mode)
    calib = [rows[i] for i in demand["calibration"]]
    feedback, previous = "", ""
    history: list[dict[str, Any]] = []
    passed_draft: tuple[dict[str, Any], Path] | None = None
    last_runnable: tuple[dict[str, Any], Path] | None = None
    for r in range(1, ROUNDS + 1):
        c = llm.ask(role=f"promote-draft-{r}", system=SYSTEM, prompt=draft_prompt(calib, feedback, previous),
                    schema=draft_schema(), max_tokens=8000)
        info: dict[str, Any] = {"round": r, "tokens_out": c.tokens_out, "checks": {}}
        history.append(info)
        try:
            d = json.loads(c.text)
        except json.JSONDecodeError as exc:
            info["checks"]["json"] = f"invalid: {exc.msg}"
            feedback, previous = "The answer was not valid JSON (too long?). Answer shorter.", ""
            continue
        work = OUT / f"round{r}" / "files"
        K.write(work / "semantics.py", d["e_semantics_py"])
        K.write(work / "test_laws.py", d["f_laws_py"])
        K.write(work / "test_unit.py", d["g_unit_tests_py"])
        K.write(work / "Op.lean.txt", lean_module(d))
        K.write(work / "draft.json", K.dumps(d))
        info["op"] = d["a_op_name"]
        bad = [f"semantics: {x}" for x in screen_python(d["e_semantics_py"])]
        bad += [f"laws: {x}" for x in screen_python(d["f_laws_py"])] + [f"unit: {x}" for x in screen_python(d["g_unit_tests_py"])]
        lean_bad = screen_lean(d["h_lean_def"] + "\n" + d["i_lean_laws"])
        if not re.fullmatch(r"[a-z][a-z0-9_]{2,40}", d["a_op_name"]):
            bad.append("a_op_name is not snake_case")
        info["checks"]["screening"] = bad + lean_bad or "ok"
        problems = bad + lean_bad
        if not bad:
            ok, out = run_pytest(work, ["test_laws.py", "test_unit.py"])
            info["checks"]["python_laws_and_tests"] = "ok" if ok else out
            n_laws = len(re.findall(r"^def test_law_", d["f_laws_py"], re.M))
            info["checks"]["laws"] = n_laws
            if not ok:
                problems.append("Python laws / unit tests failed:\n" + out)
            if n_laws < 3:
                problems.append("fewer than 3 test_law_ functions")
            last_runnable = (d, work)
        if not lean_bad and not bad:
            lean = check_lean(d)
            info["checks"]["lean_proofs"] = "ok" if lean["ok"] else lean["errors"]
            info["checks"]["lean_theorems"] = lean["theorems"]
            if not lean["ok"]:
                problems.append("Lean proofs failed:\n" + lean["errors"])
            x = crosscheck(d, work)
            info["checks"]["crosscheck"] = x
            if not x["ok"]:
                problems.append("Lean and Python disagree: " + json.dumps(x)[:1200])
        info["passed"] = not problems
        print(f"round {r}: {info['op']}: " + ("all checks passed" if not problems else
                                              "; ".join(p.split(":")[0] for p in problems)), flush=True)
        K.write(OUT / "rounds.json", K.dumps(history))
        if not problems:
            passed_draft = (d, work)
            break
        feedback = "\n\n".join(problems)
        previous = json.dumps(d, ensure_ascii=False)
    result: dict[str, Any] = {"rounds": len(history), "checks_passed": passed_draft is not None,
                              "group": demand["chosen"], "held_out": demand["held_out"]}
    chosen = passed_draft or last_runnable
    if chosen is None:
        result.update(gate_a="not run: no draft passed screening", promoted=False)
    else:
        g = gate_a(chosen[0], chosen[1], demand, rows)
        result.update(op=chosen[0]["a_op_name"], gate_a_verdict=g["verdict"], calibration=g["calibration"],
                      gate_held_out=g["held_out"],
                      items=[{k: v for k, v in it.items() if k != "disagreements"}
                             | {"disagreements": it.get("disagreements", [])[:3]} for it in g["items"]],
                      informational_only=passed_draft is None,
                      promoted=passed_draft is not None and g["verdict"] == "pass")
    K.write(OUT / "result.json", K.dumps(result))
    print(json.dumps({k: v for k, v in result.items() if k != "items"}, indent=1))
    for it in result.get("items", []):
        print(it["id"], it["role"], it.get("agree"), "/", it.get("cases"))


if __name__ == "__main__":
    main()
