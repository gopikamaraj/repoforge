"""Phase 0 Stage 2: property tests (Hypothesis) for the catalogue's laws on the reference interpreter.

Fixed seed (derandomize) and a capped number of examples, so the evidence run is reproducible.
"""

from __future__ import annotations

import itertools
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from repoforge.ir import Feature, load_feature
from repoforge.ir.interpreter import Interpreter, Invocation, Seconds, compact, run

ROOT = Path(__file__).resolve().parents[2]
CONFLICTS = load_feature(ROOT / "specs" / "click" / "golden" / "conflicts-with.ir.yaml")
DURATION = load_feature(ROOT / "specs" / "click" / "golden" / "duration.ir.yaml")
PROPS = settings(max_examples=300, derandomize=True, deadline=None, database=None)
SRC = ["cli", "env", "config", "default"]


def feature(params, ops):
    return Feature.model_validate({"id": "prop", "kind": "feature", "title": "t", "summary": "s",
                                   "repo": {"adapter": "click", "commit": "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"},
                                   "command": {"params": params}, "ops": ops})


# --- conflict: symmetric and independent of argument order ----------------------------------------

conflict_tokens = st.lists(st.sampled_from(["--json", "--yaml", "-o"]), unique=True)
flag_env = st.sampled_from([None, "1", "0", "true", "no", ""])


def _argv(tokens):
    out = []
    for t in tokens:
        out += [t, "out.txt"] if t == "-o" else [t]
    return out


@PROPS
@given(tokens=conflict_tokens, ej=flag_env, ey=flag_env, eo=st.sampled_from([None, "", "x"]),
       perm_seed=st.randoms(use_true_random=False))
def test_conflict_outcome_does_not_depend_on_argument_order(tokens, ej, ey, eo, perm_seed):
    env = {k: v for k, v in (("APP_JSON", ej), ("APP_YAML", ey), ("APP_OUTPUT", eo)) if v is not None}
    shuffled = list(tokens)
    perm_seed.shuffle(shuffled)
    a = run(CONFLICTS, Invocation(argv=tuple(_argv(tokens)), env=env))
    b = run(CONFLICTS, Invocation(argv=tuple(_argv(shuffled)), env=env))
    assert a == b


@PROPS
@given(tokens=conflict_tokens, ej=flag_env, ey=flag_env)
def test_conflict_is_symmetric_in_its_declaration(tokens, ej, ey):
    env = {k: v for k, v in (("APP_JSON", ej), ("APP_YAML", ey)) if v is not None}
    swapped_ops = []
    for o in CONFLICTS.model_dump(mode="json")["ops"]:
        if o["op"] == "conflict":
            o = {**o, "params": list(reversed(o["params"]))}
        swapped_ops.append(o)
    swapped = Feature.model_validate({**CONFLICTS.model_dump(mode="json"), "ops": swapped_ops})
    inv = Invocation(argv=tuple(_argv(tokens)), env=env)
    assert run(CONFLICTS, inv) == run(swapped, inv)


@PROPS
@given(tokens=conflict_tokens, ej=flag_env, ey=flag_env, eo=st.sampled_from([None, "", "x"]))
def test_conflict_fires_iff_some_declared_pair_is_both_explicit(tokens, ej, ey, eo):
    env = {k: v for k, v in (("APP_JSON", ej), ("APP_YAML", ey), ("APP_OUTPUT", eo)) if v is not None}
    explicit = {"json_": "--json" in tokens or bool(ej), "yaml": "--yaml" in tokens or bool(ey),
                "output": "-o" in tokens or bool(eo)}
    expect_error = (explicit["json_"] and explicit["yaml"]) or (explicit["output"] and explicit["yaml"])
    out = run(CONFLICTS, Invocation(argv=tuple(_argv(tokens)), env=env))
    assert (out.error is not None) == expect_error
    if out.error:
        assert out.error.exit_code == 2 and out.error.error_class == "usage"
        assert out.error.message.startswith("Option '--json'") or out.error.message.startswith("Option '--yaml'")


# --- precedence: total and deterministic -----------------------------------------------------------


def precedence_feature(order):
    params = [{"name": "v", "decls": ["--v"], "envvar": "V", "default": "from-default"}]
    ops = [{"id": f"r_{s}", "op": "read_source", "param": "v", "source": s} for s in SRC]
    ops.append({"id": "rp", "op": "resolve_precedence", "param": "v", "order": list(order),
                "after": [f"r_{s}" for s in SRC]})
    ops.append({"id": "st", "op": "record_state", "param": "v", "after": ["rp"]})
    return feature(params, ops)


@PROPS
@given(order=st.permutations(SRC), cli=st.booleans(), env=st.booleans(), cfg=st.booleans())
def test_precedence_is_total_and_picks_the_first_source_with_data(order, cli, env, cfg):
    f = precedence_feature(order)
    inv = Invocation(argv=("--v", "from-cli") if cli else (), env={"V": "from-env"} if env else {},
                     config={"v": "from-config"} if cfg else {})
    out = run(f, inv)
    present = {"cli": cli, "env": env, "config": cfg, "default": True}
    expected = next(s for s in order if present[s])
    assert out.ok
    assert out.sources["v"] == expected  # exactly one source, always
    assert out.values["v"] == f"from-{expected}"
    assert run(f, inv) == out  # deterministic


# --- accumulate: never exceeds max without an error -------------------------------------------------


def accumulate_feature(max_count, inclusive=True):
    params = [{"name": "tag", "decls": ["--tag"], "multiple": True, "envvar": "TAGS", "api_args": {}}]
    ops = [
        {"id": "r_cli", "op": "read_source", "param": "tag", "source": "cli"},
        {"id": "r_env", "op": "read_source", "param": "tag", "source": "env"},
        {"id": "r_def", "op": "read_source", "param": "tag", "source": "default"},
        {"id": "rp", "op": "resolve_precedence", "param": "tag", "order": ["cli", "env", "default"],
         "after": ["r_cli", "r_env", "r_def"]},
        {"id": "acc", "op": "accumulate", "param": "tag", "max_count": max_count, "inclusive": inclusive,
         "count_sources": ["cli", "env"], "after": ["rp"], "on_error": "m"},
        {"id": "m", "op": "format_error", "error_class": "usage",
         "template": "{opt} at most {limit} (got {n})", "fields": {"opt": "param.opts", "limit": "limit", "n": "count"}},
    ]
    return feature(params, ops)


@PROPS
@given(max_count=st.integers(1, 6), n_cli=st.integers(0, 10), n_env=st.integers(0, 10),
       inclusive=st.booleans())
def test_accumulate_never_exceeds_max_without_error(max_count, n_cli, n_env, inclusive):
    f = accumulate_feature(max_count, inclusive)
    argv = tuple(itertools.chain.from_iterable(("--tag", f"t{i}") for i in range(n_cli)))
    env = {"TAGS": " ".join(f"e{i}" for i in range(n_env))} if n_env else {}
    out = run(f, Invocation(argv=argv, env=env))
    allowed = max_count if inclusive else max_count - 1
    if out.ok:
        assert len(out.values["tag"]) <= allowed
    else:
        used = n_cli if n_cli else n_env
        assert used > allowed
        assert out.error.message == f"'--tag' at most {max_count} (got {used})"


# --- parse: round-trips for each grammar ---------------------------------------------------------

DUR_GRAMMAR = DURATION.op("t_parse").grammar
NO_BOUNDS = feature([{"name": "d", "decls": ["--d"], "type": "str"}], [
    {"id": "p", "op": "parse", "param": "d", "grammar": DUR_GRAMMAR.model_dump(mode="json"), "on_error": "m"},
    {"id": "m", "op": "format_error", "error_class": "bad_parameter", "template": "bad {v}", "fields": {"v": "raw.repr"}},
])


@PROPS
@given(n=st.integers(0, DUR_GRAMMAR.max_total))
def test_number_with_units_round_trips(n):
    text = compact(n, DUR_GRAMMAR.units)
    out = run(NO_BOUNDS, Invocation(argv=("--d", text)))
    assert out.ok and out.values["d"] == Seconds(n)
    # the bare-number form is the same value
    assert run(NO_BOUNDS, Invocation(argv=("--d", str(n)))).values["d"] == Seconds(n)


@PROPS
@given(n=st.integers(DUR_GRAMMAR.max_total + 1, DUR_GRAMMAR.max_total * 10))
def test_number_with_units_above_max_total_is_an_error(n):
    out = run(NO_BOUNDS, Invocation(argv=("--d", str(n))))
    assert out.error is not None and out.error.message == f"bad {str(n)!r}"


ITEM = st.text(alphabet="abcxyz0123456789=_-", min_size=1, max_size=6)
KEY = st.from_regex(r"[A-Za-z_][A-Za-z0-9_]{0,5}", fullmatch=True)
VAL = st.text(alphabet="abc012=-_./", max_size=6)


def kv_feature(sep=","):
    params = [{"name": "pair", "decls": ["--pair"], "multiple": True, "envvar": "PAIRS"}]
    ops = [
        {"id": "r_cli", "op": "read_source", "param": "pair", "source": "cli"},
        {"id": "r_env", "op": "read_source", "param": "pair", "source": "env"},
        {"id": "r_def", "op": "read_source", "param": "pair", "source": "default"},
        {"id": "rp", "op": "resolve_precedence", "param": "pair", "order": ["cli", "env", "default"],
         "after": ["r_cli", "r_env", "r_def"]},
        {"id": "split", "op": "parse", "param": "pair", "after": ["rp"], "on_error": "m",
         "grammar": {"kind": "list_with_separator", "separator": sep, "sources": ["env"]}},
        {"id": "kv", "op": "parse", "param": "pair", "after": ["split"], "on_error": "m",
         "grammar": {"kind": "key_value"}},
        {"id": "m", "op": "format_error", "error_class": "bad_parameter", "template": "bad {v}",
         "fields": {"v": "raw.repr"}},
    ]
    return feature(params, ops)


@PROPS
@given(items=st.lists(ITEM, min_size=1, max_size=5))
def test_list_with_separator_round_trips(items):
    only_split = feature([{"name": "x", "decls": ["--x"], "multiple": True, "envvar": "X"}], [
        {"id": "r_env", "op": "read_source", "param": "x", "source": "env"},
        {"id": "r_def", "op": "read_source", "param": "x", "source": "default"},
        {"id": "rp", "op": "resolve_precedence", "param": "x", "order": ["env", "default"], "after": ["r_env", "r_def"]},
        {"id": "split", "op": "parse", "param": "x", "after": ["rp"], "on_error": "m",
         "grammar": {"kind": "list_with_separator", "separator": ";", "sources": ["env"]}},
        {"id": "m", "op": "format_error", "error_class": "bad_parameter", "template": "bad"},
    ])
    out = run(only_split, Invocation(env={"X": ";".join(items)}))
    assert out.ok and out.values["x"] == tuple(items)


@PROPS
@given(pairs=st.lists(st.tuples(KEY, VAL), min_size=1, max_size=4))
def test_key_value_round_trips_from_cli_and_env(pairs):
    f = kv_feature()
    texts = [f"{k}={v}" for k, v in pairs]
    argv = tuple(itertools.chain.from_iterable(("--pair", t) for t in texts))
    out = run(f, Invocation(argv=argv))
    assert out.ok and out.values["pair"] == tuple(pairs)
    if all("," not in t for t in texts):
        env_out = run(f, Invocation(env={"PAIRS": ",".join(texts)}))
        assert env_out.ok and env_out.values["pair"] == tuple(pairs) and env_out.sources["pair"] == "env"


# --- determinism -------------------------------------------------------------------------------------


@PROPS
@given(tokens=conflict_tokens, ej=flag_env, ey=flag_env,
       dur=st.text(alphabet="0123456789dhms H.-", max_size=8))
def test_interpreter_is_deterministic(tokens, ej, ey, dur):
    env = {k: v for k, v in (("APP_JSON", ej), ("APP_YAML", ey)) if v is not None}
    inv = Invocation(argv=tuple(_argv(tokens)), env=env)
    assert run(CONFLICTS, inv) == run(CONFLICTS, inv) == Interpreter(CONFLICTS).run(inv)
    dinv = Invocation(argv=("--timeout", dur))
    assert run(DURATION, dinv) == run(DURATION, dinv)
