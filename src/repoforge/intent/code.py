"""Stage 6: code for the chosen intents, through the existing ladder, with two additions.

* sibling pattern: the writer gets the reference patch of the closest counted task on the same surface (by IR
  structure) and the list of places that patch changed, as a checklist;
* binding synthesis: when no binding covers the surface, the model picks anchor functions from a list code reads off
  the surface class's AST; the choice is only kept (``new_bindings``) if the patch it leads to passes the tests.

The advisor keeps its own question format and gets neither (it only ranks code-listed edits). Nothing is accepted
except by the derived tests. No time or date is written here.
"""

from __future__ import annotations

import ast
import json
import os
from pathlib import Path
from typing import Any

from repoforge.irloop import common as K
from repoforge.irloop import funnel as F
from repoforge.irloop import llm

ROUNDS = 6
SIBLING_CHARS = 6000
CALL_BUDGET = 400


def surfaces_of(f: Any) -> list[str]:
    return sorted({a.owner if a.kind == "new_parameter" else a.kind for a in f.api})


def sibling(env: F.Env, f: Any) -> dict[str, Any]:
    """The closest counted task on the same surface (any counted task when none shares one), with its patch."""
    rows = {r["task"]: r for r in K.read_json("tasks/set.json") if r.get("counted")}
    mine = set(surfaces_of(f))
    ranked = sorted(((bool(mine & set(surfaces_of(g))), F.struct_sim(f, g), n) for n, g in env.counted.items()
                     if n in rows), key=lambda x: (not x[0], -x[1], x[2]))
    same, score, name = ranked[0]
    patch = (K.ROOT / rows[name]["contract"] / "reference.diff").read_bytes().decode("utf-8").replace("\r\n", "\n")
    return {"task": name, "same_surface": same, "similarity": round(score, 3), "patch": patch}


def candidate_anchors(checkout: Path, f: Any) -> list[str]:
    """``file::Class.method`` of the surface classes and of their bases in the same package."""
    from repoforge.synth.compile import read_pristine

    files = read_pristine(checkout)
    classes: dict[str, tuple[str, ast.ClassDef]] = {}
    for rel, text in files.items():
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, ast.ClassDef):
                classes.setdefault(node.name, (rel, node))
    todo = [a.owner for a in f.api if a.kind == "new_parameter"]
    todo += [p.type for p in f.command.params if p.type in ("path", "choice")]
    if any(a.kind == "new_type" for a in f.api):
        todo += ["ParamType"]
    if any(p.kind == "argument" for p in f.command.params):
        todo += ["Argument"]
    out: list[str] = []
    seen: set[str] = set()
    while todo:
        name = todo.pop(0)
        if name in seen or name not in classes:
            continue
        seen.add(name)
        rel, node = classes[name]
        out += [f"{rel}::{name}.{m.name}" for m in node.body if isinstance(m, ast.FunctionDef)]
        todo += [b.id for b in node.bases if isinstance(b, ast.Name)]
    return sorted(set(out))


def choose_anchors(f: Any, candidates: list[str], why: str, pid: str) -> list[str]:
    schema = {"type": "object", "required": ["anchors"], "additionalProperties": False, "properties": {
        "anchors": {"type": "array", "items": {"enum": candidates}, "minItems": 1, "maxItems": 5}}}
    prompt = "\n".join([
        "# Where must a new feature be written?", "", f.summary,
        "Public API to add: " + "; ".join(f"{a.name} ({a.kind} on {a.owner})" for a in f.api),
        "The code generator has no template for it: " + why[:400], "",
        "Choose the 1 to 5 functions that must change, from this list:", *[f"- {c}" for c in candidates]]) + "\n"
    c = llm.ask(role=f"anchors-{pid}", system="You choose from a list. Answer only with JSON of the schema.",
                prompt=prompt, schema=schema, max_tokens=400)
    try:
        return [a for a in dict.fromkeys(json.loads(c.text)["anchors"]) if a in candidates]
    except (json.JSONDecodeError, KeyError, TypeError):
        return []


def task_note(sib: dict[str, Any], places: list[str], anchors: list[str]) -> str:
    lines = ["Change the repository so that it implements the specification below.",
             "Work through the places one at a time: one edit block per place."]
    if anchors:
        lines += ["", "Places chosen for this surface:", *[f"- {a}" for a in anchors]]
    lines += ["", f"A similar feature of this repository ({sib['task']}) was added by changing these places; check "
              "each one and decide whether your feature needs it too:", *[f"- {p}" for p in places],
              "", "Its patch, as a pattern to follow (do not copy its names):", "```diff",
              sib["patch"][:SIBLING_CHARS].rstrip(), "```"]
    return "\n".join(lines)


def _unbound(unresolved: list[dict[str, Any]]) -> str | None:
    for u in unresolved:
        why = str(u.get("why") or "")
        if "is bound" in why or "no expression" in why or "no binding" in why.lower():
            return why
    return None


def code_intent(env: F.Env, f: Any, spec_path: Path, pid: str, out: Path, mode: str, use_model: bool = True) \
        -> dict[str, Any]:
    from repoforge.adapters.click_bindings.llm_hooks import ClickHooks
    from repoforge.irloop import stages as ST
    from repoforge.stepper.flows.spec_compiled import load_pipeline
    from repoforge.synth.compile import compile_feature
    from repoforge.synth.model import LocalModel

    scratch = K.ROOT / "workspace" / "intent-scratch"
    ref = compile_feature(f, env.checkout, scratch)
    row: dict[str, Any] = {"pid": pid, "surfaces": surfaces_of(f), "deterministic": {
        "produced": ref.patch is not None, "tries": ref.tried, "unresolved": ref.unresolved}}
    if ref.patch is None and use_model:
        sib = sibling(env, f)
        places = sorted(ST.diff_elements(sib["patch"], env.conf)[0])
        anchors: list[str] = []
        unbound = _unbound(ref.unresolved)
        if unbound:
            anchors = choose_anchors(f, candidate_anchors(env.checkout, f), unbound, pid)
        row["sibling"] = {k: v for k, v in sib.items() if k != "patch"}
        row["anchors"] = {"unbound": unbound, "chosen": anchors}
        env_path = llm.env_file() if mode == "live" else Path(os.devnull)
        os.environ["ADVISOR_CALLS_LOG"] = str(out / "log" / f"advisor-{pid}.jsonl")
        os.environ["P4_ENV_FILE"] = str(env_path)
        os.environ.update({"ADVISOR_COMPILES": "40", "ADVISOR_STRICT": "1", "P4_CALLS": str(CALL_BUDGET)})
        advisor = load_pipeline().advisor_opts(["--advisor", "model"], f, spec_path)
        model = LocalModel.from_env_file(env_path, K.ROOT / "workspace" / "intent-drafts",
                                         out / "log" / f"writer-{pid}.jsonl", budget=CALL_BUDGET,
                                         lock=K.ROOT / "workspace" / "intent-model.lock")
        ref = compile_feature(f, env.checkout, scratch, ladder=("binding", "search", "advisor", "llm"), model=model,
                              llm_opts={"stage": "7", "attempt": f"task-{f.id}", "hooks": ClickHooks(rows=40),
                                        "max_rounds": ROUNDS, "task_note": task_note(sib, places, anchors),
                                        **(advisor or {})})
    row.update({"produced": ref.patch is not None, "rung": ref.rung if ref.patch else "unresolved",
                "tried": ref.tried, "determinism": ref.determinism, "holes": ref.holes, "unresolved": ref.unresolved,
                "writer": None if ref.llm is None else {k: ref.llm.get(k) for k in (
                    "rounds", "calls", "accepted", "stopped", "prompt_sha256")},
                "advisor": None if ref.advisor is None else {k: ref.advisor.get(k) for k in (
                    "ranker", "accepted", "stopped", "compiles", "questions", "invalid")}})
    if ref.patch is not None:
        K.write(out / "code" / pid / "reference.diff", ref.patch)
        row["writer_ran"] = ref.llm is not None
        if row.get("anchors", {}).get("chosen"):
            touched = ST.diff_elements(ref.patch, env.conf)[0]
            used = sorted(a for a in row["anchors"]["chosen"] if any(t == a or t.endswith("/" + a) for t in touched))
            row["new_binding"] = {"surfaces": row["surfaces"], "anchors": row["anchors"]["chosen"],
                                  "anchors_changed": used, "accepted_by": "derived tests"}
    K.write(out / "code" / pid / "code.json", K.dumps(row))
    return row


def distinct_code(env: F.Env, diff: str, others: dict[str, tuple[set[str], set[str]]]) -> dict[str, Any]:
    """The strict gate on the real patch, against the counted patches and the patches accepted before this one."""
    from repoforge.irloop import stages as ST
    from repoforge.packaging.variation import jaccard

    fns, lines = ST.diff_elements(diff, env.conf)
    known = {**ST.counted_elements(env), **others}
    f_worst = max(((jaccard(fns, a), n) for n, (a, _) in known.items()), default=(0.0, ""))
    l_worst = max(((jaccard(lines, b), n) for n, (_, b) in known.items()), default=(0.0, ""))
    ok = max(f_worst[0], l_worst[0]) < F.SITE_T
    if ok:
        others[f"intent:{len(others)}"] = (fns, lines)
    return {"ok": ok, "function_level": [round(f_worst[0], 3), f_worst[1]],
            "changed_line": [round(l_worst[0], 3), l_worst[1]], "functions": sorted(fns)}
