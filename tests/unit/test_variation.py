"""Variation measurement helpers (no git, no Docker)."""

from __future__ import annotations

from repoforge.packaging.variation import _changed_lines, _enclosing, _function_spans, _test_api, jaccard

DIFF = """diff --git a/pkg/core.py b/pkg/core.py
index 1111111..2222222 100644
--- a/pkg/core.py
+++ b/pkg/core.py
@@ -3,4 +3,6 @@ class A:
     def f(self):
-        return 1
+        return 2
+
+    x = 1
     def g(self):
"""

SOURCE = """import os


class A:
    def f(self):
        return 2

    x = 1
    def g(self):
        pass
"""


def test_changed_lines_skip_blank_lines_and_track_both_sides():
    assert _changed_lines(DIFF) == {"pkg/core.py": ({4}, {4, 6})}


def test_lines_map_to_innermost_def_or_class():
    spans = _function_spans(SOURCE)
    assert _enclosing(spans, 6) == "A.f"
    assert _enclosing(spans, 8) == "A"
    assert _enclosing(spans, 1) == "<module>"


def test_test_api_resolves_module_attributes_aliases_and_defined_methods():
    tests = (
        "import click\n"
        "from click.core import ParameterSource\n"
        "from click.testing import CliRunner\n"
        "def test():\n"
        "    ctx = click.Context(click.Command('x'))\n"
        "    ctx.get_parameter_source('a') is ParameterSource.DEFAULT\n"
        "    CliRunner().invoke(None)\n"
        "    [].append(1)\n"
    )
    api = _test_api(tests, "click", defined={"get_parameter_source", "invoke"})
    assert api == {"click.Context", "click.Command", "click.core.ParameterSource", "click.testing.CliRunner",
                   ".get_parameter_source()", ".invoke()"}


def test_jaccard():
    assert jaccard({"a", "b"}, {"b", "c"}) == 1 / 3
    assert jaccard(set(), set()) == 0.0
