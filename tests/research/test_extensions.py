"""Phase 2 Stage 7: the extension packages' laws (Hypothesis) and package completeness."""

from __future__ import annotations

import importlib
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from repoforge.ir import extensions
from repoforge.ir.help import HelpContext, help_record
from repoforge.ir.interpreter import Interpreter, Invocation
from repoforge.synth.mutants import equivalent, mutants

ROOT = Path(__file__).resolve().parents[2]


# --- every package is complete --------------------------------------------------------------------------------


@pytest.mark.parametrize("name", extensions.NAMES)
def test_package_has_every_part(name: str) -> None:
    pkg = ROOT / "src" / "repoforge" / "ir" / "extensions" / name
    for part in ("schema.py", "semantics.py", "deriver.py", "mutants.py", "laws.py", "PROPOSAL.md"):
        assert (pkg / part).is_file(), f"{name}: {part} missing"
    ext = extensions.get(name)
    assert ext.name == name and ext.provenance == "human-authored" and ext.status in ("provisional", "confirmed")
    assert len(ext.motivating_commit) == 40
    binding = importlib.import_module(f"repoforge.adapters.click_bindings.extensions.{name}")
    assert callable(binding.units)
    proposal = (pkg / "PROPOSAL.md").read_text(encoding="utf-8")
    for heading in ("## What it models", "## Motivating commit", "## Why the existing ops cannot express it"):
        assert heading in proposal


def test_core_modules_do_not_name_click() -> None:
    pkg = ROOT / "src" / "repoforge" / "ir" / "extensions"
    for py in pkg.rglob("*.py"):
        text = py.read_text(encoding="utf-8")
        assert "import click" not in text and "from click" not in text, py


# --- count_value -----------------------------------------------------------------------------------------------

from repoforge.ir.extensions.count_value import laws as count_laws  # noqa: E402


@settings(max_examples=60, deadline=None)
@given(n=count_laws.occurrences)
def test_count_occurrences(n: int) -> None:
    out = Interpreter(count_laws.fixture()).run(Invocation(argv=("-v",) * n))
    assert out.ok and out.values["verbose"] == n
    assert out.sources["verbose"] == ("cli" if n else "default")


@settings(max_examples=60, deadline=None)
@given(k=count_laws.mapped, cli=st.booleans())
def test_count_domain_from_the_default_map(k, cli: bool) -> None:
    out = Interpreter(count_laws.fixture()).run(Invocation(argv=("-v",) if cli else (), config={"verbose": k}))
    assert out.ok and out.values["verbose"] == (1 if cli else int(k))


@pytest.mark.parametrize("range_help", ["shown", "hidden"])
@pytest.mark.parametrize("keyword", [None, "show_count_range"])
@pytest.mark.parametrize("with_keyword", [True, False])
@pytest.mark.parametrize("required", [True, False])
def test_count_range_item(range_help: str, keyword, with_keyword: bool, required: bool) -> None:
    f = count_laws.fixture(range_help, keyword, required=required, with_keyword=with_keyword)
    right = help_record(f, "verbose", HelpContext())[1]
    want = range_help == "shown" or bool(keyword and with_keyword)
    assert ("x>=0" in right) == want
    if want and required:
        assert right.index("x>=0") < right.index("required")


def test_count_mutants_are_observable() -> None:
    f = count_laws.fixture("hidden", "show_count_range")
    ms = [m for m in mutants(f) if m.kind in ("flip-range-help", "drop-keyword-effect")]
    assert {m.kind for m in ms} == {"flip-range-help", "drop-keyword-effect"}
    for m in ms:
        assert not equivalent(f, m.feature)["equivalent"], m.id


# --- callable_default ------------------------------------------------------------------------------------------

from repoforge.ir.extensions.callable_default import laws as call_laws  # noqa: E402
from repoforge.ir.extensions.callable_default import semantics as call_sem  # noqa: E402


def _valid(args: dict) -> dict | None:
    try:
        extensions.get("callable_default").parse_args(args)
    except ValueError:
        return None
    return args


valid_args = call_laws.arg_sets.map(_valid).filter(lambda a: a is not None)


@settings(max_examples=80, deadline=None)
@given(args=valid_args)
def test_callable_is_called_with_the_context_iff_the_rule_says_so(args: dict) -> None:
    a = extensions.get("callable_default").parse_args(args)
    out = Interpreter(call_laws.fixture(**args)).run(Invocation())
    passes = {"one-param": a.params == 1, "one-param-functions": a.params == 1 and a.form == "function",
              "any-param": a.params >= 1}.get(a.pass_ctx or "never", False)
    assert out.values["name"] == (a.returns_ctx if passes else a.returns)
    assert out.sources["name"] == "default"


@settings(max_examples=40, deadline=None)
@given(args=valid_args, given_value=call_laws.values)
def test_cli_and_overrides_win_over_the_callable(args: dict, given_value: str) -> None:
    f = call_laws.fixture(**args)
    assert Interpreter(f).run(Invocation(argv=("--name", given_value))).values["name"] == given_value
    assert Interpreter(f).run(Invocation(defaults={"name": given_value})).values["name"] == given_value


@settings(max_examples=60, deadline=None)
@given(args=valid_args)
def test_callable_help_text(args: dict) -> None:
    a = extensions.get("callable_default").parse_args(args)
    right = help_record(call_laws.fixture(**args), "name", HelpContext())[1]
    want = a.text if a.form == "object" and (a.help_object or "str") == "str" else call_sem.DYNAMIC
    assert right == f"Name.  [default: {want}]"


@pytest.mark.parametrize("args", [
    {"form": "object", "returns": "a", "text": "obj", "help_object": "str"},
    {"form": "function", "params": 2, "returns": "a", "returns_ctx": "b", "pass_ctx": "one-param"},
    {"form": "object", "params": 1, "returns": "a", "returns_ctx": "b", "text": "t", "pass_ctx": "one-param"},
])
def test_callable_mutants_are_observable(args: dict) -> None:
    f = call_laws.fixture(**args)
    ms = [m for m in mutants(f) if m.kind in ("flip-help-object", "alter-pass-ctx")]
    assert ms
    observable = [m for m in ms if not equivalent(f, m.feature)["equivalent"]]
    assert observable, [m.id for m in ms]
