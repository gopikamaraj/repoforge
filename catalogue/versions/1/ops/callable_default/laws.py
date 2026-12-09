"""Hypothesis laws of ``callable_default`` (run by tests/research/test_extensions.py).

1. called: with no other source the value is ``returns_ctx`` iff the rule passes the context, else ``returns``;
2. precedence: a command-line value or a default override always wins over the callable;
3. help: a shown default renders ``(dynamic)`` for functions, and ``__str__`` for objects iff ``help_object: str``;
4. mutants: every mutation operator changes an observation (a value or a help record) of its fixture.
"""

from __future__ import annotations

from typing import Any

from hypothesis import strategies as st

from repoforge.ir.models import Feature


def fixture(**args: Any) -> Feature:
    return Feature.model_validate({
        "id": "law-callable-default", "kind": "feature", "title": "law", "summary": "law",
        "repo": {"adapter": "law", "commit": "0" * 40},
        "command": {"name": "cli", "params": [{"name": "name", "decls": ["--name"],
                                               "attrs": {"show_default": True, "help": "Name."}}]},
        "ops": [{"id": "n_cli", "op": "read_source", "param": "name", "source": "cli"},
                {"id": "n_def", "op": "read_source", "param": "name", "source": "default"},
                {"id": "n_call", "op": "extension", "ext": "callable_default", "param": "name", "args": args},
                {"id": "h_def", "op": "help_fragment", "slot": "extra", "key": "default",
                 "template": "default: {value}"}]})


values = st.text(alphabet="abcdefghij", min_size=1, max_size=8)
arg_sets = st.fixed_dictionaries({
    "form": st.sampled_from(["function", "object"]),
    "params": st.sampled_from([0, 1, 2]),
    "returns": values,
    "returns_ctx": values,
    "text": values,
    "help_object": st.sampled_from([None, "dynamic", "str"]),
    "pass_ctx": st.sampled_from([None, "never", "one-param", "one-param-functions", "any-param"]),
})
