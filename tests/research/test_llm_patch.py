"""Phase 3 Stage 1: the code rung's deterministic parts (no model needed)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pytest

from repoforge.synth.llm_patch import (
    OUTPUT_TOKENS, ApplyError, Edit, ParseError, apply_edits, first_failure, leak_check, parse_edits, run_rung,
    select_context,
)

BLOCK = """FILE: pkg/m.py
<<<<<<< SEARCH
def f():
    return 1
=======
def f():
    return 2
>>>>>>> REPLACE
"""


# --- parser ------------------------------------------------------------------------------------------------------


def test_parse_one_block() -> None:
    assert parse_edits(BLOCK) == [Edit("pkg/m.py", "def f():\n    return 1", "def f():\n    return 2")]


def test_parse_several_blocks_and_a_fence() -> None:
    text = "```\n" + BLOCK + "\n" + BLOCK.replace("return 1", "return 3") + "```\n"
    assert [e.search.splitlines()[-1].strip() for e in parse_edits(text)] == ["return 1", "return 3"]


@pytest.mark.parametrize("text, why", [
    ("Here you go:\n" + BLOCK, "outside"),
    (BLOCK + "\nThat should work.", "outside"),
    ("no blocks at all", "outside"),
    ("", "no edit block"),
    (BLOCK.replace("<<<<<<< SEARCH\ndef f():\n    return 1\n", "<<<<<<< SEARCH\n"), "empty SEARCH"),
])
def test_parse_rejects_malformed(text: str, why: str) -> None:
    with pytest.raises(ParseError, match=why):
        parse_edits(text)


def test_parse_rejects_files_outside_the_context() -> None:
    with pytest.raises(ParseError, match="not shown"):
        parse_edits(BLOCK, allowed={"pkg/other.py"})


def test_parse_accepts_an_empty_replace() -> None:
    text = "FILE: a.py\n<<<<<<< SEARCH\nx = 1\n=======\n>>>>>>> REPLACE\n"
    assert parse_edits(text) == [Edit("a.py", "x = 1", "")]


# --- applier -----------------------------------------------------------------------------------------------------


def test_apply_replaces_the_unique_match() -> None:
    files = {"pkg/m.py": "def f():\n    return 1\n"}
    assert apply_edits(files, parse_edits(BLOCK))["pkg/m.py"] == "def f():\n    return 2\n"
    assert files["pkg/m.py"] == "def f():\n    return 1\n"  # the input is not modified


def test_apply_rejects_a_missing_or_ambiguous_search() -> None:
    with pytest.raises(ApplyError, match="does not occur"):
        apply_edits({"pkg/m.py": "def g():\n    return 1\n"}, parse_edits(BLOCK))
    with pytest.raises(ApplyError, match="2 times"):
        apply_edits({"pkg/m.py": "def f():\n    return 1\ndef f():\n    return 1\n"}, parse_edits(BLOCK))
    with pytest.raises(ApplyError, match="unknown file"):
        apply_edits({"other.py": ""}, parse_edits(BLOCK))


def test_apply_runs_edits_in_order() -> None:
    edits = [Edit("a.py", "x = 1", "x = 2"), Edit("a.py", "x = 2", "x = 3")]
    assert apply_edits({"a.py": "x = 1\n"}, edits)["a.py"] == "x = 3\n"


# --- leak check --------------------------------------------------------------------------------------------------


def test_leak_check_finds_forbidden_lines_modulo_whitespace() -> None:
    prompt = "context\n    if   self.count and self.type.min == 0:\n        pass\n"
    hits = leak_check(prompt, ["if self.count and self.type.min == 0:", "return value", "x"])
    assert hits == ["if self.count and self.type.min == 0:"]  # short lines (< 16 chars) are not checked


def test_leak_check_clean_prompt() -> None:
    assert leak_check("nothing to see", ["count help doesn't show default range type"]) == []


# --- context selection -------------------------------------------------------------------------------------------

SOURCE = "\n".join(
    ["import os", "", "class A:"] + [line for i in range(30) for line in
                                    (f"    def m{i}(self):", *[f"        x{j} = {j}" for j in range(20)], "")]
    + ["def top():", "    return 1", ""])


def test_context_keeps_everything_under_budget() -> None:
    ctx = select_context({"a.py": SOURCE}, [("a.py", "A.m15")], budget_tokens=10 ** 6)
    assert ctx.dropped == [] and ctx.text == "### a.py\n" + SOURCE.rstrip("\n") + "\n"


def test_context_drops_whole_functions_furthest_from_the_anchor() -> None:
    ctx = select_context({"a.py": SOURCE}, [("a.py", "A.m15")], budget_tokens=900)
    assert ctx.tokens <= 900
    assert "a.py::A.m15" not in ctx.dropped and "def m15(self):" in ctx.text
    assert ctx.dropped[0] in ("a.py::A.m0", "a.py::top")  # the furthest go first
    kept = [i for i in range(30) if f"def m{i}(self):" in ctx.text]
    assert kept == list(range(min(kept), max(kept) + 1)) and 15 in kept  # a window around the anchor
    for i in range(30):  # never mid-function: a function is either whole or a one-line marker
        assert (f"def m{i}(self):" in ctx.text) != (f"# [omitted: A.m{i}, 21 lines]" in ctx.text)
    assert "import os" in ctx.text and "class A:" in ctx.text


def test_context_drops_files_without_anchors_first() -> None:
    ctx = select_context({"a.py": SOURCE, "b.py": SOURCE}, [("a.py", "A.m15")], budget_tokens=4000)
    assert all(d.startswith("b.py::") for d in ctx.dropped[:30])


def test_context_is_deterministic() -> None:
    a = select_context({"a.py": SOURCE}, [("a.py", "A.m3")], budget_tokens=700)
    b = select_context({"a.py": SOURCE}, [("a.py", "A.m3")], budget_tokens=700)
    assert (a.text, a.dropped) == (b.text, b.dropped)


# --- failure parsing ---------------------------------------------------------------------------------------------


def test_first_failure_reports_assertion_lines_not_source() -> None:
    out = ("____ test_x_c001 ____\n    def test_x_c001():\n>       assert f() == 2\nE       assert 1 == 2\n"
           "E        +  where 1 = f()\n=== short test summary info ===\nFAILED test_spec.py::test_x_c001 - assert 1 == 2\n")
    name, lines = first_failure(out)
    assert name == "test_x_c001" and lines == ["assert 1 == 2", "+  where 1 = f()"]


# --- the counterexample loop with a scripted model ---------------------------------------------------------------


@dataclass
class _Reply:
    text: str | None
    prompt_sha256: str = "x"
    calls: int = 1
    tokens_in: int = 10
    tokens_out: int = 5
    seconds: float = 0.1
    error: str | None = None


@dataclass
class ScriptedModel:
    answers: list[str]
    prompts: list[str] = field(default_factory=list)
    model: str = "scripted"

    def complete(self, system: str, prompt: str, **kw: object) -> _Reply:
        self.prompts.append(prompt)
        return _Reply(self.answers.pop(0))


class ToyHooks:
    def context(self, feature, files, checkout):
        return ["pkg/m.py"], [("pkg/m.py", "f")]

    def instruction(self, feature, cases):
        return "Make f() return 2."

    def spec_text(self, feature):
        return "f: 2"

    def tests(self, feature):
        return "from pkg.m import f\n\ndef test_f_c001():\n    assert f() == 2\n", None

    def counterexample(self, feature, handle, test, failure):
        return f"{test}: " + "; ".join(failure)


@pytest.fixture
def toy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    import repoforge.synth.cases as cases

    monkeypatch.setattr(cases, "derive_cases", lambda feature: [])
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "__init__.py").write_text("", encoding="utf-8")
    (tmp_path / "pkg" / "m.py").write_text("def f():\n    return 1\n", encoding="utf-8")
    return tmp_path


def test_loop_malformed_then_wrong_then_right(toy: Path) -> None:
    pristine = {"pkg/m.py": "def f():\n    return 1\n"}
    model = ScriptedModel(["Sure! I would change f.", BLOCK.replace("return 2", "return 3"),
                           BLOCK.replace("return 1", "return 3")])
    r = run_rung(None, ToyHooks(), model, pristine, toy, toy, lambda rel: rel, stage="t", attempt="toy")
    assert r.accepted and r.rounds == 3 and r.files == {"pkg/m.py": "def f():\n    return 2\n"}
    assert [x["outcome"] for x in r.log] == ["malformed", "tests failed", "accepted"]
    assert "rejected (malformed)" in model.prompts[1]
    assert "test_f_c001: assert 3 == 2" in model.prompts[2]  # only the first failing case goes back
    assert "def test_f_c001" not in model.prompts[2]  # never test source


def test_loop_stops_after_max_rounds(toy: Path) -> None:
    pristine = {"pkg/m.py": "def f():\n    return 1\n"}
    model = ScriptedModel([BLOCK.replace("return 2", "return 3")] * 2)
    r = run_rung(None, ToyHooks(), model, pristine, toy, toy, lambda rel: rel, stage="t", attempt="toy", max_rounds=2)
    assert not r.accepted and r.rounds == 2 and "no accepted patch" in r.stopped


def test_loop_rejects_an_edit_that_breaks_the_syntax(toy: Path) -> None:
    # P3-D19: the broken file is not kept; the next round sees the unchanged source and the parse error
    pristine = {"pkg/m.py": "def f():\n    return 1\n"}
    model = ScriptedModel([BLOCK.replace("    return 2", "    return 2 -> int"), BLOCK])
    r = run_rung(None, ToyHooks(), model, pristine, toy, toy, lambda rel: rel, stage="t", attempt="toy")
    assert r.accepted and [x["outcome"] for x in r.log] == ["does not parse", "accepted"]
    assert "rejected (does not parse)" in model.prompts[1] and "pkg/m.py does not parse: line 2" in model.prompts[1]
    assert "    return 1" in model.prompts[1]  # the unchanged source


def test_loop_says_when_an_answer_was_cut_at_the_cap(toy: Path) -> None:
    # P3-D20: an answer that stopped at the output cap is named as such in the next round
    pristine = {"pkg/m.py": "def f():\n    return 1\n"}

    class Capped(ScriptedModel):
        def complete(self, system: str, prompt: str, **kw: object) -> _Reply:
            self.prompts.append(prompt)
            text = self.answers.pop(0)
            return _Reply(text, tokens_out=OUTPUT_TOKENS if text.endswith("=======\n") else 5)

    model = Capped(["FILE: pkg/m.py\n<<<<<<< SEARCH\ndef f():\n=======\n", BLOCK])
    r = run_rung(None, ToyHooks(), model, pristine, toy, toy, lambda rel: rel, stage="t", attempt="toy")
    assert r.accepted and r.log[0]["outcome"] == "malformed" and r.log[0]["cut_at_output_cap"]
    assert "cut off at the output limit" in model.prompts[1]


def test_loop_refuses_a_leaking_prompt(toy: Path) -> None:
    pristine = {"pkg/m.py": "def f():\n    return 1\n"}
    model = ScriptedModel([BLOCK])
    r = run_rung(None, ToyHooks(), model, pristine, toy, toy, lambda rel: rel, stage="t", attempt="toy",
                 forbidden=["def f():     return 1"])
    assert not r.accepted and r.rounds == 0 and model.prompts == [] and r.leak_checks[0]["hits"]


# --- format 2 (P3-D12): a FILE line applies to the blocks after it ------------------------------------------------


def test_one_file_line_covers_several_blocks() -> None:
    text = BLOCK + "<<<<<<< SEARCH\nx = 1\n=======\nx = 2\n>>>>>>> REPLACE\nFILE: b.py\n" + \
        "<<<<<<< SEARCH\ny = 1\n=======\n>>>>>>> REPLACE\n"
    assert [(e.path, e.search) for e in parse_edits(text)] == [
        ("pkg/m.py", "def f():\n    return 1"), ("pkg/m.py", "x = 1"), ("b.py", "y = 1")]


@pytest.mark.parametrize("text, why", [
    ("<<<<<<< SEARCH\nx\n=======\ny\n>>>>>>> REPLACE\n", "before any FILE"),
    ("FILE: a.py\n<<<<<<< SEARCH\nx\n=======\ny\n", "unterminated"),
    (BLOCK + "Wait, I see the issue.\n" + BLOCK, "outside"),
    ("FILE: a b.py\n" + BLOCK, "malformed FILE"),
])
def test_format_two_still_rejects(text: str, why: str) -> None:
    with pytest.raises(ParseError, match=why):
        parse_edits(text)
