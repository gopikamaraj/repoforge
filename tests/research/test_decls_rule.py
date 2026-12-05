"""Phase 3 Stage 6: laws of declare_check's decls_rule (checks over the option strings themselves)."""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from repoforge.ir.interpreter import declare
from repoforge.ir.models import Feature


def feature(rule: str) -> Feature:
    return Feature.model_validate({
        "id": "law-decls", "kind": "feature", "title": "law", "summary": "law",
        "repo": {"adapter": "click", "commit": "0" * 40},
        "command": {"name": "cli", "params": [{"name": "x", "decls": ["--x"]}]},
        "ops": [{"id": "chk", "op": "declare_check", "decls_rule": rule, "error_class": "ValueError",
                 "template": "{name}|{decl_repr}"}]})


names = st.from_regex(r"[a-z][a-z0-9]{0,6}", fullmatch=True)


@settings(max_examples=80, deadline=None)
@given(name=names, dashed=st.booleans(), extra=st.booleans())
def test_bare_name_iff_no_string_is_an_option(name: str, dashed: bool, extra: bool) -> None:
    decls = (f"--{name}" if dashed else name,) + ((f"--{name}x",) if extra else ())
    out = declare(feature("bare-name"), decls, {})
    assert (out.error_class is not None) == (not dashed and not extra)


@settings(max_examples=80, deadline=None)
@given(a=names, b=names)
def test_same_flag_iff_both_halves_are_equal(a: str, b: str) -> None:
    out = declare(feature("same-flag"), (f"--{a}/--{b}",), {})
    assert (out.error_class is not None) == (a == b)
    if a == b:
        assert out.message == f"--{a}/--{b}|'--{a}/--{b}'"


def test_a_check_needs_a_test() -> None:
    with pytest.raises(ValueError, match="needs attribute tests"):
        Feature.model_validate({**feature("bare-name").model_dump(mode="json"),
                                "ops": [{"id": "c", "op": "declare_check", "template": "t"}]})
