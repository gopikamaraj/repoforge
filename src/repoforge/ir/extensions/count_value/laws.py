"""Hypothesis laws of ``count_value`` (run by tests/research/test_extensions.py).

1. occurrences: ``n`` occurrences on the command line give the value ``n`` (0 gives the declared default, else 0);
2. domain: an int or a digit text from the default map gives that int, below any command-line occurrence;
3. range item: present iff the rule shows it, and always before ``required``;
4. mutants: every mutation operator changes at least one help record of a fixture that sets the keyword.
"""

from __future__ import annotations

from typing import Any

from hypothesis import strategies as st

from repoforge.ir.models import Feature


def fixture(range_help: str = "hidden", keyword: str | None = None, required: bool = False,
            with_keyword: bool = True) -> Feature:
    params = [{"name": "verbose", "decls": ["-v", "--verbose"], "count": True, "attrs": {"help": "Verbosity."}}]
    if required:
        params[0]["attrs"]["required"] = True
    if keyword and with_keyword:
        params[0]["api_args"] = {keyword: True}
        # a second count option without the keyword: what an always-shown range would change
        params.append({"name": "quiet", "decls": ["-q", "--quiet"], "count": True, "attrs": {"help": "Quiet."}})
    ops: list[dict[str, Any]] = [
        {"id": "v_cli", "op": "read_source", "param": "verbose", "source": "cli"},
        {"id": "v_cfg", "op": "read_source", "param": "verbose", "source": "config"},
        {"id": "v_def", "op": "read_source", "param": "verbose", "source": "default"},
        {"id": "v_count", "op": "extension", "ext": "count_value", "param": "verbose",
         "args": {"range_help": range_help, **({"keyword": keyword} if keyword else {})}},
        *([{"id": "q_count", "op": "extension", "ext": "count_value", "param": "quiet",
            "args": {"range_help": range_help, "keyword": keyword}}] if keyword and with_keyword else []),
        {"id": "h_names", "op": "help_fragment", "slot": "names"},
        {"id": "h_help", "op": "help_fragment", "slot": "help"},
        {"id": "h_req", "op": "help_fragment", "slot": "extra", "key": "required"},
    ]
    api = [{"kind": "new_parameter", "owner": "Option", "name": keyword, "signature": f"{keyword}: bool = False",
            "value_type": "bool"}] if keyword and with_keyword else []
    return Feature.model_validate({
        "id": "law-count-value", "kind": "feature", "title": "law", "summary": "law",
        "repo": {"adapter": "law", "commit": "0" * 40}, "api": api,
        "command": {"name": "cli", "params": params}, "ops": ops})


occurrences = st.integers(min_value=0, max_value=12)
mapped = st.one_of(st.integers(min_value=0, max_value=10 ** 6),
                   st.integers(min_value=0, max_value=10 ** 6).map(str))
