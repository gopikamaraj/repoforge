"""Step 3 generation: planner determinism, structured edits, draft checks, novelty, contract rendering."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from repoforge.contracts.loader import load_contract
from repoforge.contracts.models import RepoRef
from repoforge.generation import checks, novelty, planner
from repoforge.generation.edits import Edit, EditError, apply_edits, checkout, diff
from repoforge.generation.pipeline import contract_toml, render_instruction
from repoforge.generation.roles import HARNESS, ALLOWLIST, SpecDraft, implement_request, required_cases, suite_request

AREAS = {"types": ["src/pkg/types.py"], "core": ["src/pkg/core.py"], "help": ["src/pkg/help.py"]}
COVERED = [planner.contract_axes("feature", "types", ["parsing", "boundary"], "new-type")]


def test_same_seed_same_plan_and_different_seed_differs() -> None:
    a = planner.plan(6, seed=7, areas=AREAS, covered=COVERED, existing=[])
    b = planner.plan(6, seed=7, areas=AREAS, covered=COVERED, existing=[])
    assert a == b
    plans = {tuple(str(x["cell"]) for x in planner.plan(6, seed=s, areas=AREAS, covered=COVERED, existing=[]))
             for s in range(8)}
    assert len(plans) > 1


def test_planner_picks_least_covered_and_valid_cells() -> None:
    briefs = planner.plan(4, seed=1, areas=AREAS, covered=COVERED, existing=[])
    first = briefs[0]["cell"]
    assert first["area"] != "types" and first["rule_kind"] not in ("parsing", "boundary")
    assert first["api_surface"] != "new-type"
    for b in briefs:
        assert b["cell"]["api_surface"] in planner.SURFACES_FOR[b["cell"]["task_type"]]
    assert len({(b["cell"]["area"], b["cell"]["rule_kind"]) for b in briefs}) == 4  # planned briefs count as covered


def _spec(**kw: object) -> SpecDraft:
    base = dict(task_id="shout-mode", title="Add a shout option to echo", description="Upper-case echo output.",
                goal="Echo is useful. " * 5, api_sketch="`pkg.shout(text) -> str` returns the upper-cased text.",
                rules=[{"id": "R1", "kind": "output-format", "text": "shout('a') returns 'A' exactly, nothing else."}],
                new_public_names=["pkg.shout"], touch_points=["src/pkg/core.py"], guard_note="echo is unchanged.",
                difficulty="easy", expert_time_estimate_min=20, junior_time_estimate_min=60, keywords=["echo"])
    base.update(kw)
    return SpecDraft.model_validate(base)


STUDY = {"module": "pkg", "source_root": "src", "commit": "0" * 40,
         "api": {"pkg.core": {"path": "src/pkg/core.py"}},
         "index": {"exports": ["Thing", "echo"], "classes": {
             "Base": {"module": "pkg.core", "members": ["run"], "init_params": ["name"], "bases": []},
             "Thing": {"module": "pkg.core", "members": ["go"], "init_params": ["size"], "bases": ["Base"]}},
             "functions": {"echo": {"module": "pkg.core", "params": ["text", "err"]}}, "attributes": []}}


def test_spec_checks_tags_count_and_touch_points() -> None:
    brief = {"cell": {"task_type": "feature", "area": "core", "rule_kind": "parsing", "api_surface": "new-function",
                      "rule_count": 2}}
    problems = checks.check_spec(_spec(touch_points=["src/pkg/nope.py"]), brief, {"shout-mode"}, STUDY)
    text = " | ".join(problems)
    assert "exactly 2 rule(s)" in text and "kind 'parsing'" in text and "already used" in text
    assert "not a public source file" in text
    ok_brief = {"cell": {**brief["cell"], "rule_kind": "output-format", "rule_count": 1}}
    assert checks.check_spec(_spec(), ok_brief, set(), STUDY) == []


def test_novelty_names_follow_base_classes() -> None:
    problems, idents = novelty.check_names(
        ["pkg.Thing(name=)", "pkg.Thing(colour=)", "pkg.Thing.run", "pkg.echo", "pkg.Fresh", "other.X", "bad form"],
        STUDY)
    text = " | ".join(problems)
    assert "already has a parameter named 'name'" in text  # inherited from Base
    assert "Thing.run already exists" in text and "echo already exists" in text
    assert "must start with 'pkg.'" in text and "not one of the forms" in text
    assert "colour" not in text and "Fresh" not in text
    assert {"colour", "Fresh"} <= set(idents)


def test_required_cases_expand_by_kind_interaction_and_guard() -> None:
    spec = _spec(rules=[{"id": "R1", "kind": "parsing", "text": "x" * 30}, {"id": "R2", "kind": "ordering",
                                                                           "text": "y" * 30}])
    pairs = {(c.rule, c.kind) for c in required_cases(spec, "change")}
    assert pairs == {("R1", "normal"), ("R1", "boundary"), ("R1", "invalid"), ("R2", "normal"), ("R2", "boundary"),
                     ("R1", "interaction"), ("R2", "interaction"), ("*", "guard")}


MODEL_TESTS = '''\
"""Tests."""
import pytest

import pkg


def rule(a, b):
    return lambda f: f


@rule("R1", "normal")
def test_a():
    assert pkg.shout("a") == "A"


@rule("R1", "boundary")
def test_b():
    assert pkg.shout("") == ""
'''


def test_harness_is_made_canonical_and_coverage_is_checked() -> None:
    src = checks.normalise_tests(MODEL_TESTS)
    assert src.count("def rule(") == 1 and HARNESS.splitlines()[1] in src
    assert "return lambda f: f" not in src
    compile(src, "t.py", "exec")
    spec = _spec(rules=[{"id": "R1", "kind": "parsing", "text": "x" * 30}])
    problems = checks.check_tests(src, required_cases(spec, "feature"), ["R1"], "pkg", ("pytest", "pkg"))
    assert any("(R1, invalid)" in p for p in problems)
    bad = src + "\nimport requests\nfrom pkg._impl import x\n\n@rule('R9', 'weird')\ndef test_c():\n    pkg._x\n"
    text = " | ".join(checks.check_tests(bad, [], ["R1"], "pkg", ("pytest", "pkg")))
    assert "'requests' is not allowed" in text and "private" in text and "unknown rule id 'R9'" in text
    assert "unknown case kind 'weird'" in text


def test_instruction_leak_check() -> None:
    assert checks.instruction_leaks("Run test_feature.py in tests/ with pytest")
    assert checks.instruction_leaks("The latest value is returned.") == []


def test_role_allowlists_are_enforced() -> None:
    req = implement_request({"title": "t"}, "source")
    assert req.allowed_inputs == ["contract", "source"]
    assert "tests" not in ALLOWLIST["implement"] and "tests" not in ALLOWLIST["adversary"]
    assert "reference_patch" not in ALLOWLIST["tests"]
    assert "$defs" not in str(suite_request({"title": "t"}, []).json_schema())


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    r = tmp_path / "origin"
    (r / "src" / "pkg").mkdir(parents=True)
    (r / "src" / "pkg" / "core.py").write_text(
        "class Thing:\n    def go(self):\n        return 1\n\n\ndef echo(text):\n    return text\n", encoding="utf-8",
        newline="\n")
    for args in (["init", "-q"], ["add", "."], ["-c", "user.email=t@example.invalid", "-c", "user.name=t", "commit",
                                                 "-q", "-m", "init"]):
        subprocess.run(["git", "-C", str(r), *args], check=True, capture_output=True)
    return r


def test_structured_edits_become_a_git_diff(repo: Path, tmp_path: Path) -> None:
    sha = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, check=True,
                         text=True).stdout.strip()
    co = checkout(repo, sha, tmp_path / "co")
    edits = [Edit(op="replace_symbol", path="src/pkg/core.py", symbol="Thing.go",
                  new="def go(self):\n    return 2\n"),
             Edit(op="insert_after_symbol", path="src/pkg/core.py", symbol="echo",
                  new="def shout(text):\n    return text.upper()\n"),
             Edit(op="replace_text", path="src/pkg/core.py", old="return text\n", new="return str(text)\n")]
    apply_edits(co, edits, ("src/pkg",))
    patch = diff(co).decode()
    assert "-        return 1" in patch and "+        return 2" in patch and "+def shout(text):" in patch
    assert "\r" not in patch
    with pytest.raises(EditError, match="exactly once"):
        apply_edits(co, [Edit(op="replace_text", path="src/pkg/core.py", old="nothing here", new="x")], ("src/pkg",))
    with pytest.raises(EditError, match="does not compile"):
        apply_edits(co, [Edit(op="replace_symbol", path="src/pkg/core.py", symbol="echo", new="def echo(:\n")],
                    ("src/pkg",))
    with pytest.raises(EditError, match="outside the editable"):
        apply_edits(co, [Edit(op="create_file", path="tests/x.py", new="x = 1\n")], ("src/pkg",))
    with pytest.raises(EditError, match="not found"):
        apply_edits(co, [Edit(op="replace_symbol", path="src/pkg/core.py", symbol="Nope", new="x = 1\n")],
                    ("src/pkg",))


def test_generated_contract_loads_with_the_normal_loader(tmp_path: Path) -> None:
    repo = RepoRef(url="https://github.com/pallets/click", tag="8.5.1",
                   commit="cf19179e8e2fd54c601378cec9e0d21bb12b6fb1", adapter="click")
    from repoforge.adapters import get_adapter
    spec = _spec(title='Add "shout" mode', keywords=["echo", "ünicode"])
    brief = {"cell": {"task_type": "feature", "area": "core", "rule_kind": "output-format",
                      "api_surface": "new-function", "rule_count": 1}}
    wrong = [{"id": f"w{i}-x", "path": f"wrong/w{i}-x.diff", "breaks": 'R1: says "B"', "expect_failing": ["test_a"]}
             for i in (1, 2)]
    d = tmp_path / "c"
    (d / "wrong").mkdir(parents=True)
    instruction = render_instruction(spec, repo, get_adapter("click"), "feature")
    assert checks.instruction_leaks(instruction) == []
    (d / "instruction.md").write_text(instruction, encoding="utf-8", newline="\n")
    for name in ("reference.diff", "test_feature.py", "wrong/w1-x.diff", "wrong/w2-x.diff"):
        (d / name).write_text("x\n", encoding="utf-8", newline="\n")
    (d / "contract.toml").write_text(contract_toml(spec, repo, brief, wrong, True, "run r, attempt a01"),
                                     encoding="utf-8", newline="\n")
    loaded = load_contract(d)
    assert loaded.contract.task.title == 'Add "shout" mode'
    assert loaded.contract.task.guard_note == "echo is unchanged."
    assert loaded.contract.task.variation.rule_kinds == ("output-format",)
    assert [w.expect_failing for w in loaded.contract.wrong_patches] == [("test_a",), ("test_a",)]


def test_auto_export_and_import_hoisting(repo: Path, tmp_path: Path) -> None:
    from repoforge.generation.edits import ensure_exports

    sha = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, check=True,
                         text=True).stdout.strip()
    co = checkout(repo, sha, tmp_path / "co2")
    (co / "src" / "pkg" / "__init__.py").write_text("from .core import Thing as Thing\n", encoding="utf-8", newline="\n")
    apply_edits(co, [Edit(op="insert_after_symbol", path="src/pkg/core.py", symbol="def echo(text):",
                          new="from __future__ import annotations\nimport re\n\ndef shout(text):\n"
                              "    return re.sub('a', 'A', text)\n")], ("src/pkg",))
    core = (co / "src" / "pkg" / "core.py").read_text(encoding="utf-8")
    assert core.startswith("import re\n") and "__future__" not in core and "def shout(text):" in core
    assert ensure_exports(co, "src/pkg", ["shout", "Thing", "missing"]) == ["from .core import shout as shout"]
    assert "from .core import shout as shout" in (co / "src" / "pkg" / "__init__.py").read_text(encoding="utf-8")


def test_method_parameters_and_submodule_paths_in_novelty() -> None:
    study = {**STUDY, "api": {"pkg.core": {"path": "src/pkg/core.py"}, "pkg.testing": {"path": "src/pkg/testing.py"}}}
    study["index"] = {**STUDY["index"], "classes": {**STUDY["index"]["classes"], "Runner": {
        "module": "pkg.testing", "members": ["invoke"], "init_params": [], "bases": [],
        "method_params": {"invoke": ["cli", "args"]}}}}
    problems, idents = novelty.check_names(["pkg.testing.Runner.invoke(args=)", "pkg.Runner.invoke(mode=)",
                                            "pkg.Runner.nope(x=)"], study)
    text = " | ".join(problems)
    assert "already has a parameter named 'args'" in text and "Runner.nope is not an existing public method" in text
    assert "mode" in idents and "mode=" not in text


def test_module_level_import_of_a_new_name_is_rejected() -> None:
    src = checks.normalise_tests('import pytest\nfrom pkg import echo, shout\n\n\n@rule("R1", "normal")\n'
                                 'def test_a():\n    assert shout("a") == "A"\n')
    pin = checks.pin_import_names({"module": "pkg", "exports": ["echo"], "api": {"pkg.core": {
        "classes": {}, "functions": {"echo": {}}, "attributes": []}}})
    text = " | ".join(checks.check_tests(src, [], ["R1"], "pkg", ("pytest", "pkg"), pin))
    assert "from pkg import shout" in text and "echo" not in text.split("import shout")[0][-20:]


def test_remove_tests_keeps_the_rest() -> None:
    src = checks.normalise_tests(MODEL_TESTS)
    out = checks.remove_tests(src, {"test_a"})
    assert "def test_a" not in out and "def test_b" in out and out.count("def rule(") == 1
    compile(out, "t.py", "exec")


# --- local-model improvements: whole-block edits, difflib patches, context guard, best-of-N, role table ---

def _sha(repo: Path) -> str:
    return subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, check=True,
                          text=True).stdout.strip()


def test_in_memory_edits_give_a_difflib_patch_that_git_applies(repo: Path, tmp_path: Path) -> None:
    from repoforge.generation.edits import Tree, apply_patch, unified_diff

    co = checkout(repo, _sha(repo), tmp_path / "co3")
    tree = Tree(co)
    apply_edits(tree, [Edit(op="replace_symbol", path="src/pkg/core.py", symbol="Thing.go",
                            new="def go(self):\n    return 2\n"),
                       Edit(op="create_file", path="src/pkg/extra.py", new="VALUE = 1")], ("src/pkg",))
    assert (co / "src" / "pkg" / "core.py").read_text(encoding="utf-8").count("return 1") == 1  # disk untouched
    patch = unified_diff(tree)
    text = patch.decode()
    assert "new file mode 100644" in text and "--- /dev/null" in text and "+        return 2" in text
    apply_patch(co, patch)  # git apply accepts it
    assert "return 2" in (co / "src" / "pkg" / "core.py").read_text(encoding="utf-8")
    assert (co / "src" / "pkg" / "extra.py").read_text(encoding="utf-8") == "VALUE = 1\n"


def test_models_are_offered_whole_block_edits_only_and_class_attributes_are_symbols(repo: Path, tmp_path: Path) -> None:
    from repoforge.generation.edits import Tree, changed_symbols, symbol_source
    from repoforge.generation.roles import adversary_request

    schema = str(implement_request({"title": "t"}, "src").json_schema())
    assert "replace_text" not in schema and "replace_symbol" in schema
    assert "replace_text" not in str(adversary_request({"title": "t"}, "patch").json_schema())
    co = checkout(repo, _sha(repo), tmp_path / "co4")
    (co / "src" / "pkg" / "core.py").write_text("class Thing:\n    size = 1\n\n    def go(self):\n        return 1\n",
                                                 encoding="utf-8", newline="\n")
    tree = Tree(co)
    apply_edits(tree, [Edit(op="replace_symbol", path="src/pkg/core.py", symbol="Thing.size", new="size = 2"),
                       Edit(op="replace_symbol", path="src/pkg/core.py", symbol="Thing.go",
                            new="def go(self):\n    return self.size\n")], ("src/pkg",))
    new = tree.read("src/pkg/core.py")
    assert "    size = 2\n" in new and "return self.size" in new
    assert changed_symbols(tree) == {"src/pkg/core.py": ["Thing"]}  # attribute + method: the class
    assert symbol_source(new, "Thing.go") == "    def go(self):\n        return self.size"


def test_ollama_refuses_a_prompt_that_may_not_fit_num_ctx() -> None:
    from repoforge.drafting.backends import OllamaBackend
    from repoforge.drafting.base import ContextOverflowError, DraftRequest
    from repoforge.drafting.settings import DraftingSettings

    s = DraftingSettings(_env_file=None, ollama_base_url="http://ollama.invalid", repoforge_ollama_model="m",
                         repoforge_ollama_num_ctx=4096)
    req = DraftRequest(role="spec", system="s", prompt="x" * 9000, inputs={}, max_output_tokens=2000)
    with pytest.raises(ContextOverflowError) as exc:  # raised before any network call
        OllamaBackend(s).complete(req, seed=0)
    assert exc.value.details["num_ctx"] == 4096 and exc.value.details["estimated_prompt_tokens"] > 2096


def test_best_of_n_samples_after_the_greedy_draft_and_stops_at_a_clean_candidate() -> None:
    from repoforge.drafting.base import DraftRequest
    from repoforge.generation.pipeline import AttemptResult, Generator, Verdict

    gen = Generator.__new__(Generator)
    gen.best_of, gen.sample_temperature = 3, 0.7
    gen.best_of_roles = {"implement": 3, "spec": 1}
    seen: list[DraftRequest] = []

    def fake_call(res: AttemptResult, req: DraftRequest, *, repair: bool = False) -> int:
        seen.append(req)
        return len(seen)

    gen._call = fake_call  # type: ignore[method-assign]
    res = AttemptResult(attempt_id="a01", brief={})
    build = lambda: DraftRequest(role="implement", system="s", prompt="p", inputs={})  # noqa: E731
    out, v = gen._best(res, build, lambda n: Verdict(n == 2, (0 if n == 2 else 1,), f"candidate {n}"))
    assert out == 2 and v.ok and len(seen) == 2  # stopped early at the clean candidate
    assert (seen[0].candidate, seen[0].temperature) == (0, 0.0) and (seen[1].candidate, seen[1].temperature) == (1, 0.7)
    assert [c["chosen"] for c in res.candidates] == [False, True]
    seen.clear()
    out, v = gen._best(AttemptResult(attempt_id="a02", brief={}), build, lambda n: Verdict(False, (5 - n,), ""))
    assert out == 3 and not v.ok and len(seen) == 3  # none clean: the best-ranked of all three


def test_role_table_counts_passes_by_stage_reached() -> None:
    from repoforge.generation.generate import role_table

    def rec(stage: str, verdict: str = "REJECTED", reasons: tuple[str, ...] = (), repairs: dict | None = None) -> dict:
        roles = ["spec", "tests", "implement", "adversary"][: {"spec": 1, "tests": 2, "implement": 3}.get(stage, 4)]
        return {"stage": stage, "verdict": verdict, "reasons": list(reasons), "repairs": repairs or {},
                "calls": [{"role": r, "backend": "ollama", "status": "ok"} for r in roles], "candidates": []}

    rows = {r["role"]: r for r in role_table([
        rec("spec"), rec("implement"),
        rec("local", reasons=("local: reference fails its own tests after repairs: test_a",)),
        rec("local", reasons=("local: guard tests must pass on the unchanged repository",)),
        rec("validate", "ACCEPTED", repairs={"tests": 1})])}
    assert (rows["spec"]["reached"], rows["spec"]["passed"]) == (5, 4)
    assert (rows["tests"]["reached"], rows["tests"]["passed"], rows["tests"]["first_try"]) == (4, 3, 2)
    assert (rows["implement"]["reached"], rows["implement"]["passed"]) == (4, 2)  # a tests-blamed local stop is not counted against it
    assert rows["adversary"]["accepted"] == 1


# --- cost incident fixes: worst-case charging, ledger, paid gate, per-role chains, name checks ---

class _FakePaid:
    name, paid, local, timeout_s = "gemini", True, False, 1.0

    def __init__(self, fail: bool) -> None:
        self.fail = fail

    def max_cost_usd(self, req: object) -> float:
        return 0.25

    def complete(self, req: object, *, seed: int) -> object:
        from repoforge.drafting import http
        from repoforge.drafting.base import Completion

        if self.fail:
            raise http.InfraError("timed out")
        return Completion(text='{"x": 1}', backend="gemini", model_requested="m", model_reported="m", tokens_in=10,
                          tokens_out=20, seconds=1.0, cost_usd=0.01)


def test_failed_paid_calls_are_charged_at_worst_case_and_the_ledger_spans_runs(tmp_path: Path) -> None:
    from pydantic import BaseModel

    from repoforge.drafting.base import BudgetExceededError, DraftingError, DraftRequest
    from repoforge.drafting.chain import Budget, Drafter
    from repoforge.drafting.redact import Redactor

    class Out(BaseModel):
        x: int

    req = DraftRequest(role="spec", system="s", prompt="p", inputs={}, output_model=Out)
    b1 = Budget.from_ledger(1.0, 1.0, tmp_path, "run1")
    d1 = Drafter([_FakePaid(fail=True)], tmp_path, "run1", budget=b1, redactor=Redactor({}))
    with pytest.raises(DraftingError):  # both tries time out
        d1.call("a01", req)
    assert b1.spent_total == pytest.approx(0.5)  # 2 timed-out calls x worst case 0.25
    b2 = Budget.from_ledger(1.0, 1.0, tmp_path, "run2")  # a later run sees the earlier spend
    assert b2.spent_before == pytest.approx(0.5)
    d2 = Drafter([_FakePaid(fail=False)], tmp_path, "run2", budget=b2, redactor=Redactor({}))
    d2.call("a01", req)
    assert b2.spent_total == pytest.approx(0.01)
    b3 = Budget.from_ledger(0.7, 1.0, tmp_path, "run3")  # 0.51 spent + 0.25 worst case > 0.7: refused up front
    with pytest.raises(BudgetExceededError):
        Drafter([_FakePaid(fail=False)], tmp_path, "run3", budget=b3, redactor=Redactor({})).call("a01", req)


def test_paid_backends_are_refused_unless_explicitly_allowed() -> None:
    from repoforge.drafting.backends import make_backend
    from repoforge.drafting.settings import DraftingConfigError, DraftingSettings

    s = DraftingSettings(_env_file=None, gemini_api_key="k", repoforge_gemini_model="m",
                         repoforge_gemini_price_in_per_mtok=1, repoforge_gemini_price_out_per_mtok=1)
    with pytest.raises(DraftingConfigError, match="explicit approval"):
        make_backend("gemini", s)
    assert make_backend("gemini", s.model_copy(update={"repoforge_allow_paid_backends": True})).name == "gemini"
    assert make_backend("claude-cli", s).paid is False


def test_role_chains_override_the_default_chain() -> None:
    from repoforge.drafting.settings import DraftingSettings

    s = DraftingSettings(_env_file=None, repoforge_drafter="ollama", repoforge_drafter_spec="claude-cli",
                         repoforge_drafter_tests="ollama,claude-cli")
    assert s.role_chains == {"spec": ("claude-cli",), "tests": ("ollama", "claude-cli"),
                             "implement": ("ollama",), "adversary": ("ollama",)}


def test_names_used_by_tests_and_spec_owners_must_exist_at_the_pin() -> None:
    import ast

    pin = {"pkg": {"echo", "Thing", "shell"}, "pkg.shell": {"complete", "Item"}, "pkg.core": {"Thing", "echo"}}
    src = ("import pkg\n\ndef test_a():\n    pkg.complete()\n    pkg.shell.complete()\n    pkg.Thing.go\n"
           "    pkg.shout('a')\n    from pkg.shell import Item, Nope\n")
    problems = checks.unknown_names(ast.parse(src), "pkg", pin, ["pkg.shout"])
    text = " | ".join(problems)
    assert "pkg.complete does not exist" in text and "pkg.shell.complete" in text  # with the hint where it lives
    assert "pkg.shell.Nope" in text and "shout" not in text and "Thing" not in text and len(problems) == 2
    assert checks.owner_problems(["pkg.complete(mode=)"], "pkg", pin)
    assert checks.owner_problems(["pkg.shell.complete(mode=)", "pkg.Thing.size", "pkg.NewType"], "pkg", pin) == []


def test_code_that_does_not_parse_is_invalid_output_so_the_chain_can_fall_back() -> None:
    from pydantic import ValidationError

    from repoforge.generation.roles import ImplDraft, SuiteDraft

    with pytest.raises(ValidationError, match="not valid Python"):
        SuiteDraft(test_source="import pytest\n\ndef test_a(:\n    pass\n" + "#" * 200)
    with pytest.raises(ValidationError, match="not valid Python"):
        ImplDraft.model_validate({"edits": [{"op": "replace_symbol", "path": "src/pkg/core.py", "symbol": "f",
                                             "new": "def f(:\n    pass"}]})
    ok = ImplDraft.model_validate({"edits": [{"op": "insert_after_symbol", "path": "src/pkg/core.py",
                                              "symbol": "Thing.go", "new": "    def stop(self):\n        return 0"}]})
    assert ok.edits[0].op == "insert_after_symbol"  # indented method source is fine
