"""The spec interpreter, node by node (``/api/p/interp`` and ``/api/p/interp-eval``).

The *spec interpreter* is the repository's IR interpreter (``repoforge.ir.interpreter``): it computes, from a spec, the
answer a correct implementation must give. Here it is run through ``Tracer``, a subclass that records what each node
received and produced while the inherited code does all the work, so the final answer is the interpreter's own answer
(a test asserts that for every derived case of every spec-based task).

Typed input goes only to the spec interpreter: length-limited, parsed as text or JSON data, never executed and never
sent to the library under test. This module imports nothing from the target library.
"""

from __future__ import annotations

import ast
import json
import shlex
from dataclasses import dataclass
from functools import lru_cache
from typing import Any


from repoforge.ir.interpreter import Interpreter, Invocation, Outcome, Unsupported, _Fail
from repoforge.ir.validation import load_feature
from repoforge.synth.cases import derive_cases, differential_rows, plain_feature
from repoforge.synth.mutants import mutants as spec_mutants
from repoforge.ui import factory_data, package_api, runner, sources

MAX_TEXT = 300
MAX_TOKENS = 20
MAX_ITEMS = 8
SRC_TEXT = {"cli": "the command line", "env": "the environment variable", "config": "the config mapping",
            "default": "the declared default"}


def show(v: Any, n: int = 160) -> str:
    s = repr(v)
    return s if len(s) <= n else s[: n - 1] + "…"


# ----------------------------------------------------------------------------------------------- plain language

def describe(op: Any, feature: Any) -> str:
    """One plain-language line for an IR node."""
    k, p = op.op, getattr(op, "param", None)
    q = f"`{p}`" if p else ""
    if k == "read_source":
        env = feature.param(p).envvar if p else None
        where = f"the environment variable {env}" if op.source == "env" and env else SRC_TEXT.get(op.source, op.source)
        return f"Read {q} from {where}"
    if k == "resolve_precedence":
        return f"Pick {q} from the first source that has a value: " + ", then ".join(op.order)
    if k == "parse":
        g = op.grammar
        return f"Parse {q} as {g.kind.replace('_', ' ')}"
    if k == "transform":
        fn = op.fn
        return {"strip": f"Strip surrounding whitespace from {q}", "lower": f"Lower-case {q}"}.get(
            fn.kind, f"Clamp {q} to its limits")
    if k == "validate":
        pr = op.predicate
        if pr.kind in ("range", "length"):
            what = "its value" if pr.kind == "range" else ("its items" if pr.applies_to == "items" else "its length")
            lo = None if pr.min is None else f"{'at least' if pr.min_inclusive else 'more than'} {pr.min}"
            hi = None if pr.max is None else f"{'at most' if pr.max_inclusive else 'less than'} {pr.max}"
            return f"Reject {q} unless {what} is " + " and ".join(x for x in (lo, hi) if x)
        if pr.kind == "one_of":
            return f"Reject {q} unless it is one of {', '.join(pr.values)}"
        if pr.kind == "regex":
            return f"Reject {q} unless the whole value matches the pattern {pr.pattern}"
        return f"Reject {q} when no value was given"
    if k == "accumulate":
        lim = "" if op.max_count is None else f"; reject more than {op.max_count}" if op.inclusive else \
            f"; reject {op.max_count} or more"
        return f"Count the uses of {q}{lim} (counted from {', '.join(op.count_sources)})"
    if k in ("conflict", "require_together"):
        names = ", ".join(f"`{x}`" for x in op.params)
        return (f"Reject when more than one of {names} is given explicitly" if k == "conflict"
                else f"Reject when only some of {names} are given explicitly (all or none)")
    if k == "format_error":
        return f"Word the error: “{op.template}”"
    if k == "extension":
        return f"Extension {op.ext}" + (f" on {q}" if q else "") + ": evaluated inside the spec interpreter"
    if k == "help_fragment":
        return f"Add a fragment to the help text of {q or 'the command'} (a help check, not an invocation)"
    if k == "declare_check":
        return "Check the declaration of the parameter (a declaration check, not an invocation)"
    if k == "activate":
        return f"Decide what one use of the flag {q} stands for"
    if k == "record_state":
        return f"Record {q} for later nodes"
    return f"{k.replace('_', ' ')} {q}".strip()


# ----------------------------------------------------------------------------------------------- the tracer

class Tracer(Interpreter):
    """The interpreter, recording the input and output of each node as it runs (no behaviour of its own)."""

    def __init__(self, feature: Any) -> None:
        super().__init__(feature)
        self.ev: list[dict[str, Any]] = []
        self._depth = 0

    def _node(self, kind: str, param: str, source: str | None = None) -> str | None:
        for o in self.f.ops:
            if o.op == kind and getattr(o, "param", None) == param and (source is None or getattr(o, "source", None) == source):
                return o.id
        return None

    def _raw(self, p: Any, source: str, occ: list[Any], inv: Any) -> tuple[bool, Any]:
        has, raw = super()._raw(p, source, occ, inv)
        self.ev.append({"node": self._node("read_source", p.name, source), "event": "read", "param": p.name,
                        "source": source, "has": has, "value": show(raw) if has else None})
        return has, raw

    def _resolve(self, p: Any, occ: list[Any], inv: Any) -> tuple[str, Any]:
        source, raw = super()._resolve(p, occ, inv)
        self.ev.append({"node": self._node("resolve_precedence", p.name), "event": "resolve", "param": p.name,
                        "source": source, "value": show(raw)})
        return source, raw

    def _parse_one(self, op: Any, p: Any, text: Any) -> Any:
        out = super()._parse_one(op, p, text)
        self.ev.append({"node": op.id, "event": "ran", "in": show(text), "out": show(out)})
        return out

    def _transform(self, op: Any, value: Any) -> Any:
        self._depth += 1
        try:
            out = super()._transform(op, value)
        finally:
            self._depth -= 1
        if self._depth == 0:
            self.ev.append({"node": op.id, "event": "ran", "in": show(value), "out": show(out)})
        return out

    def _validate_one(self, op: Any, p: Any, value: Any, raw: Any) -> None:
        try:
            super()._validate_one(op, p, value, raw)
        except _Fail as fail:
            self.ev.append({"node": op.id, "event": "fail", "in": show(value), "fields": {k: str(v) for k, v in fail.fields.items()}})
            raise
        self.ev.append({"node": op.id, "event": "ran", "in": show(value), "out": "accepted"})

    def _process(self, p: Any, source: str, raw: Any) -> Any:
        try:
            out = super()._process(p, source, raw)
        except _Fail as fail:
            if not any(e["node"] == fail.op.id and e["event"] == "fail" for e in self.ev):
                self.ev.append({"node": fail.op.id, "event": "fail", "in": show(raw),
                                "fields": {k: str(v) for k, v in fail.fields.items()}})
            raise
        self.ev.append({"node": None, "event": "param-done", "param": p.name, "source": source, "value": show(out)})
        return out

    def _checks(self, sources_: dict[str, str], processed: list[str]) -> None:
        try:
            super()._checks(sources_, processed)
        except _Fail as fail:
            self.ev.append({"node": fail.op.id, "event": "fail", "in": show(sources_),
                            "fields": {k: str(v) for k, v in fail.fields.items()}})
            raise
        self.ev.append({"node": None, "event": "checks-done", "sources": dict(sources_)})


# ----------------------------------------------------------------------------------------------- outcomes

def outcome_json(o: Outcome | None) -> dict[str, Any] | None:
    if o is None:
        return None
    if o.error is not None:
        e = o.error
        return {"kind": "error", "error_class": e.error_class, "message": e.message, "exit_code": e.exit_code,
                "op_id": e.op_id, "param": e.param, "text": f"{e.error_class} error (exit {e.exit_code}): {e.message}"}
    if o.exit is not None:
        return {"kind": "exit", "text": f"exit: {o.exit.kind}: {o.exit.text}"}
    vals = {k: show(v, 100) for k, v in (o.values or {}).items()}
    return {"kind": "ok", "values": vals, "sources": dict(o.sources or {}),
            "text": "value: " + ", ".join(f"{k}={v}" for k, v in vals.items())}


def _sig(o: Outcome) -> tuple:
    """What a test observes (the comparison of ``synth.mutants.equivalent``)."""
    return (o.values, None if o.error is None else (o.error.error_class, o.error.message, o.error.exit_code),
            o.exit, o.prompts)


def inv_json(inv: Invocation) -> dict[str, Any]:
    return {"argv": list(inv.argv), "env": dict(inv.env), "config": {k: show(v, 80) for k, v in inv.config.items()},
            "defaults": {k: show(v, 80) for k, v in inv.defaults.items()}}


# ----------------------------------------------------------------------------------------------- per-task model

@dataclass
class Item:
    """One case of the table: an invocation, a guard, a differential row, a declaration or a help record."""

    key: str          # c013 | row:7 | decl:d001 | help:h007
    kind: str         # invocation | guard | differential | declaration | help
    op_id: str
    label: str
    public: bool = False
    inv: Invocation | None = None
    decl: Any = None
    help: Any = None
    case_id: str = ""


@dataclass
class Model:
    row: dict[str, Any]
    feature: Any
    plain: Any
    items: list[Item]
    muts: list[Any]  # shipped wrong solutions as spec mutants
    lean: dict[str, Any]
    test_lines: dict[str, tuple[int, int]]
    spec_path: str
    rows_from_tests: bool


def spec_path(row: dict[str, Any]) -> str | None:
    build = sources.read_json(f"{package_api.package_dir(row)}/repoforge-build.json") or {}
    cdir = build.get("contract_dir") or ""
    p = f"{cdir}/spec.ir.yaml"
    return p if cdir and sources.exists(p) else None


def _shipped_rows(src: str) -> list[Invocation] | None:
    """The differential rows literally shipped in the package's test file (``DIFFERENTIAL = [...]``), read as data."""
    try:
        for n in ast.parse(src).body:
            if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "DIFFERENTIAL" for t in n.targets):
                data = ast.literal_eval(n.value)
                return [Invocation(argv=tuple(a), env=dict(e or {}), config=dict(dm or {}), defaults=dict(df or {}))
                        for a, e, dm, df, _x in data]
    except (SyntaxError, ValueError, TypeError):
        return None
    return None


@lru_cache(maxsize=32)
def model(mid: str) -> Model:
    from repoforge.synth import cases as derivers

    row = package_api.resolve(mid)
    sp = spec_path(row)
    if not row.get("spec_sha256") or sp is None:
        raise KeyError("this task has no IR spec (hand-written or model-drafted contract)")
    feature = load_feature(sources.REPO / sp)
    shipped = {w["id"] for w in package_api.wrong_solutions(row)}
    muts = [m for m in spec_mutants(feature) if m.id in shipped]
    lean = sources.read_json(f"lean/certificates/{row['id']}.json") or {}
    src = sources.read_text(f"{package_api.package_dir(row)}/tests/test_feature.py") or ""
    lines: dict[str, tuple[int, int]] = {}
    try:
        for n in ast.walk(ast.parse(src)):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                lines[n.name] = (n.lineno, getattr(n, "end_lineno", n.lineno))
    except SyntaxError:
        pass
    items = [Item(c.case_id, "guard" if c.plain else "invocation", c.op_id, c.label, bool(c.public), inv=c.inv,
                  case_id=c.case_id) for c in derive_cases(feature)]
    shipped_rows = _shipped_rows(src)
    rows = shipped_rows if shipped_rows is not None else [r.inv for r in differential_rows(feature)]
    items += [Item(f"row:{i}", "differential", "*", f"differential row {i}", inv=inv, case_id=f"row{i}")
              for i, inv in enumerate(rows)]
    items += [Item(f"decl:{d.case_id}", "declaration", d.op_id, d.label, decl=d, case_id=d.case_id)
              for d in derivers.derive_decl_cases(feature)]
    items += [Item(f"help:{h.case_id}", "help", h.op_id, h.label, help=h, case_id=h.case_id)
              for h in derivers.derive_help_cases(feature)]
    return Model(row, feature, plain_feature(feature), items, muts, lean, lines, sp, shipped_rows is not None)


def tests_of(m: Model, it: Item) -> list[str]:
    """The generated tests that encode this case: the Lean certificate names them for invocations and rows; the
    declaration and help tests end in the case id."""
    if it.kind == "differential":
        return [f"test_differential_against_interpreter[{it.key.split(':')[1]}]"]
    suffix = "_" + it.case_id
    return sorted(n for n in m.test_lines if n.endswith(suffix) or n.endswith(suffix + "_direct"))


def _certs(m: Model) -> dict[str, dict[str, Any]]:
    return {c["test"]: c for c in m.lean.get("certificates", []) if c.get("test") and c.get("kind") in ("case", "guard", "row", "help")}


# ----------------------------------------------------------------------------------------------- evaluation

def _feat(m: Model, mutant: Any | None, plain: bool) -> Any:
    f = mutant.feature if mutant is not None else m.feature
    return plain_feature(f) if plain else f


def run_traced(feature: Any, inv: Invocation) -> tuple[Tracer, Outcome]:
    t = Tracer(feature)
    return t, t.run(inv)


def _decl_json(o: Any) -> dict[str, Any]:
    if o.error_class is None:
        return {"kind": "ok", "text": "declaration accepted", "op_id": None}
    return {"kind": "error", "error_class": o.error_class, "message": o.message, "op_id": o.op_id,
            "text": f"{o.error_class} raised when the option is declared: {o.message}"}


def _help_json(rec: Any) -> dict[str, Any]:
    if rec is None:
        return {"kind": "ok", "text": "no help record", "record": None}
    left, right = rec
    return {"kind": "ok", "text": f"help record: {left} | {right}", "record": [left, right]}


def answer(feature: Any, it: Item) -> tuple[dict[str, Any] | None, tuple | None, Any]:
    """(json, comparable signature, raw) of the spec interpreter's answer to a case on a feature."""
    from repoforge.ir.help import HelpContext, help_record
    from repoforge.ir.interpreter import declare

    if it.decl is not None:
        o = declare(feature, it.decl.decls, it.decl.attrs)
        return _decl_json(o), (o.error_class, o.message), o
    if it.help is not None:
        h = it.help
        if h.param not in {p.name for p in feature.command.params} | {"__help__"}:
            return {"kind": "ok", "text": "no such parameter in this spec", "record": None}, ("missing",), None
        rec = help_record(feature, h.param, HelpContext(show_default=h.show_default, default_map=h.default_map))
        return _help_json(rec), (rec,), rec
    out = Interpreter(feature).run(it.inv)
    return outcome_json(out), _sig(out), out


def mutant_answers(m: Model, it: Item, base_sig: tuple | None) -> list[dict[str, Any]]:
    res = []
    for mu in m.muts:
        try:
            j, sig, _ = answer(_feat(m, mu, it.kind == "guard"), it)
            res.append({"id": mu.id, "kind": mu.kind, "node": mu.node, "breaks": mu.breaks, "answer": j,
                        "differs": sig != base_sig})
        except Unsupported as exc:
            res.append({"id": mu.id, "kind": mu.kind, "node": mu.node, "breaks": mu.breaks, "answer": {"text": str(exc)},
                        "differs": False})
    return res


def build_nodes(feature: Any, t: Tracer, out: Outcome) -> list[dict[str, Any]]:
    """One entry per IR node, in spec order, with what it saw and produced in this run."""
    by: dict[str, list[dict[str, Any]]] = {}
    failed = next((e for e in t.ev if e["event"] == "fail"), None)
    for e in t.ev:
        if e.get("node"):
            by.setdefault(e["node"], []).append(e)
    chosen = {e["param"]: e for e in t.ev if e["event"] == "resolve"}
    done = {e["param"] for e in t.ev if e["event"] == "param-done"}
    result = []
    for op in feature.ops:
        evs = by.get(op.id, [])
        d: dict[str, Any] = {"id": op.id, "op": op.op, "param": getattr(op, "param", None), "label": describe(op, feature),
                             "status": "idle", "input": None, "output": None, "note": ""}
        k = op.op
        if k == "read_source":
            if evs:
                e = evs[-1]
                d.update(status="ran", input=f"source: {e['source']}", output=(e["value"] if e["has"] else "no value"))
            elif op.param in chosen:
                d.update(status="skipped", note=f"not read: an earlier source ({chosen[op.param]['source']}) had a value")
            else:
                d.update(status="not-reached" if failed else "skipped", note="not read in this run")
        elif k == "resolve_precedence":
            if evs:
                e = evs[-1]
                d.update(status="ran", input="order: " + ", ".join(op.order), output=f"{e['source']} → {e['value']}")
            else:
                d.update(status="not-reached" if failed else "skipped")
        elif k in ("parse", "transform", "validate"):
            fl = [e for e in evs if e["event"] == "fail"]
            if fl:
                d.update(status="failed", input=fl[0]["in"], output="rejected")
            elif evs:
                e = evs[-1]
                d.update(status="ran", input=e["in"] + (f" (+{len(evs) - 1} more items)" if len(evs) > 1 else ""), output=e["out"])
            elif op.param in done:
                src = chosen.get(op.param, {}).get("source")
                d.update(status="skipped", note="skipped: no value to process")
                if k == "validate" and op.predicate.kind == "required":
                    d["note"] = "a value was given"
                if k == "validate" and op.predicate.kind == "length" and getattr(op.predicate, "skip_when_default", False) \
                        and src == "default":
                    d["note"] = "skipped: this check does not apply to the default"
            else:
                d.update(status="not-reached" if failed else "skipped")
        elif k == "accumulate":
            fl = [e for e in evs if e["event"] == "fail"]
            src = chosen.get(op.param, {}).get("source")
            if fl:
                d.update(status="failed", input=fl[0]["in"], output="rejected")
            elif op.param in done:
                counted = src in op.count_sources
                d.update(status="ran" if counted else "skipped", input=f"source: {src}",
                         output="within the limit" if counted else None,
                         note="" if counted else f"skipped: only {', '.join(op.count_sources)} count")
            else:
                d.update(status="not-reached" if failed else "skipped")
        elif k in ("conflict", "require_together"):
            fl = [e for e in evs if e["event"] == "fail"]
            if fl:
                d.update(status="failed", input="sources: " + fl[0]["in"], output="rejected")
            elif any(e["event"] == "checks-done" for e in t.ev):
                d.update(status="ran", output="no violation")
            else:
                d.update(status="not-reached" if failed else "skipped")
        elif k == "format_error":
            users = [o for o in feature.ops if getattr(o, "on_error", None) == op.id]
            used = failed is not None and any(failed["node"] == u.id for u in users)
            d.update(status="ran" if used else "idle",
                     output=(out.error.message if used and out.error else None),
                     note="" if used else "not used: nothing failed here")
        else:
            d.update(status="inside", note="not stepped here: evaluated inside the spec interpreter or in another check")
        result.append(d)
    return result


def single_nodes(feature: Any, it: Item, j: dict[str, Any]) -> list[dict[str, Any]]:
    """Declaration and help cases step through one family of nodes: the declare_check or help_fragment ops."""
    res = []
    for op in feature.ops:
        d = {"id": op.id, "op": op.op, "param": getattr(op, "param", None), "label": describe(op, feature),
             "status": "idle", "input": None, "output": None, "note": ""}
        if it.decl is not None and op.op == "declare_check":
            hit = j.get("op_id") == op.id
            d.update(status="failed" if hit else "ran", input=show(it.decl.attrs),
                     output=j.get("message") if hit else "condition not met: declaration accepted by this check")
        elif it.help is not None and op.op == "help_fragment":
            d.update(status="ran", input=f"param {it.help.param}, show_default={it.help.show_default}", output=j["text"])
        else:
            d["note"] = "not part of this check"
        res.append(d)
    return res


# ----------------------------------------------------------------------------------------------- routes

def _evidence(mid: str) -> dict[str, dict[str, str]]:
    res: dict[str, dict[str, str]] = {}
    for kind in ("nop", "oracle"):
        try:
            files, _ = runner.replay_files(mid, kind)
            raw = files.read("verifier/feature-junit.xml")
            res[kind] = {k: v[0] for k, v in runner.parse_junit(raw, "name").items()} if raw else {}
        except (FileNotFoundError, ValueError):
            res[kind] = {}
    return res


def _inputs(it: Item) -> dict[str, Any]:
    if it.inv is not None:
        return inv_json(it.inv)
    if it.decl is not None:
        return {"declaration": {"decls": list(it.decl.decls), "attrs": {k: show(v, 60) for k, v in it.decl.attrs.items()}}}
    h = it.help
    return {"help": {"param": h.param, "show_default": h.show_default, "default_map": {k: show(v, 60) for k, v in h.default_map.items()}}}


def _case_rows(m: Model) -> list[dict[str, Any]]:
    certs = _certs(m)
    ev = _evidence(m.row["id"])
    rows = []
    for it in m.items:
        feat = m.plain if it.kind == "guard" else m.feature
        try:
            j, sig, _ = answer(feat, it)
            muts = mutant_answers(m, it, sig)
        except Unsupported:
            continue
        tests = []
        for t in tests_of(m, it):
            c = certs.get(t)
            ln = m.test_lines.get("test_differential_against_interpreter" if it.kind == "differential" else t)
            tests.append({"name": t, "lines": list(ln) if ln else None, "nop": ev["nop"].get(t), "oracle": ev["oracle"].get(t),
                          "lean": ({"id": c["id"], "tactic": c.get("tactic"), "checked": c.get("checked")} if c else None)})
        rows.append({"case": it.key, "rule": it.op_id, "kind": it.kind, "label": it.label, "public": it.public,
                     "guard": it.kind == "guard", "input": _inputs(it), "expected": j, "tests": tests,
                     "catches": [x["id"] for x in muts if x["differs"]]})
    return rows


def _mutant_rows(m: Model, cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Each shipped wrong solution: its spec node, what it breaks, the cases that catch it, and what Harbor's saved run of
    it failed (so a test the mutant's spec does not predict is shown, not hidden)."""
    out = []
    for x in m.muts:
        predicted = sorted({t["name"] for c in cases if x.id in c["catches"] for t in c["tests"]})
        h: dict[str, Any] = {"available": False}
        try:
            files, meta = runner.replay_files(m.row["id"], "wrong:" + x.id)
            raw = files.read("verifier/feature-junit.xml")
            res = runner.parse_junit(raw, "name") if raw else {}
            failed = sorted(k for k, v in res.items() if v[0] != "passed")
            rw = files.read("verifier/reward.txt")
            h = {"available": True, "source": meta["source"], "failed": len(failed),
                 "reward": float(rw.decode().strip()) if rw else None,
                 "extra": sorted(set(failed) - set(predicted))[:30], "extra_count": len(set(failed) - set(predicted)),
                 "missing": sorted(set(predicted) - set(failed))[:30]}
        except (FileNotFoundError, ValueError):
            pass
        out.append({"id": x.id, "kind": x.kind, "node": x.node, "breaks": x.breaks, "predicted": len(predicted), "harbor": h})
    return out


@lru_cache(maxsize=32)
def _summary(mid: str) -> dict[str, Any]:
    m = model(mid)
    spec_text = sources.read_text(m.spec_path) or ""
    graph = factory_data.spec_graph(spec_text)
    labels = {o.id: describe(o, m.feature) for o in m.feature.ops}
    nodes = [{**n, "label": labels.get(n["id"], "")} for n in (graph or {}).get("nodes", [])]
    lean = m.lean
    cases = _case_rows(m)
    summ = next((t for t in (sources.read_json("lean/certificates/summary.json") or {}).get("tasks", []) if t["task"] == m.row["id"]), {})
    return {
        "id": package_api.package_dir(m.row).rsplit("/", 1)[-1], "manifest_id": m.row["id"], "spec": m.spec_path,
        "graph": {"nodes": nodes, "edges": (graph or {}).get("edges", [])}, "labels": labels,
        "cases": cases, "rows_from_tests": m.rows_from_tests,
        "mutants": _mutant_rows(m, cases),
        "lean": {"status": summ.get("status", "not certified"), "counts": lean.get("counts"),
                 "unmodelled": lean.get("unmodelled", []), "module": lean.get("module"), "cases": summ.get("cases")},
        "note": ("Guard cases run against the fixture without the new keywords. Declaration cases check the option as it is "
                 "declared, and help cases check its help line; they step through their own nodes."),
    }


def interp(q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG001
    return _summary(package_api.resolve(q.get("id", ""))["id"])


def parse_input(q: dict[str, str]) -> Invocation:
    """Typed input as data: text lengths are capped, nothing is evaluated."""
    argv_t, env_t, cfg_t, def_t = (q.get(k, "") for k in ("argv", "env", "config", "defaults"))
    for t in (argv_t, env_t, cfg_t, def_t):
        if len(t) > MAX_TEXT:
            raise ValueError(f"input is limited to {MAX_TEXT} characters per field")
    try:
        argv = tuple(shlex.split(argv_t)) if argv_t.strip() else ()
    except ValueError as exc:
        raise ValueError(f"cannot split the arguments: {exc}") from None
    if len(argv) > MAX_TOKENS:
        raise ValueError(f"at most {MAX_TOKENS} arguments")
    env: dict[str, str] = {}
    for ln in [x for x in env_t.splitlines() if x.strip()][:MAX_ITEMS]:
        if "=" not in ln:
            raise ValueError("environment lines look like NAME=value")
        k, v = ln.split("=", 1)
        env[k.strip()] = v
    cfg, dfl = (_json_map(cfg_t, "config"), _json_map(def_t, "defaults"))
    return Invocation(argv=argv, env=env, config=cfg, defaults=dfl)


def _json_map(text: str, what: str) -> dict[str, Any]:
    if not text.strip():
        return {}
    try:
        d = json.loads(text)
    except ValueError:
        raise ValueError(f"{what} must be a JSON object such as {{\"name\": \"value\"}}") from None
    if not isinstance(d, dict) or len(d) > MAX_ITEMS:
        raise ValueError(f"{what} must be a JSON object of at most {MAX_ITEMS} entries")
    for v in d.values():
        if not (isinstance(v, (str, int, float, bool)) or v is None or (isinstance(v, list) and len(v) <= MAX_ITEMS
                                                                         and all(isinstance(x, (str, int, float, bool)) for x in v))):
            raise ValueError(f"{what} values must be text, numbers, true/false, null or short lists of those")
    return d


def evaluate(q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG001
    mid = package_api.resolve(q.get("id", ""))["id"]
    m = model(mid)
    pid = package_api.package_dir(m.row).rsplit("/", 1)[-1]
    if q.get("case"):
        it = next((x for x in m.items if x.key == q["case"]), None)
        if it is None:
            raise KeyError("no such case")
        feat = m.plain if it.kind == "guard" else m.feature
        j, sig, raw = answer(feat, it)
        if it.inv is None:
            nodes = single_nodes(feat, it, j)
            fail = next((n for n in nodes if n["status"] == "failed"), None)
        else:
            tr, out = run_traced(feat, it.inv)
            nodes = build_nodes(feat, tr, out)
            fail = next((n for n in nodes if n["status"] == "failed"), None)
        return {"id": pid, "case": it.key, "kind": it.kind, "guard": it.kind == "guard", "input": _inputs(it), "nodes": nodes,
                "outcome": j, "first_failure": ({"node": fail["id"], "label": fail["label"]} if fail else None),
                "mutants": mutant_answers(m, it, sig), "typed": False}
    inv = parse_input(q)
    it = Item("typed", "invocation", "*", "typed input", inv=inv)
    try:
        tr, out = run_traced(m.feature, inv)
    except Unsupported as exc:
        return {"id": pid, "input": inv_json(inv), "unsupported": str(exc), "nodes": [], "outcome": None, "mutants": [],
                "typed": True}
    nodes = build_nodes(m.feature, tr, out)
    fail = next((n for n in nodes if n["status"] == "failed"), None)
    return {"id": pid, "case": None, "kind": "typed", "guard": False, "input": inv_json(inv), "nodes": nodes,
            "outcome": outcome_json(out), "first_failure": ({"node": fail["id"], "label": fail["label"]} if fail else None),
            "mutants": mutant_answers(m, it, _sig(out)), "typed": True}


GET_ROUTES = {"p/interp": interp, "p/interp-eval": evaluate}
