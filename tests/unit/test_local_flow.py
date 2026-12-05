"""Step 3b local flow: the no-paid-backend guard, case rendering and checks, spec checks, the step loop,
the mutator, and the contract extension."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from repoforge.drafting.local_flow.models import CaseItem, Expect, Idea, RulesDraft
from repoforge.drafting.local_flow.render import Case, case_problems, render_module
from repoforge.drafting.settings import DraftingConfigError, DraftingSettings
from repoforge.generation import checks

ROOT = Path(__file__).resolve().parents[2]


# --- the local flow never runs a paid or remote backend ---------------------------------------

@pytest.mark.parametrize("chain, role", [("ollama,gemini", None), ("gemini", None), ("anthropic", None),
                                         ("claude-cli", None), ("ollama", "claude-cli"), ("ollama", "gemini")])
def test_local_flow_refuses_every_backend_but_ollama_and_replay(chain: str, role: str | None) -> None:
    from repoforge.drafting.local_flow.run import require_local

    s = DraftingSettings(_env_file=None, repoforge_drafter=chain, repoforge_drafter_implement=role)
    with pytest.raises(DraftingConfigError, match="only runs on local backends"):
        require_local(s)


def test_local_flow_accepts_ollama_and_replay() -> None:
    from repoforge.drafting.local_flow.run import require_local

    require_local(DraftingSettings(_env_file=None, repoforge_drafter="ollama"))
    require_local(DraftingSettings(_env_file=None, repoforge_drafter="replay"))


def test_cli_local_flow_stops_before_building_any_backend(tmp_path: Path) -> None:
    """End to end through the CLI: with gemini in the chain the command fails before any call."""
    env = tmp_path / ".env"
    env.write_text("REPOFORGE_DRAFTER=ollama,gemini\nGEMINI_API_KEY=not-a-real-key\n", encoding="utf-8")
    # Run the CLI with the interpreter running the tests, so no `.venv/` folder or console script is needed.
    out = subprocess.run([sys.executable, "-c", "from repoforge.cli import app; app()",
                          "factory", "generate", "--flow", "local",
                          "--adapter", "click", "--clone", "workspace/click", "--env-file", str(env),
                          "--drafts", str(tmp_path / "drafts")], capture_output=True, text=True, cwd=ROOT, timeout=300)
    assert out.returncode != 0
    assert "only runs on local backends" in (out.stdout + out.stderr)
    assert not (tmp_path / "drafts").exists()  # no run directory: nothing was drafted


# --- rendering and static case checks -----------------------------------------------------------

class _Adapter:
    module, source_root = "pkg", "src"
    local_test_header = "import re\n\nimport pytest\n\nimport {module}\n"
    local_cli_invoke = "Runner().invoke(cli, {args}, input={input})"
    test_import_roots = ("pytest", "pkg")


PIN = {"pkg": {"Thing", "echo", "shell", "BadThing"}, "pkg.shell": {"complete"}, "pkg.core": {"Thing", "echo", "BadThing"}}
IMP = {k: sorted(v) for k, v in PIN.items()}


def _case(cid: str = "R1-normal-1", **kw: object) -> Case:
    base: dict[str, object] = {"kind": "normal", "type": "call", "setup": "", "expr": "pkg.echo('a')",
                               "expect": Expect(value="'a'")}
    base.update(kw)
    return Case(cid, "R1", "normal", "public", CaseItem(**base))  # type: ignore[arg-type]


def test_cases_render_to_tagged_tests_with_actual_values_in_messages() -> None:
    src = render_module([_case(), _case("R1-invalid-1", kind="invalid", expr="pkg.echo(None)",
                                        expect=Expect(raises="BadThing", match="no text"))],
                        _Adapter(), "pkg", IMP, set())
    compile(src, "t.py", "exec")
    assert 'f"expected {expected!r}, got {actual!r}"' in src and "pytest.raises(pkg.BadThing)" in src
    assert checks.rule_tags_of(src) == {"test_r1_normal_1": [("R1", "normal")],
                                        "test_r1_invalid_1": [("R1", "normal")]}


def test_case_checks_catch_unknown_names_undefined_names_and_bad_literals() -> None:
    def p(c: Case, new: list[str] | None = None) -> str:
        return " | ".join(case_problems(c, _Adapter(), "pkg", IMP, new or [], PIN, _Adapter.test_import_roots))

    assert p(_case()) == ""
    assert "pkg.complete does not exist" in p(_case(expr="pkg.complete()"))
    assert "undefined names ['x']" in p(_case(expr="pkg.echo(x)"))
    assert "Python literal" in p(_case(expect=Expect(value="[1, x]")))
    assert Expect(value="some text").value == "'some text'"  # a bare string gets its quotes
    assert Expect(value="(1, 2)").value == "(1, 2)" and Expect(value="None").value == "None"
    assert Expect(value="\n").value == repr("\n")  # the newline character itself
    assert "exactly one of" in p(_case(expect=Expect()))
    assert "needs expect.match" in p(_case(expect=Expect(raises="BadThing")))  # the package's own error
    assert p(_case(expect=Expect(raises="ValueError"))) == ""  # a builtin's message is Python's, not the task's
    assert p(_case(expr="pkg.shout('a')"), ["pkg.shout"]) == ""  # the task's own new name is fine


# --- spec checks --------------------------------------------------------------------------------

def test_rules_need_concrete_literals_and_no_vague_words() -> None:
    from repoforge.drafting.local_flow.spec import rule_literals, rules_problems

    brief = {"cell": {"rule_count": 1, "rule_kind": "parsing"}}
    ok = RulesDraft.model_validate({"rules": [{"id": "R1", "kind": "parsing", "given": "a parser",
                                               "when": "parsing '1h'", "then": "it returns `3600`"}]})
    vague = RulesDraft.model_validate({"rules": [{"id": "R1", "kind": "parsing", "given": "a parser",
                                                  "when": "parsing junk", "then": "it handles it appropriately"}]})
    assert rules_problems(ok, brief) == []
    text = " | ".join(rules_problems(vague, brief))
    assert "vague word 'appropriately'" in text and "concrete literal" in text
    assert "3600" in rule_literals("then it returns `3600`")


def test_ideas_must_match_the_brief_and_use_listed_anchors(tmp_path: Path) -> None:
    from repoforge.drafting.local_flow.grounding import Anchor, ContextPack
    from repoforge.drafting.local_flow.ideation import idea_problems

    pack = ContextPack("core", "pkg", "", "", IMP, [Anchor("src/pkg/core.py::echo", "src/pkg/core.py", "echo", 3,
                                                           "def echo(t):\n    return t", True)], None, None)
    study = {"module": "pkg", "exports": {"Thing": "core", "echo": "core", "BadThing": "core"},
             "api": {"pkg.core": {"path": "src/pkg/core.py", "classes": {"Thing": {}, "BadThing": {}},
                                  "functions": {"echo": {}}, "attributes": []},
                     "pkg.shell": {"path": "src/pkg/shell.py", "classes": {}, "functions": {"complete": {}},
                                   "attributes": []}},
             "index": {"exports": ["Thing", "echo"], "classes": {}, "functions": {"echo": {"module": "pkg.core",
                                                                                         "params": ["t"]}},
                       "attributes": []}}
    brief = {"cell": {"task_type": "change", "area": "core", "rule_kind": "parsing",
                      "api_surface": "changed-behaviour", "rule_count": 1}}
    idea = Idea.model_validate({"name": "echo-strip", "title": "Strip text in pkg.echo", "behaviour": "echo strips",
                                "new_names": [], "changed_names": ["pkg.echo"], "anchors": ["src/pkg/core.py::nope"],
                                "rule_sketch": ["echo(' a ') returns 'a'"], "estimated_changed_lines": 5,
                                "tags": {**brief["cell"], "rule_kind": "boundary"}})
    text = " | ".join(idea_problems(idea, brief, pack, study, tmp_path, "origin/main", []))
    assert "rule_kind='boundary' (brief: 'parsing')" in text and "not anchor ids" in text


# --- the step loop ------------------------------------------------------------------------------

class _FakeDrafter:
    """Answers with queued JSON texts; records like the real drafter."""

    def __init__(self, answers: list[str]) -> None:
        self.answers, self.calls, self.requests = list(answers), [], []

    def call(self, attempt_id: str, req: object) -> object:
        from repoforge.drafting.base import DraftingError, OutputInvalid, parse_output

        self.requests.append(req)
        text = self.answers.pop(0)
        self.calls.append({"role": req.role, "status": "ok"})  # type: ignore[attr-defined]
        try:
            parsed = parse_output(req, text)  # type: ignore[arg-type]
        except OutputInvalid as exc:
            raise DraftingError("Every backend in the chain failed for this call",
                                failures=[f"ollama try 1: output failed schema validation: {exc}"]) from None
        return type("R", (), {"parsed": parsed})()


def test_step_loop_retries_with_the_exact_error_then_passes(tmp_path: Path) -> None:
    from repoforge.drafting.local_flow.models import SetupFix
    from repoforge.drafting.local_flow.step import StepRunner

    d = _FakeDrafter(['{"setup": 1}', '{"setup": "x = 1"}', '{"setup": "y = 2"}'])
    runner = StepRunner(d, "a01", tmp_path / "steps.jsonl")  # type: ignore[arg-type]
    r = runner.run("E1-setup", {"case": {"id": "c"}, "failure": "boom"}, SetupFix,
                   lambda f: [] if f.setup.startswith("y") else ["setup must start with y"])
    assert r.ok and r.value.setup == "y = 2" and r.calls == 3
    temps = [q.temperature for q in d.requests]
    assert temps == [0.0, 0.4, 0.4]
    assert "<error>" in d.requests[1].prompt and "schema validation" in d.requests[1].prompt
    assert "setup must start with y" in d.requests[2].prompt
    log = [json.loads(x) for x in (tmp_path / "steps.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [e["ok"] for e in log] == [False, False, True] and all(e["think"] is False for e in log)


def test_step_allowlist_is_enforced() -> None:
    from repoforge.drafting.local_flow.step import render_fields

    with pytest.raises(ValueError, match="may not see"):
        render_fields("D-reference", {"hidden_cases": []})  # the implementer never sees hidden cases


# --- F2 mutator and the contract extension ---------------------------------------------------------

def test_mutants_only_touch_added_lines_and_compile() -> None:
    from repoforge.drafting.local_flow.wrong import mutant_candidates, select_mutants

    src = "def f(x):\n    return x\n\n\ndef g(x):\n    if x > 1:\n        return True\n    return False\n"
    ms = select_mutants(mutant_candidates("m.py", src, {5, 6, 7, 8}))
    assert ms and all(m.line >= 5 for m in ms)
    kinds = {m.kind for m in ms}
    assert {"boundary", "condition", "boolean"} <= kinds
    for m in ms:
        compile(m.source, "m.py", "exec")


def test_contract_with_the_local_flow_extension_loads_and_hashes_its_data(tmp_path: Path) -> None:
    from repoforge.contracts.loader import load_contract

    src = ROOT / "contracts" / "click" / "duration"
    d = tmp_path / "c"
    import shutil

    shutil.copytree(src, d)
    (d / "local_flow.json").write_text('{"format": "repoforge-local-flow/1"}\n', encoding="utf-8", newline="\n")
    toml = (d / "contract.toml").read_text(encoding="utf-8")
    (d / "contract.toml").write_text(toml + '\n[extensions.local_flow]\nformat = "repoforge-local-flow/1"\n'
                                     'data = "local_flow.json"\n', encoding="utf-8", newline="\n")
    loaded = load_contract(d)
    assert "local_flow.json" in loaded.files
    plain = load_contract(src)
    assert plain.contract.extensions is None


# --- D: a candidate that keeps failing the same public case stops early and reports it -------------

def test_reference_stalls_on_an_unchanging_public_failure_and_reports_the_case(tmp_path: Path) -> None:
    from repoforge.drafting.local_flow import reference as refmod
    from repoforge.drafting.local_flow.models import CodeDraft

    (tmp_path / "src" / "pkg").mkdir(parents=True)
    (tmp_path / "src" / "pkg" / "core.py").write_text("def echo(t):\n    return t\n", encoding="utf-8")
    edit = {"edits": [{"path": "src/pkg/core.py", "op": "replace_symbol", "symbol": "echo",
                       "new": "def echo(t):\n    return t.strip()\n"}]}

    class Runner:
        calls = 0

        def call(self, step: str, fields: dict, output: type, **kw: object) -> tuple:
            Runner.calls += 1
            return CodeDraft.model_validate(edit), None, {"step": step}

        def _log(self, entry: dict) -> None:
            pass

    class Run:
        applied, collection_errors, output_tail = True, [], ""
        tests = {"test_r1_normal_1": ("FAILED", "AssertionError", "expected None, got 'a'")}

    class Checker:
        def run(self, *a: object) -> Run:
            return Run()

    res = refmod.draft_reference(runner=Runner(), fields={}, base=tmp_path, editable=("src/pkg/core.py",),
                                 export_names=[], public=[_case()], checker=Checker(), adapter=_Adapter(), pkg="pkg",
                                 importable=IMP, new_idents=set(), pin_names=PIN, label="t", best_of=2)
    assert not res.ok and set(res.stuck) == {"R1-normal-1"} and res.stuck["R1-normal-1"]["candidates"] == 2
    assert Runner.calls == 2 * (refmod.STALL_ROUNDS + 1)  # stopped early, not after every repair round


def test_infrastructure_errors_are_resent_without_spending_a_try(tmp_path: Path) -> None:
    from repoforge.drafting.base import DraftingError
    from repoforge.drafting.local_flow.models import SetupFix
    from repoforge.drafting.local_flow.step import StepRunner

    class Flaky(_FakeDrafter):
        def call(self, attempt_id: str, req: object) -> object:
            if len(self.requests) < 2:
                self.requests.append(req)
                self.calls.append({"role": "E1-setup", "status": "infra_error"})
                raise DraftingError("x", failures=["ollama try 1: infrastructure: HTTP 524 (Cloudflare tunnel error)"])
            return super().call(attempt_id, req)

    waits: list[float] = []
    d = Flaky(['{"setup": "y = 2"}'])
    runner = StepRunner(d, "a01", tmp_path / "steps.jsonl", sleep=waits.append)  # type: ignore[arg-type]
    r = runner.run("E1-setup", {"case": {"id": "c"}, "failure": "boom"}, SetupFix, lambda f: [])
    assert r.ok and r.calls == 1 and waits == [30, 90]
    log = [json.loads(x) for x in (tmp_path / "steps.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [bool(e.get("infra_retry")) for e in log] == [True, True, False]


def test_case_fixes_from_the_dev_runs() -> None:
    def p(c: Case, new: list[str] | None = None) -> str:
        return " | ".join(case_problems(c, _Adapter(), "pkg", IMP, new or [], PIN, _Adapter.test_import_roots))

    # "value": null in a call case is the expression returning None
    item = CaseItem.model_validate({"kind": "guard", "type": "call", "expr": "pkg.echo('a')", "expect": {"value": None}})
    assert item.expect.value == "None"
    # ...which pins nothing for a guard
    assert "pins nothing" in p(Case("G-guard-1", "*", "guard", "hidden", item))
    # TypeError is what the pin raises for an unknown parameter: a new-name task needs the new message
    te = Expect(raises="TypeError")
    assert "also what the current code raises" in p(_case(expect=te), ["pkg.echo(strip=)"])
    assert "also what the current code raises" in p(
        _case(expect=Expect(raises="TypeError", match="unexpected keyword argument")), ["pkg.echo(strip=)"])
    assert p(_case(expect=Expect(raises="TypeError", match="strip must be a bool")), ["pkg.echo(strip=)"]) == ""
    assert "plain data" in p(_case(expect=Expect(value="[pkg.Thing(1)]")))


def test_a_new_function_written_with_parameters_is_the_function() -> None:
    from repoforge.drafting.local_flow.ideation import normalise_idea

    study = {"module": "pkg", "exports": {"echo": "core"},
             "api": {"pkg.core": {"path": "src/pkg/core.py", "classes": {}, "functions": {"echo": {}},
                                  "attributes": []}},
             "index": {"exports": ["echo"], "classes": {}, "functions": {"echo": {"module": "pkg.core"}},
                       "attributes": []}}
    idea = Idea.model_validate({"name": "new-fn", "title": "Add pkg.core.shout helper", "behaviour": "shouts text",
                                "new_names": ["pkg.core.shout(text=, times=)", "pkg.core.echo(strip=)"],
                                "changed_names": [], "anchors": ["a"], "rule_sketch": ["x"],
                                "estimated_changed_lines": 5,
                                "tags": {"task_type": "feature", "area": "core", "rule_kind": "parsing",
                                         "api_surface": "new-function", "rule_count": 1}})
    fixed = normalise_idea(idea, study)
    assert idea.new_names == ["pkg.core.shout", "pkg.core.echo(strip=)"] and len(fixed) == 1


def test_a_new_parameter_counts_as_done_upstream_only_where_its_owner_changes() -> None:
    from repoforge.generation.novelty import _owned_hit

    elsewhere = "@@ -1,3 +1,3 @@ def open_file(\n-    file = x\n+    file = y\n"
    owned = "@@ -10,3 +10,4 @@ def confirm(\n     text,\n+    file=None,\n"
    named = "@@ -1 +1 @@\n+confirm(text, file=out)\n"
    assert not _owned_hit(elsewhere, "file", "confirm")
    assert _owned_hit(owned, "file", "confirm") and _owned_hit(named, "file", "confirm")


def test_text_without_a_letter_is_not_quoted_and_arbitration_takes_the_majority(tmp_path: Path) -> None:
    from repoforge.drafting.local_flow.flow import LocalFlow
    from repoforge.drafting.local_flow.step import StepRunner

    assert Expect(value="\uff0c1").value == "\uff0c1"  # stays invalid: C3 sends it back to the model
    answers = ['{"verdict": "implementation_wrong", "reason": "per the rule"}',
               '{"verdict": "case_contradicts_rule", "reason": "per the rule", "corrected_expect": {"value": "1"}}',
               '{"verdict": "case_contradicts_rule", "reason": "per the rule", "corrected_expect": {"value": "1"}}']
    runner = StepRunner(_FakeDrafter(answers), "a01", tmp_path / "steps.jsonl")  # type: ignore[arg-type]
    arb = LocalFlow._arbitrate(None, runner, _case(), "R1: then it returns `1`", "got 1")  # type: ignore[arg-type]
    assert arb is not None and arb.verdict == "case_contradicts_rule" and arb.corrected_expect.value == "1"


def test_patch_imports_accept_existing_indented_imports_and_private_modules(tmp_path: Path) -> None:
    from repoforge.drafting.local_flow.reference import patch_import_problems
    from repoforge.generation.edits import Tree

    (tmp_path / "src" / "pkg").mkdir(parents=True)
    (tmp_path / "src" / "pkg" / "_win.py").write_text("def stream():\n    return 1\n", encoding="utf-8")
    old = "def f():\n    from ._win import stream\n    return stream()\n"
    (tmp_path / "src" / "pkg" / "core.py").write_text(old, encoding="utf-8")
    t = Tree(tmp_path, {"src/pkg/core.py": old.replace("return stream()", "return stream() + 1")
                        + "\n\ndef g():\n    from ._win import stream, nope\n    return stream()\n"})
    p = patch_import_problems(t, "pkg", "src", {"pkg": {"echo"}, "pkg.core": {"f"}})
    assert p == ["src/pkg/core.py: 'from ._win import stream, nope': pkg._win.nope does not exist at the pin or in the patch"]


def test_a_syntax_warning_is_a_case_problem() -> None:
    probs = case_problems(_case(expr="(lambda: pkg.echo('a'))[1] or 'x'"), _Adapter(), "pkg", IMP, [], PIN,
                          _Adapter.test_import_roots)
    assert probs and "not subscriptable" in probs[0]  # pytest's filterwarnings=error would fail collection


def test_submodules_used_by_cases_are_imported() -> None:
    src = render_module([_case(expr="pkg.shell.complete('a')")], _Adapter(), "pkg", IMP | {"pkg.shell": ["complete"]}, set())
    assert "\nimport pkg.shell\n" in src
    compile(src, "t.py", "exec")
    assert "import pkg.core" not in render_module([_case()], _Adapter(), "pkg", IMP, set())
