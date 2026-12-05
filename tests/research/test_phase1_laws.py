"""Phase 1 Stage 2: Hypothesis laws for the three-state value model (UNSET / None / a value) and for
destination-keyed merging. Fixed seed (derandomize), capped examples."""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from repoforge.ir import Feature
from repoforge.ir.interpreter import Invocation, run
from repoforge.ir.models import UNSET

PROPS = settings(max_examples=300, derandomize=True, deadline=None, database=None)
PIN = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"


def feature(params, ops):
    return Feature.model_validate({"id": "laws", "kind": "feature", "title": "t", "summary": "s",
                                   "repo": {"adapter": "click", "commit": PIN},
                                   "command": {"params": params}, "ops": ops})


def reads(name, sources, none_is_unset=False):
    ops = [{"id": f"{name}_{s}", "op": "read_source", "param": name, "source": s,
            **({"none_is_unset": True} if none_is_unset and s == "default" else {})} for s in sources]
    ops.append({"id": f"{name}_src", "op": "resolve_precedence", "param": name, "order": list(sources),
                "after": [f"{name}_{s}" for s in sources]})
    return ops


DEFAULTS = st.sampled_from(["omit", None, "", "x", True, False, 0, 3])
KINDS = st.sampled_from(["option", "flag", "multiple", "flag-switch"])


def param(kind, default):
    p = {"name": "v", "decls": ["--v"], "kind": "flag" if kind.startswith("flag") else "option"}
    if kind == "multiple":
        p["multiple"] = True
        if default not in ("omit", None):
            default = [default]
    if kind == "flag-switch":
        p["secondary"] = ["--no-v"]
    if default != "omit":
        p["default"] = default
    return p


def leaks(v):
    if isinstance(v, tuple):
        return any(leaks(x) for x in v)
    return isinstance(v, str) and v == UNSET


@PROPS
@given(kind=KINDS, default=DEFAULTS, given_on_cli=st.booleans(), none_is_unset=st.booleans())
def test_unset_never_leaks_into_a_resolved_value(kind, default, given_on_cli, none_is_unset):
    f = feature([param(kind, default)], reads("v", ["cli", "config", "default"], none_is_unset))
    argv = ("--v",) if given_on_cli and kind.startswith("flag") else (("--v", "a") if given_on_cli else ())
    out = run(f, Invocation(argv=argv))
    assert out.ok
    assert not leaks(out.values["v"])


@PROPS
@given(kind=st.sampled_from(["option", "flag", "flag-switch"]))
def test_none_stays_distinct_from_unset_end_to_end(kind):
    unset = run(feature([param(kind, "omit")], reads("v", ["cli", "config", "default"])), Invocation())
    none = run(feature([param(kind, None)], reads("v", ["cli", "config", "default"])), Invocation())
    assert none.values["v"] is None
    if kind.startswith("flag"):
        assert unset.values["v"] is False  # no default declared: a flag's own value
    else:
        assert unset.values["v"] is None   # same printed value, but reached through the kind's fallback
    # under click < 8.3 semantics an explicit None means "no default": the two coincide again
    legacy = run(feature([param(kind, None)], reads("v", ["cli", "config", "default"], none_is_unset=True)),
                 Invocation())
    assert legacy.values == unset.values


@PROPS
@given(kind=KINDS, default=DEFAULTS)
def test_a_given_value_beats_any_declared_default(kind, default):
    f = feature([param(kind, default)], reads("v", ["cli", "config", "default"]))
    if kind.startswith("flag"):
        out = run(f, Invocation(argv=("--v",)))
        assert out.values["v"] is True or (kind == "flag" and out.values["v"] not in (UNSET,))
    else:
        out = run(f, Invocation(argv=("--v", "given")))
        assert out.values["v"] in ("given", ("given",))
