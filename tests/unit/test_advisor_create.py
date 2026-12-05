"""Phase 5: candidate kinds that create code, bundles (hunk merge), and stacking by per-test vectors. No model, no
Docker: a toy package, a fake adapter and a fake oracle whose vector is a function of the candidate's source."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

import pytest

from repoforge.advisor import create
from repoforge.advisor.candidates import Index, list_sites
from repoforge.advisor.controller import Budget, replay
from repoforge.advisor.rankers import HeuristicRanker, RandomRanker
from repoforge.advisor.stack import flat, n_sites, need_key, stack_search, useful
from repoforge.advisor.templates import make_bundle, materialize
from repoforge.ir import load_feature

ROOT = Path(__file__).resolve().parents[2]
SRC = '''class Param:
    def __init__(self, name):  # unknown keywords are an error, as in the real library
        self.name = name

    def process(self, ctx, value):
        value = self.cast(ctx, value)
        return value

    def cast(self, ctx, value):
        return value

    def lookup(self, ctx, value):
        source = "cli"
        if value is None:
            value = ctx.get("env")
            source = "env"
        if value is None:
            value = ctx.get("map")
            source = "map"
        return value, source


class Opt(Param):
    def __init__(
        self,
        name,
        show=False,
        **attrs,
    ):
        super().__init__(name, **attrs)
        self.show = show

    def to_info_dict(self):
        info_dict = {"name": self.name}
        return info_dict

    def help_record(self, ctx):
        extra_items = []
        if self.show:
            extra_items.append("shown")
        if extra_items:
            return ", ".join(extra_items)
        return ""
'''
FILES = {"pkg/core.py": SRC}


class Adapter:
    """The conventions a repository adapter supplies (here: a toy package)."""

    @staticmethod
    def annotation(value_type, binds=None):  # noqa: ANN001, ANN205
        return ("bool", "False") if value_type == "bool" else ("int | None", "None")

    @staticmethod
    def info_method():  # noqa: ANN205
        return "to_info_dict", "info_dict"

    @staticmethod
    def raise_forms(error_class):  # noqa: ANN001, ANN205
        return ["raise ValueError(<<msg>>)"]

    @staticmethod
    def message_field(key, *, value, attr, count):  # noqa: ANN001, ANN205
        return {"value.str": value, "bound": attr, "limit": attr, "count": count}.get(key)

    @staticmethod
    def op_entries(op):  # noqa: ANN001, ANN205
        return {"validate": ["Param.process"], "transform": ["Param.cast"], "help_fragment": ["Opt.help_record"]}.get(
            op, [])


DECLS = create.Decls(
    kwargs=[create.Kwarg("Opt", "limit", "int | None", "None", True),
            create.Kwarg("Opt", "trim", "bool", "False", False)],
    checks=[create.Check("v_max", "limit", "Opt", "V > A", "V", "{value} is above {bound}.",
                         {"value": "value.str", "bound": "bound"}, "bad_parameter")],
    transforms=[create.Transform("t_strip", "trim", "Opt", "A", "isinstance(V, str)", "V.strip()")],
    helps=[create.Help("h_max", "limit", "Opt", "max {value}")],
    precedence=True)


def _index():
    idx = Index(dict(FILES))
    sites = list_sites(idx, ["Opt", "Param.process", "Param.cast", "Opt.help_record", "Param.lookup"], set(), limit=20)
    return idx, sites


def _run(src: str) -> dict:
    ns: dict = {}
    exec(compile(src, "pkg/core.py", "exec"), ns)  # noqa: S102 - the toy package, built by the test
    return ns


def _first(cands, kind, **fills):
    return next(c for c in cands if c.template == kind and all(c.fills.get(k) == v for k, v in fills.items()))


def test_declarations_come_from_the_spec_only() -> None:
    from repoforge.adapters.click_bindings import advisor as A

    mv = create.declarations(load_feature(ROOT / "specs/click/new-p3/max-value.ir.yaml"), A)
    assert [(k.owner, k.name, k.annotation, k.default) for k in mv.kwargs] == [("Option", "max_value", "int | None",
                                                                              "None")]
    assert [(c.op, c.attr, c.compare) for c in mv.checks] == [("w_max", "max_value", "V > A")]
    assert mv.checks[0].template == "{value} is above the maximum of {bound}." and mv.helps[0].template == "max {value}"
    vm = create.declarations(load_feature(ROOT / "specs/click/new-p3/variadic-min.ir.yaml"), A)
    assert vm.kwargs[0].owner == "Argument" and vm.checks[0].compare == "len(V) < A"  # binds length.min
    sl = create.declarations(load_feature(ROOT / "specs/click/new-p5/strip-length.ir.yaml"), A)
    assert [t.expr for t in sl.transforms] == ["V.strip()"] and sl.transforms[0].attr == "strip_whitespace"
    assert sl.checks[0].attr == "min_length"


def test_new_kwarg_adds_the_keyword_the_attribute_and_the_info_entry() -> None:
    idx, sites = _index()
    cands = create.generate(idx, sites, DECLS, Adapter)
    kw = [c for c in cands if c.template == "new-kwarg"]
    assert {(c.fills["name"], c.fills["store"]) for c in kw} == {("limit", "after-super-init"), ("limit", "body-start"),
                                                                ("trim", "after-super-init"), ("trim", "body-start")}
    c = materialize(idx, _first(cands, "new-kwarg", name="limit", store="after-super-init"))
    assert "        show=False,\n        limit: int | None = None,\n        **attrs," in c.new_source  # its own line
    one = Index({"m.py": "class Opt:\n    def __init__(self, name, **attrs):\n        self.name = name\n"})
    s1 = list_sites(one, ["Opt"], set(), limit=5)
    c1 = materialize(one, _first(create.generate(one, s1, create.Decls(kwargs=DECLS.kwargs[1:]), Adapter), "new-kwarg",
                                 store="body-start"))
    assert "def __init__(self, name, trim: bool = False, **attrs):" in c1.new_source  # a one-line signature
    ns = _run(c.new_source)
    o = ns["Opt"]("x", limit=3)
    assert o.limit == 3 and o.to_info_dict() == {"name": "x", "limit": 3} and ns["Opt"]("y").to_info_dict() == {
        "name": "y"}


def test_check_transform_and_help_parts_read_the_new_attribute() -> None:
    idx, sites = _index()
    cands = create.generate(idx, sites, DECLS, Adapter)
    check = _first(cands, "check-attr")
    assert idx.funcs[check.func].qualname == "Param.process"  # the validate family's entry first
    trans = _first(cands, "transform-attr")
    assert idx.funcs[trans.func].qualname == "Param.cast"
    helpc = _first(cands, "help-append")
    b = materialize(idx, make_bundle([_first(cands, "new-kwarg", name="limit", store="after-super-init"),
                                      _first(cands, "new-kwarg", name="trim", store="after-super-init"),
                                      check, trans, helpc]))
    ns = _run(b.files()["pkg/core.py"])
    o = ns["Opt"]("x", limit=2)
    with pytest.raises(ValueError, match="3 is above 2."):
        o.process({}, 3)
    assert o.process({}, 2) == 2 and ns["Opt"]("t", trim=True).process({}, "  a  ") == "a"
    assert ns["Opt"]("y").process({}, 99) == 99  # no keyword: unchanged
    assert ns["Opt"]("z", limit=5, show=True).help_record({}) == "shown, max 5"
    # in a base class method the attribute is read with getattr: other subclasses do not have it
    assert "getattr(self, 'limit', None) is not None" in check.fills["gate"]


def test_reorder_class_attr_and_module_const() -> None:
    idx, sites = _index()
    decls = create.Decls(kwargs=DECLS.kwargs[:1], messages=[("too_big", "{value} is too big")], precedence=True)
    cands = create.generate(idx, sites, decls, Adapter)
    r = materialize(idx, _first(cands, "reorder"))
    src = r.new_source
    assert src.index('value = ctx.get("map")') < src.index('value = ctx.get("env")')
    ns = _run(src)
    assert ns["Param"]("p").lookup({"env": 1, "map": 2}, None) == (2, "map")
    ca = materialize(idx, _first(cands, "class-attr", cls="Param"))
    assert _run(ca.new_source)["Param"].limit is None
    mc = materialize(idx, _first(cands, "module-const"))
    assert _run(mc.new_source)["_TOO_BIG"] == "{value} is too big"


def test_merge_combines_hunks_and_rejects_overlaps() -> None:
    base = {"m.py": "a\nb\nc\nd\n"}
    one = {"m.py": "a\nX\nb\nc\nd\n"}  # insert before b
    two = {"m.py": "a\nb\nc\nY\nd\n"}  # insert before d
    three = {"m.py": "a\nZ\nb\nc\nd\n"}  # insert before b too
    clash = {"m.py": "a\nB\nc\nd\n"}  # replaces b
    clash2 = {"m.py": "a\nBB\nc\nd\n"}
    assert create.merge(base, [one, two]) == {"m.py": "a\nX\nb\nc\nY\nd\n"}
    assert create.merge(base, [one, three]) == {"m.py": "a\nX\nZ\nb\nc\nd\n"}  # same point: the parts' order
    assert create.merge(base, [three, one]) == {"m.py": "a\nZ\nX\nb\nc\nd\n"}
    assert create.merge(base, [clash, clash2]) is None
    assert create.merge(base, [one]) == one
    assert create.bundle_id(["c-1", "c-2"]) != create.bundle_id(["c-2", "c-1"])


def test_useful_requires_a_fix_and_no_breakage() -> None:
    parent = {"a": True, "b": False, "c": False}
    assert useful({"a": True, "b": True, "c": False}, parent) == (True, ["b"], [])
    assert useful({"a": False, "b": True, "c": True}, parent) == (False, ["b", "c"], ["a"])
    assert useful(dict(parent), parent) == (False, [], [])


@dataclass
class V:
    ok: bool
    first_failure: str | None = None
    tail: str = ""
    seconds: float = 0.0


class FakeOracle:
    """Tests: ``build`` needs both keywords (the command declares both); ``big`` the check; ``strip`` the transform;
    ``help`` the help item."""

    def __init__(self) -> None:
        self.calls = 0

    def vector(self, files: dict[str, str]) -> dict[str, bool]:
        self.calls += 1
        src = next(iter(files.values())) if files else SRC
        try:
            ns = _run(src)
            o = ns["Opt"]("x", limit=2, trim=False, show=True)
            t = ns["Opt"]("t", trim=True)
        except Exception:  # noqa: BLE001 - the toy command does not build: every test fails
            return {"build": False, "big": False, "strip": False, "help": False}
        def test(fn) -> bool:  # noqa: ANN001 - a test that raises fails, as pytest would report it
            try:
                return bool(fn())
            except Exception:  # noqa: BLE001
                return False

        def big() -> bool:
            try:
                o.process({}, 3)
            except ValueError as e:
                return str(e) == "3 is above 2."
            return False

        return {"build": True, "big": test(big), "strip": test(lambda: t.process({}, " a ") == "a"),
                "help": test(lambda: o.help_record({}) == "shown, max 2")}

    def check(self, files: dict[str, str]) -> V:
        return V(all(self.vector(files).values()))


def test_stacking_builds_the_bundle_from_useful_parts_and_replays() -> None:
    idx, sites = _index()
    cands = create.generate(idx, sites, DECLS, Adapter)
    orc = FakeOracle()
    res = stack_search(idx, sites, cands, orc, HeuristicRanker(), "op", budget=Budget(compiles=40, questions=12),
                       decls=DECLS)
    assert res.accepted is not None and res.accepted.template == "bundle" and res.questions == 0
    kinds = sorted(p.template for p in res.accepted.parts)
    assert kinds == ["check-attr", "help-append", "new-kwarg", "new-kwarg", "transform-attr"]
    assert res.compiles <= 40 and n_sites(res.accepted.parts) <= 4
    stacks = [e for e in res.log.entries if e["type"] == "decision" and e["kind"] == "stack"]
    assert stacks and all(e["parts"] for e in stacks)
    v = res.log.entries[-1]
    assert v["type"] == "verdict" and v["accepted"] == res.accepted.id and v["parts"] == [p.id for p in
                                                                                          res.accepted.parts]
    # replay: the regenerated list and the log rebuild the same files with no oracle and no model
    idx2, sites2 = _index()
    again = replay(res.log.entries, idx2, create.generate(idx2, sites2, DECLS, Adapter))
    assert again is not None and again.files() == res.accepted.files()


def test_stacking_respects_the_budget_and_random_answers_the_same_questions() -> None:
    idx, sites = _index()
    cands = create.generate(idx, sites, DECLS, Adapter)
    res = stack_search(idx, sites, cands, FakeOracle(), HeuristicRanker(), "op", budget=Budget(compiles=3, questions=12),
                       decls=DECLS)
    assert res.accepted is None and res.compiles == 3 and res.stopped == "budget: compiles"
    rnd = stack_search(idx, sites, cands, FakeOracle(), RandomRanker(7), "op", budget=Budget(compiles=60, questions=12),
                       decls=DECLS)
    asked = [e["kind"] for e in rnd.log.entries if e["type"] == "question"]
    assert asked and asked[0] == "assign" and rnd.questions == 0  # random: no model, nothing counted


def test_need_keys_and_flat_seeds() -> None:
    idx, sites = _index()
    cands = create.generate(idx, sites, DECLS, Adapter)
    kw = [c for c in cands if c.template == "new-kwarg" and c.fills["store"] == "after-super-init"]
    seed = make_bundle(kw)
    assert flat(seed) == kw and flat(kw[0]) == [kw[0]]
    assert need_key(kw[0]) == "new-kwarg:limit" and need_key(_first(cands, "check-attr")) == "check-attr:v_max"


def test_value_length_cases_and_the_plain_fixture_without_the_transform() -> None:
    from repoforge.synth.cases import derive_cases

    f = load_feature(ROOT / "specs/click/new-p5/strip-length.ir.yaml")
    cases = {c.label: c for c in derive_cases(f)}
    assert {"min-2-chars", "min-3-chars", "min-4-chars", "min-padded-2-chars"} <= set(cases)
    assert cases["min-padded-2-chars"].outcome.error.message == "'qq' is shorter than 3 characters."
    guard = cases["without-keyword-min-padded-2-chars"]
    assert guard.plain and guard.outcome.values["user"] == "  qq  "  # without the keywords: not stripped either
    mu = {c.label for c in derive_cases(load_feature(ROOT / "specs/click/new/max-uses.ir.yaml"))}
    assert not any(x.endswith("-chars") for x in mu)  # applies_to: items is unchanged


def test_a_regex_check_on_a_base_class_keyword_imports_re() -> None:
    from repoforge.adapters.click_bindings import advisor as A

    f = load_feature(ROOT / "specs/click/new-p5/value-pattern.ir.yaml")
    d = create.declarations(f, A)
    assert [(k.owner, k.name) for k in d.kwargs] == [("Parameter", "value_pattern")]
    assert len(d.checks) == 1 and d.checks[0].compare == "re.fullmatch(A, str(V)) is None"  # one check per keyword
    idx, sites = _index()
    decls = create.Decls(kwargs=[create.Kwarg("Param", "value_pattern", "str | None", "None", False)],
                         checks=[create.Check("p", "value_pattern", "Param", d.checks[0].compare, "V", "bad {value}",
                                              {"value": "value.str"}, "bad_parameter")])
    cands = create.generate(idx, sites, decls, Adapter)
    b = materialize(idx, make_bundle([_first(cands, "new-kwarg"), _first(cands, "check-attr")]))
    src = b.files()["pkg/core.py"]
    assert "import re" in src and "        value_pattern: str | None = None," not in src  # one-line signature here
    ns = _run(src)
    with pytest.raises(ValueError, match="bad 12"):
        ns["Opt"]("x", value_pattern="[a-z]+").process({}, "12")
    assert ns["Opt"]("x", value_pattern="[a-z]+").process({}, "ab") == "ab"


def test_strict_gate_rejects_regressions_and_failing_fail_to_pass(tmp_path) -> None:
    from repoforge.advisor.gate import StrictGate

    (tmp_path / "src" / "pkg").mkdir(parents=True)
    (tmp_path / "tests").mkdir()
    (tmp_path / "src" / "pkg" / "__init__.py").write_text("", encoding="utf-8")
    (tmp_path / "src" / "pkg" / "core.py").write_text("def add(a, b):\n    return a + b\n\n\ndef neg(a):\n    return a\n",
                                                      encoding="utf-8")
    (tmp_path / "tests" / "__init__.py").write_text("", encoding="utf-8")
    (tmp_path / "tests" / "test_core.py").write_text(
        "from pkg.core import add, neg\n\n\ndef test_add():\n    assert add(1, 2) == 3\n", encoding="utf-8")
    # the commit's version of the test file adds a test that fails at the parent (fail-to-pass)
    overlay = {"tests/test_core.py": b"from pkg.core import add, neg\n\n\ndef test_add():\n    assert add(1, 2) == 3\n"
                                     b"\n\ndef test_neg():\n    assert neg(2) == -2\n"}
    gate = StrictGate(tmp_path, lambda paths: ["tests/test_core.py"], f2p=["tests.test_core::test_neg"],
                      overlay=overlay)
    try:
        fixed = "def add(a, b):\n    return a + b\n\n\ndef neg(a):\n    return -a\n"
        broke = "def add(a, b):\n    return a - b\n\n\ndef neg(a):\n    return -a\n"
        nothing = "def add(a, b):\n    return a + b\n\n\ndef neg(a):\n    return a\n"
        assert gate({"src/pkg/core.py": fixed}) == (True, "")
        ok, why = gate({"src/pkg/core.py": broke})
        assert not ok and "guard tests broken" in why and "test_add" in why
        ok, why = gate({"src/pkg/core.py": nothing})
        assert not ok and "fail-to-pass still fails" in why
        assert (tmp_path / "src" / "pkg" / "core.py").read_text(encoding="utf-8").endswith("return a\n")  # untouched
    finally:
        gate.close()


def test_transform_mutants_and_no_change_for_specs_without_transforms() -> None:
    from repoforge.synth.mutants import mutants

    ids = [m.id for m in mutants(load_feature(ROOT / "specs/click/new-p5/argument-lowercase.ir.yaml"))]
    assert ids == ["m1-flip-precedence-c-src", "m2-drop-transform-c-low", "m3-alter-transform-c-low"]
    alt = next(m for m in mutants(load_feature(ROOT / "specs/click/new-p5/argument-lowercase.ir.yaml"))
               if m.kind == "alter-transform")
    assert next(o for o in alt.feature.ops if o.id == "c_low").fn.kind == "strip"
    mu = [m.kind for m in mutants(load_feature(ROOT / "specs/click/new/max-uses.ir.yaml"))]
    assert "drop-transform" not in mu and "alter-transform" not in mu


def test_logreplay_mutant_runs_use_the_regenerated_mutant():
    """Phase 5: an advisor run inside a ``mutant`` substep replays on that mutant (regenerated by id from the original
    spec and checked against the recorded copy), not on the setup's original spec."""
    from pathlib import Path

    import pytest

    from repoforge.advisor.logreplay import _events, _mutated_feature
    from repoforge.ir import load_feature
    from repoforge.synth.mutants import mutants

    spec = Path("specs/click/new-p3/variadic-min.ir.yaml")
    m = next(x for x in mutants(load_feature(spec)) if x.kind == "shift-boundary")
    recorded = m.feature.model_dump(mode="json")
    tree = {"events": [{"type": "advisor.setup", "spec": str(spec)},
                       {"kind": "mutant", "name": m.id, "inputs": {"mutated_spec": recorded},
                        "events": [{"type": "advisor.setup", "spec": str(spec)}]}]}
    ev = _events(tree)
    assert [mu and mu["name"] for _, mu in ev] == [None, m.id]
    # the recorded copy with sorted keys (as the capture stores it) yields the in-process mutant, field order included
    resorted = __import__("json").loads(__import__("json").dumps(recorded, sort_keys=True))
    got = _mutated_feature(resorted, None, spec, m.id)
    assert got is m.feature or got.model_dump(mode="json") == recorded
    fmt = [o for o in got.ops if o.op == "format_error"]
    assert all(list(o.fields) == list(p.fields) for o, p in zip(fmt, [o for o in m.feature.ops if o.op == "format_error"]))
    with pytest.raises(ValueError):
        _mutated_feature(resorted, None, spec, "m99-none")
    other = next(x for x in mutants(load_feature(spec)) if x.id != m.id)
    with pytest.raises(ValueError):
        _mutated_feature(other.feature.model_dump(mode="json"), None, spec, m.id)
