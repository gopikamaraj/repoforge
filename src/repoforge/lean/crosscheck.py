"""Cross-check the two interpreters: the Lean one (``lake exe rfeval``) against the Python one.

Inputs per task: every invocation test and differential row of its committed test module, and at least 1,000
seeded random invocations (seed 20261201) from the deriver's random-invocation generator over the spec's input
domain. Both outcomes are put in the same structured JSON form and compared exactly.
"""

from __future__ import annotations

import ast
import json
import random
import re
import subprocess
from pathlib import Path
from typing import Any

import yaml

from repoforge.ir.interpreter import Interpreter, Invocation, Outcome, Unsupported, opts_text
from repoforge.ir.models import Feature
from repoforge.lean import certify as C
from repoforge.lean import spec_to_lean as S
from repoforge.lean import testcases as TC
from repoforge.synth.cases import differential_rows, plain_feature

SEED = 20261201
RANDOM_ROWS = 1000


def _scalar(v: Any) -> Any:
    if v is None or isinstance(v, bool):
        return v
    if isinstance(v, int):
        return v
    if isinstance(v, str):
        return {"str": v}
    if isinstance(v, (tuple, list)) and len(v) == 2 and all(isinstance(x, str) for x in v):
        return {"kv": list(v)}
    raise S.Unmodelled(f"value {v!r}")


def _val(v: Any, multiple: bool, pair: bool = False) -> Any:
    if multiple:
        if v is None:
            return {"one": None}
        if not isinstance(v, (tuple, list)):
            raise S.Unmodelled(f"multiple value {v!r}")
        return {"many": [_scalar(x) for x in v]}
    if isinstance(v, (tuple, list)) and not (pair and len(v) == 2):
        return {"many": [_scalar(x) for x in v]}
    return {"one": _scalar(v)}


def input_json(f: Feature, inv: Invocation) -> dict[str, Any]:
    by_key = {p.key: i for i, p in enumerate(f.command.params)}
    by_name = {p.name: i for i, p in enumerate(f.command.params)}

    def conv(i: int, v: Any) -> Any:
        p = f.command.params[i]
        return _val(v, p.multiple and isinstance(v, (list, tuple)), S.pair_valued(f, p.name))

    lookup = S.has_config_lookup(f)
    out = {"argv": list(inv.argv), "env": [[k, v] for k, v in sorted(inv.env.items())],
           "config": [[by_key[k], conv(by_key[k], v)] for k, v in sorted(inv.config.items())
                      if k in by_key and not (lookup and isinstance(v, dict))],
           "defaults": [[by_name[k], conv(by_name[k], v)] for k, v in sorted(inv.defaults.items()) if k in by_name]}
    if lookup:  # v1.9 E1: the nested default map, as leaves
        out["cfgTree"] = [[list(path), _val(v, False)] for path, v in S.config_leaves(inv.config)]
    return out


def _arg(f: Feature, key: str, s: str) -> Any:
    if key.endswith(".opts"):
        hits = [i for i, p in enumerate(f.command.params) if opts_text(p) == s]
        if len(hits) != 1:
            raise S.Unmodelled(f"options text {s!r}")
        return {"opts": hits[0]}
    if key in ("count", "limit", "bound"):
        return {"nat": int(s)}
    if key == "raw.repr":
        return {"repr": _val(ast.literal_eval(s), False)}
    if key == "choices":
        return {"strs": s.split(", ")}
    if key == "choices.repr":
        return {"reprs": list(ast.literal_eval("[" + s + "]"))}
    if key == "envvar":
        return {"envvar": None if s == "None" else s}
    raise S.Unmodelled(f"field {key}")


def outcome_json(f: Feature, out: Outcome) -> Any:
    if out.exit is not None or out.prompts:
        raise S.Unmodelled("an eager exit or prompts")
    oidx = {o.id: i for i, o in enumerate(f.ops)}
    pidx = {p.name: i for i, p in enumerate(f.command.params)}
    if out.error is not None:
        e = out.error
        if e.op_id not in oidx:
            raise S.Unmodelled("a library error")
        fe = f.op(f.op(e.op_id).on_error)
        fields = dict(e.fields)
        return {"err": {"cls": e.error_class, "exit": e.exit_code, "tmpl": oidx[fe.id],
                        "args": [[a, _arg(f, k, fields[k])] for a, k in fe.fields.items()],
                        "op": oidx[e.op_id], "param": None if e.param is None else pidx[e.param]}}
    return {"ok": {"vals": [_val(out.values[p.key], p.multiple, S.pair_valued(f, p.name)) for p in f.command.params],
                   "srcs": [out.sources[p.key] for p in f.command.params]}}


ALPHABET = "abcXYZ019_=,-. "
WORDS = ["1", "0", "true", "false", "yes", "no", "on", "off", "TRUE", "maybe", ""]


def _text(rng: random.Random, positional: bool = False) -> str:
    while True:
        t = "".join(rng.choice(ALPHABET) for _ in range(rng.randint(0, 6)))
        if not positional or not (t.startswith("-") and t != "-"):
            return t


def _value(rng: random.Random, p: Any, positional: bool = False) -> str:
    """A random text for one parameter; an integer parameter mostly gets integer texts."""
    if p.type == "int" and rng.random() < 0.8:
        return str(rng.randint(-5, 99))
    return _text(rng, positional)


def wide_rows(f: Feature, seed: int, count: int) -> list[Invocation]:
    """Seeded random invocations over a wider alphabet than the deriver's samples: arbitrary short texts (with
    separators, spaces and dashes), boolean words, `--x=v` forms and default-map values of every kind. Inputs the
    Python interpreter rejects as unsupported are not kept; duplicates are dropped."""
    rng = random.Random(seed)
    interp = Interpreter(f)
    out: list[Invocation] = []
    seen: set[str] = set()
    attempts = 0
    while len(out) < count and attempts < count * 30:
        attempts += 1
        argv: list[str] = []
        env: dict[str, str] = {}
        config: dict[str, object] = {}
        defaults: dict[str, object] = {}
        for p in rng.sample(list(f.command.params), k=len(f.command.params)):
            if rng.random() < (0.9 if p.kind == "argument" else 0.5):
                if p.kind == "argument":
                    argv.append(_value(rng, p, positional=True))
                elif p.kind == "flag" or p.count:
                    for _ in range(rng.randint(1, 2)):
                        use_secondary = p.secondary and rng.random() < 0.4
                        argv.append(rng.choice(p.secondary if use_secondary else p.decls))
                elif p.decls:
                    for _ in range(rng.randint(1, 3) if p.multiple else 1):
                        d, v = rng.choice(p.decls), _value(rng, p)
                        argv += [f"{d}={v}"] if d.startswith("--") and rng.random() < 0.3 else [d, v]
            if p.envvar and rng.random() < 0.35:
                env[p.envvar] = rng.choice(WORDS) if p.kind == "flag" else _value(rng, p)
            for target, prob in ((config, 0.25), (defaults, 0.2)):
                if rng.random() < prob:
                    key = p.key if target is config else p.name
                    if p.multiple:
                        target[key] = [_text(rng) for _ in range(rng.randint(0, 3))]
                    elif p.kind == "flag":
                        target[key] = rng.choice([True, False])
                    else:
                        target[key] = rng.choice([_value(rng, p), rng.randint(-3, 9), None])
        inv = Invocation(argv=tuple(argv), env=env, config=config, defaults=defaults)
        key = json.dumps([argv, sorted(env.items()), sorted(config.items(), key=str), sorted(defaults.items(), key=str)],
                         default=str)
        if key in seen:
            continue
        try:
            interp.run(inv)
        except Unsupported:
            continue
        seen.add(key)
        out.append(inv)
    return out


def rfeval(task: str, inputs: list[dict[str, Any]], plain: bool = False) -> list[Any]:
    exe = C.lake()
    cmd = [exe, "exe", "rfeval", task] + (["plain"] if plain else [])
    r = subprocess.run(cmd, cwd=C.LEAN, input=json.dumps(inputs), capture_output=True, text=True, encoding="utf-8",
                       timeout=3600, check=False)
    if r.returncode != 0:
        raise RuntimeError(f"rfeval failed: {r.stderr[-1500:]}")
    return json.loads(r.stdout)


def crosscheck(task: str, random_rows: int = RANDOM_ROWS) -> dict[str, Any]:
    ts = C.contract_task(task)
    f = Feature.model_validate(yaml.safe_load((C.ROOT / ts.spec).read_text(encoding="utf-8")))
    pf = plain_feature(f)
    ext = [o.id for o in f.ops if o.op == "extension"]
    if ext:  # a partial task: both interpreters run the spec without its extension ops (LN-D17)
        f = S.drop_ops(f, ext)
        pf = S.drop_ops(pf, [o.id for o in pf.ops if o.op == "extension"])
    tm = TC.parse((C.ROOT / ts.tests).read_text(encoding="utf-8"))
    groups: dict[str, list[tuple[str, Invocation]]] = {"tests": [], "guards": [], "random": [], "wide": []}
    for c in tm.invocations + tm.rows:
        inv = Invocation(argv=tuple(c.argv), env=dict(c.env), config=dict(c.default_map), defaults=dict(c.defaults))
        groups["guards" if c.plain else "tests"].append((c.test, inv))
    rows = differential_rows(f, seed=SEED, count=random_rows)
    groups["random"] = [(f"random {k}", r.inv) for k, r in enumerate(rows)]
    groups["wide"] = [(f"wide {k}", inv) for k, inv in enumerate(wide_rows(f, SEED + 1, random_rows))]
    report: dict[str, Any] = {"task": task, "seed": SEED, "compared": {}, "disagreements": [], "skipped": []}
    for name, items in groups.items():
        feat = pf if name == "guards" else f
        interp = Interpreter(feat)
        ins, expected, labels = [], [], []
        for label, inv in items:
            try:
                expected.append(outcome_json(feat, interp.run(inv)))
                ins.append(input_json(f, inv))
                labels.append(label)
            except (S.Unmodelled, Unsupported) as exc:
                report["skipped"].append({"input": label, "why": str(exc) or type(exc).__name__})
        if not ins:
            report["compared"][name] = 0
            continue
        got = rfeval(task, ins, plain=(name == "guards"))
        report["compared"][name] = len(ins)
        for label, i, e, g in zip(labels, ins, expected, got):
            if e != g:
                report["disagreements"].append({"input": label, "invocation": i, "python": e, "lean": g})
    report["random_available"] = len(rows)
    return report


def write_registry() -> None:
    """``RepoForgeIR/Registry.lean``: every task module's spec and plain fixture, for rfeval (deterministic)."""
    mods = sorted(p.stem for p in C.TASKS_DIR.glob("*.lean"))
    tasks = []
    for man in sorted(C.CERTS.glob("*.json")):
        if man.stem == "summary":
            continue
        m = json.loads(man.read_text(encoding="utf-8"))
        if m.get("module"):
            mod = m["module"].rsplit(".", 1)[-1]
            if mod in mods:
                tasks.append((m["task"], mod))
    lines = ["/- Generated by repoforge.lean.crosscheck.write_registry. Do not edit. -/"]
    lines += [f"import RepoForgeIR.Tasks.{mod}" for _, mod in tasks]
    lines += ["", "namespace RF", "", "/-- Task id -> (spec, plain fixture). -/",
              "def registry : List (String × (Spec × Spec)) := ["]
    lines += [f"  ({json.dumps(t)}, (RF.Tasks.{mod}.spec, RF.Tasks.{mod}.plain))," for t, mod in tasks]
    if tasks:
        lines[-1] = lines[-1].rstrip(",")
    lines += ["]", "", "end RF", ""]
    (C.LEAN / "RepoForgeIR" / "Registry.lean").write_text("\n".join(lines), encoding="utf-8", newline="\n")
