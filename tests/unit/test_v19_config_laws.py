"""v1.9 E1: Hypothesis laws of `config_lookup` on the Python interpreter (the Lean twins are in
lean/RepoForgeIR/Laws/Config.lean)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from hypothesis import given, settings
from hypothesis import strategies as st

from repoforge.ir.interpreter import Interpreter, Invocation, Unsupported, config_paths, lookup_path
from repoforge.ir.models import Feature
from repoforge.ir.validation import load_feature

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "v19"
F = load_feature(FIX / "cfg-text-key-section.ir.yaml")
OP = next(o for o in F.ops if o.op == "config_lookup")
P = F.param(OP.param)
PATHS = config_paths(OP, P)
KEYS = sorted({k for p in PATHS for k in p} | {P.key, "other"})
TEXT = st.sampled_from(["alpha", "beta", "gamma", "x", ""])
LEAF = st.one_of(TEXT, st.integers(-3, 9), st.none())


def _without_op(f: Feature) -> Feature:
    data = f.model_dump(mode="json", exclude_none=True)
    data["ops"] = [o for o in data["ops"] if o["op"] != "config_lookup"]
    return Feature.model_validate(data)


PLAIN = _without_op(F)
TREE = st.recursive(LEAF, lambda kids: st.dictionaries(st.sampled_from(KEYS), kids, min_size=1, max_size=3),
                    max_leaves=6)
CONFIG = st.dictionaries(st.sampled_from(KEYS), TREE, max_size=4)


def run(f: Feature, inv: Invocation) -> Any:
    try:
        out = Interpreter(f).run(inv)
    except Unsupported:
        return "unsupported"
    return (dict(out.values), dict(out.sources), out.error and (out.error.error_class, out.error.message))


@settings(max_examples=300, deadline=None, derandomize=True)
@given(CONFIG)
def test_first_present_path_wins(cfg: dict) -> None:
    present = [lookup_path(cfg, p) for p in PATHS]
    hit = next((v for ok, v in present if ok), None)
    if hit is None or isinstance(hit, (dict, list)):
        return
    out = run(F, Invocation(config=cfg))
    if out == "unsupported":
        return
    assert out[0][P.key] == hit and out[1][P.key] == "config"


@settings(max_examples=300, deadline=None, derandomize=True)
@given(CONFIG)
def test_no_present_path_is_the_library_unchanged(cfg: dict) -> None:
    if any(lookup_path(cfg, p)[0] for p in PATHS):
        return
    a, b = run(F, Invocation(config=cfg)), run(PLAIN, Invocation(config=cfg))
    if "unsupported" in (a, b):
        return
    assert a == b


@settings(max_examples=200, deadline=None, derandomize=True)
@given(CONFIG, TEXT.filter(bool))
def test_command_line_beats_any_configuration(cfg: dict, given_value: str) -> None:
    out = run(F, Invocation(argv=(P.decls[-1], given_value), config=cfg))
    if out != "unsupported" and out[2] is None:
        assert out[0][P.key] == given_value and out[1][P.key] == "cli"


@settings(max_examples=200, deadline=None, derandomize=True)
@given(CONFIG)
def test_order_matters_only_when_both_are_present(cfg: dict) -> None:
    flipped = F.model_copy(deep=True)
    data = flipped.model_dump(mode="json", exclude_none=True)
    for o in data["ops"]:
        if o["op"] == "config_lookup":
            o["order"] = "section-first"
    g = Feature.model_validate(data)
    both = all(lookup_path(cfg, p)[0] for p in PATHS)
    if not both:
        assert run(F, Invocation(config=cfg)) == run(g, Invocation(config=cfg))
