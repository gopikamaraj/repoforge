"""Phase 3 Stage 6: laws of the nargs family (options taking N values, variadic arguments) in the interpreter."""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from repoforge.ir.interpreter import Interpreter, Invocation, Unsupported
from repoforge.ir.models import Feature, ParamSpec
from repoforge.ir.validation import problems
from repoforge.synth.cases import derive_cases

WORDS = st.lists(st.sampled_from(["a", "b", "c", "dd", "e1"]), min_size=0, max_size=5)


def feature(n: int = 2, *, variadic_env: bool = True, version: str | None = None, rules: dict | None = None,
            point_default: list | None = None) -> Feature:
    data = {
        "id": "law-nargs", "kind": "feature", "title": "law", "summary": "law",
        "repo": {"adapter": "click", "commit": "0" * 40},
        "command": {"name": "cli", "params": [
            {"name": "point", "decls": ["--point"], "nargs": n, "envvar": "PT",
             **({"default": point_default} if point_default is not None else {})},
            {"name": "files", "kind": "argument", "nargs": -1, **({"envvar": "FILES"} if variadic_env else {})}]},
        "ops": [{"id": f"{q}_{s}", "op": "read_source", "param": q, "source": s}
                for q in ("point", "files") for s in ("cli", "env", "config", "default")
                if q == "point" or variadic_env or s != "env"],
    }
    if version:
        data["target"] = {"repo": "click", "version": version}
    if rules:
        data["rules"] = rules
    return Feature.model_validate(data)


@settings(max_examples=60, deadline=None)
@given(n=st.integers(min_value=2, max_value=4), words=WORDS)
def test_an_option_takes_exactly_n_tokens(n: int, words: list[str]) -> None:
    f = feature(n)
    argv = ("--point", *words)
    if len(words) < n:
        with pytest.raises(Unsupported):  # the library's own usage error, outside the IR
            Interpreter(f).run(Invocation(argv=argv))
        return
    out = Interpreter(f).run(Invocation(argv=argv))
    assert out.values["point"] == tuple(words[:n])
    assert out.values["files"] == tuple(words[n:])  # the rest are the variadic argument's


@settings(max_examples=60, deadline=None)
@given(n=st.integers(min_value=2, max_value=4), words=WORDS.filter(bool))
def test_envvar_values_are_split_and_counted(n: int, words: list[str]) -> None:
    out = Interpreter(feature(n)).run(Invocation(env={"PT": " ".join(words)}))
    if len(words) == n:
        assert out.ok and out.values["point"] == tuple(words)
    else:
        k = len(words)
        assert out.error.message == (f"Takes {n} values but 1 was given." if k == 1 else
                                     f"Takes {n} values but {k} were given.")
        assert out.error.error_class == "bad_parameter" and out.error.exit_code == 2


def test_the_development_message_rule() -> None:
    out = Interpreter(feature(2, rules={"nargs_message": "argument"})).run(Invocation(env={"PT": "a"}))
    assert out.error.message == "Argument 'point' takes 2 values but 1 was given."
    assert out.error.error_class == "usage"


def test_unset_defaults() -> None:
    out = Interpreter(feature(2)).run(Invocation())
    assert out.values == {"point": None, "files": ()}
    with pytest.raises(Unsupported):  # era 7: nargs > 1 without a default raises
        Interpreter(feature(2, version="7.1.2")).run(Invocation())


@pytest.mark.parametrize("version, given_cli, env, want", [
    ("8.0.0", ("x",), "a b", ("a", "b")),      # replace-cli: the envvar wins even over the command line
    ("8.0.0", ("x",), None, ()),               # ... and the command-line values are lost without it
    ("8.0.1", ("x",), "a b", ("x",)),          # when-empty: the command line wins
    ("8.0.1", (), "a b", ("a", "b")),
    ("8.0.1", (), None, ()),
    ("7.1.2", (), "a b", ()),                  # never: the envvar is not read
])
def test_variadic_envvar_rule_by_era(version, given_cli, env, want) -> None:
    f = feature(2, version=version, point_default=["p", "q"])  # era 7 raises for nargs > 1 without a default
    out = Interpreter(f).run(Invocation(argv=given_cli, env={"FILES": env} if env else {}))
    assert out.values["files"] == want


def test_variadic_without_envvar_is_the_command_line() -> None:
    f = feature(2, variadic_env=False, version="8.0.0")
    assert Interpreter(f).run(Invocation(argv=("x", "y"))).values["files"] == ("x", "y")


def test_validation() -> None:
    bad = feature(2).model_dump(mode="json")
    bad["command"]["params"][1]["kind"] = "option"
    bad["command"]["params"][1]["decls"] = ["--files"]
    assert any("arguments only" in p for p in problems(Feature.model_validate(bad)))
    with pytest.raises(ValueError, match="unknown era rule"):
        feature(2, rules={"no_such_rule": 1})


def test_deriver_covers_the_count_boundaries() -> None:
    labels = {c.label for c in derive_cases(feature(3))}
    assert {"env-2-values", "env-3-values", "env-4-values", "config-2-values", "cli-n-values"} <= labels
    assert {"cli-and-env", "env-empty", "none"} <= labels


@pytest.mark.parametrize("kw, hint", [
    ({"nargs": -1}, "'[FILES]...'"),            # variadic: optional, repeated (click 8.5.1, checked at the pin)
    ({}, "'FILES'"),                            # required single value
    ({"default": "a"}, "'[FILES]'"),            # a default makes it optional
    ({"nargs": 2}, "'FILES...'"),               # a fixed count above 1
    ({"nargs": -1, "attrs": {"required": True}}, "'FILES...'"),
])
def test_argument_error_hint_is_its_usage_metavar(kw: dict, hint: str) -> None:
    # P3-D22: click 8 names an argument in "Invalid value for ..." by its usage metavar
    from repoforge.adapters.click_bindings.tests_render import _argument_hint
    assert _argument_hint(ParamSpec(name="files", kind="argument", **kw)) == hint
