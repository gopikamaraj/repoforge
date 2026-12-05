"""The four drafting roles (STEP3 §4): output schemas and prompt builders.

Each role is a separate model call with its own context, and its prompt is built **only** from the
fields named in its allowlist. The allowlist goes into the call record (``allowed_inputs``), so a
reader can check, for example, that the implementer never saw the tests:

| Role | Sees | Never sees |
|---|---|---|
| spec writer | brief, study excerpt of the area, 2-3 worked examples (accepted contracts: title, rules, API) | anything else |
| test writer | contract (instruction, rules, API sketch), required cases, the area's public API at the pin (signatures and docstrings, for guards), 1-2 existing repository tests as style examples | reference patch, wrong patches, any implementation source |
| implementer | contract, exact source of the touch points | tests |
| adversary | contract, reference patch, exact source of the symbols the reference changed (after the reference) | tests |

Repair prompts add exactly one field, ``feedback``: the error text code produced (a failed check,
a patch that does not apply, a compile error, failing test names and their assertion messages, or,
for weak tests, the *rule* a wrong patch got away with breaking, never its code).
"""

from __future__ import annotations

import ast
import json
import textwrap
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from repoforge.contracts.models import RuleKind
from repoforge.drafting.base import DraftRequest
from repoforge.generation.edits import ModelEdit

ALLOWLIST: dict[str, tuple[str, ...]] = {
    "spec": ("worked_examples", "brief", "study_excerpt", "feedback"),
    "tests": ("contract", "required_cases", "public_api", "style_examples", "harness", "feedback"),
    "implement": ("contract", "source", "feedback"),
    "adversary": ("contract", "reference_patch", "source", "feedback"),
}

CASE_KINDS = ("normal", "boundary", "invalid", "interaction", "guard")


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Rule(_M):
    id: str = Field(pattern=r"^R[1-9]$", description="R1, R2, ...")
    kind: RuleKind
    text: str = Field(min_length=20, description="The rule, precise enough to test: inputs, outputs, exact messages")


class SpecDraft(_M):
    task_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,40}[a-z0-9]$", description="short slug, e.g. 'option-aliases'")
    title: str = Field(min_length=10, max_length=100)
    description: str = Field(min_length=10, max_length=200, description="one sentence")
    goal: str = Field(min_length=50, description="Markdown: why the feature is useful, with a short usage example")
    api_sketch: str = Field(min_length=20, description="Markdown: the exact public API (signatures, defaults, exports)")
    rules: list[Rule] = Field(min_length=1, max_length=3)
    new_public_names: list[str] = Field(description="e.g. 'pkg.Name', 'pkg.Class.member', 'pkg.Class(param=)'")
    touch_points: list[str] = Field(min_length=1, description="existing code to read or edit: 'path' or 'path::Symbol' "
                                                              "or 'path::Class.method'")
    guard_note: str = Field(min_length=10, description="one sentence: which existing behaviour must not change")
    difficulty: Literal["easy", "medium", "hard"]
    expert_time_estimate_min: int = Field(ge=10, le=240)
    junior_time_estimate_min: int = Field(ge=20, le=600)
    keywords: list[str] = Field(min_length=1, max_length=8)


class CaseSpec(_M):
    rule: str
    kind: str


def _parses(code: str, what: str) -> None:
    """Code that is not valid Python is unusable output, like invalid JSON: rejecting it at schema
    validation lets the chain retry and then fall back, instead of spending the role's one repair."""
    try:
        ast.parse(textwrap.dedent(code.replace("\r\n", "\n")).strip("\n") + "\n")
    except SyntaxError as exc:
        raise ValueError(f"{what} is not valid Python: {exc.msg} at line {exc.lineno}") from None


class SuiteDraft(_M):
    test_source: str = Field(min_length=200, description="the complete Python test module")

    @field_validator("test_source")
    @classmethod
    def _valid_python(cls, v: str) -> str:
        _parses(v, "test_source")
        return v


def _edits_parse(edits: list[Any]) -> list[Any]:
    for i, e in enumerate(edits, 1):
        if e.path.endswith(".py"):
            _parses(e.new, f"edit {i} ({e.op} {e.path}) 'new'")
    return edits


class ImplDraft(_M):
    edits: list[ModelEdit] = Field(min_length=1, max_length=20)
    notes: str = Field(default="", description="one or two sentences on the approach")

    @field_validator("edits")
    @classmethod
    def _valid_python(cls, v: list[Any]) -> list[Any]:
        return _edits_parse(v)


class WrongDraft(_M):
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,40}[a-z0-9]$", description="slug naming the mistake")
    breaks_rule: str = Field(pattern=r"^R[1-9]$")
    mistake: str = Field(min_length=15, description="one sentence: what this patch gets wrong")
    edits: list[ModelEdit] = Field(min_length=1, max_length=8, description="edits applied ON TOP OF the reference patch")

    @field_validator("edits")
    @classmethod
    def _valid_python(cls, v: list[Any]) -> list[Any]:
        return _edits_parse(v)


class AdversaryDraft(_M):
    wrong_patches: list[WrongDraft] = Field(min_length=3, max_length=3)


# --- required test cases (code, not model) ----------------------------------------------

KINDS_FOR_RULE: dict[str, tuple[str, ...]] = {
    "parsing": ("normal", "boundary", "invalid"),
    "boundary": ("normal", "boundary", "invalid"),
    "error-format": ("normal", "invalid"),
    "output-format": ("normal", "boundary"),
    "ordering": ("normal", "boundary"),
    "source-precedence": ("normal", "boundary"),
    "cross-parameter": ("normal", "invalid"),
    "cross-command": ("normal", "boundary"),
    "state": ("normal", "boundary"),
    "compatibility": ("normal", "boundary"),
}


def required_cases(spec: SpecDraft, task_type: str) -> list[CaseSpec]:
    cases = [CaseSpec(rule=r.id, kind=k) for r in spec.rules for k in KINDS_FOR_RULE[r.kind]]
    if len(spec.rules) > 1:
        cases += [CaseSpec(rule=r.id, kind="interaction") for r in spec.rules]
    if task_type in ("change", "bugfix"):
        cases.append(CaseSpec(rule="*", kind="guard"))
    return cases


# --- the harness every generated test module starts with --------------------------------

HARNESS = '''\
def rule(rule_id, kind):
    """RepoForge coverage tag: the contract rule and case kind this test pins (checked statically)."""

    def tag(fn):
        fn.repoforge_rules = getattr(fn, "repoforge_rules", ()) + ((rule_id, kind),)
        return fn

    return tag
'''


# --- prompts --------------------------------------------------------------------------

def _req(role: str, system: str, sections: dict[str, Any], output: type[BaseModel], max_tokens: int) -> DraftRequest:
    allowed = ALLOWLIST[role]
    unknown = set(sections) - set(allowed)
    if unknown:
        raise ValueError(f"role {role} may not see {sorted(unknown)}")
    parts = []
    for name in allowed:
        if name in sections and sections[name] is not None:
            value = sections[name]
            text = value if isinstance(value, str) else json.dumps(value, indent=1, ensure_ascii=False)
            parts.append(f"<{name}>\n{text}\n</{name}>")
    parts.append("Answer with one JSON object matching the response schema. No prose outside it.")
    return DraftRequest(role=role, system=system, prompt="\n\n".join(parts),
                        inputs={k: v for k, v in sections.items() if v is not None}, output_model=output,
                        max_output_tokens=max_tokens)


SPEC_SYSTEM = """\
You design coding tasks for evaluating software engineers on a real open-source Python repository.
Given a brief (the kind of task wanted) and an excerpt of the repository's public API, propose ONE new
task that satisfies every constraint in the brief.

Requirements:
- The feature must be genuinely useful, small and self-contained, and must NOT already exist.
- Use distinctive names for anything new (avoid generic words such as 'name', 'value', 'default').
- Rules (R1..Rn) are the contract. Each rule states exact inputs and outputs: exact return values,
  exact exception types and exact message strings where errors are involved. A tester who reads only
  the rules must be able to write tests that a correct implementation passes and wrong ones fail.
- Never mention tests, test files or test names. Do not prescribe private helper names.
- new_public_names lists every new public name, in the forms 'pkg.Name' (new export),
  'pkg.Class.member' (new method or attribute) or 'pkg.Class(param=)' (new keyword parameter).
- touch_points lists the existing code an implementer must read or change
  ('path', 'path::Symbol' or 'path::Class.method'), paths relative to the repository root.
- The kinds of the rules must include the brief's rule_kind; the number of rules must equal the brief's
  rule_count.
- guard_note is ONE sentence naming existing behaviour that must keep working unchanged (for example
  "Options without the new parameter keep their current parsing and help output."). It is not advice.
- Prefer behaviour that is observable through return values, raised exceptions with exact messages,
  or exact command output; avoid anything that depends on timing, the terminal or the environment.
- <worked_examples> (if given) are tasks already accepted for this repository. They show the expected
  precision of rules and API sketches. Do NOT reuse their features or names.
- Name touch points precisely ('path::Class.method'); a bare path is only right for a short file."""


def spec_request(brief: dict[str, Any], study_excerpt: str, feedback: str | None = None,
                 worked_examples: str | None = None) -> DraftRequest:
    return _req("spec", SPEC_SYSTEM, {"worked_examples": worked_examples, "brief": brief,
                                      "study_excerpt": study_excerpt, "feedback": feedback}, SpecDraft, 6000)


TESTS_SYSTEM = """\
You write black-box pytest tests for a feature contract in a Python repository. You see only the contract,
not any implementation. Write ONE complete test module.

Requirements:
- Import only pytest, the standard library and the package under test, and use only its PUBLIC API.
- The new API does not exist yet when the tests are first run. Never import a NEW name at module level
  ('from pkg import new_thing' makes the whole module fail to import); write 'import pkg' and use
  pkg.new_thing inside each test, so each test fails on its own.
- Copy the `rule` function from <harness> into the module after the imports (do not import it from
  anywhere; there is no harness module), then decorate EVERY test with
  @rule("<rule id>", "<case kind>") (one or more), using the rule ids and kinds from <required_cases>.
  Every required (rule, kind) pair must be covered by at least one test. Guard tests use @rule("*", "guard")
  and check existing behaviour that must NOT change; they must pass before and after the change.
- Each test asserts exact values or exact messages from the contract. No test may pass when the feature is
  missing, except guard tests.
- Guard tests may only rely on existing behaviour you can be sure of from <public_api> (signatures and
  docstrings at the current version). Keep them simple: the existing API called WITHOUT the new feature
  behaves as before. If you are not sure what the current output is, compare two calls instead of
  hard-coding an exact string.
- Prefer many small tests (10-25) with descriptive names. Plain functions only, no classes.
- Deterministic: no network, no sleeping, no randomness, no files outside tmp_path.
- If a CLI is involved, use the package's own test runner.
- Only assert what the contract states. If the contract does not fix a detail, do not test it.
- <style_examples> (if given) are existing tests of this repository, to show its idioms. They run with the
  repository's own fixtures, which your module does NOT have: build everything you need inside each test
  (pytest's built-in fixtures such as tmp_path and monkeypatch are fine)."""


def suite_request(contract: dict[str, Any], cases: list[CaseSpec], feedback: str | None = None,
                  notes: str = "", public_api: str | None = None, style_examples: str | None = None) -> DraftRequest:
    """``notes`` are the adapter's repository-specific testing notes, appended to the system prompt."""
    system = TESTS_SYSTEM + (f"\n\nNotes for this repository:\n{notes}" if notes else "")
    return _req("tests", system, {"contract": contract, "required_cases": [c.model_dump() for c in cases],
                                  "public_api": public_api, "style_examples": style_examples, "harness": HARNESS,
                                  "feedback": feedback}, SuiteDraft, 12000)


IMPL_SYSTEM = """\
You implement a feature contract in an existing Python repository. You see the contract and the exact current
source of the code it touches. Return WHOLE replacement blocks, never a diff or a partial snippet; code applies
them and computes the patch.

Edit operations (paths relative to the repository root):
- replace_symbol: path, symbol, new = the COMPLETE new source of that symbol: the whole function, method or
  class (with its decorators), or the whole module-level or class-level statement that assigns a name.
  Copy every unchanged line of the symbol from <source> exactly; change only what the contract needs.
- insert_after_symbol: path, symbol, new = complete new function(s), method(s) or class(es) to insert after
  that symbol (same indentation level). To add a method to a class, insert it after an existing method of
  that class ("Class.method"). New imports go at the top of `new`; code moves them to the module's imports.
- create_file: path, new = full content (only for files that do not exist).
The symbol is a bare name such as "pass_obj", "Option.get_default" or "Class.attr" (never a 'def ...' line).

Requirements:
- Implement every rule exactly, including exact messages. Keep all existing behaviour unchanged.
- Export new public names the way the package already exports similar names.
- Keep the code style of the file (type hints, docstrings). No new dependencies.
- Prefer small edits. Do not rewrite large functions you do not need to change."""


def implement_request(contract: dict[str, Any], source: str, feedback: str | None = None) -> DraftRequest:
    return _req("implement", IMPL_SYSTEM, {"contract": contract, "source": source, "feedback": feedback},
                ImplDraft, 12000)


ADV_SYSTEM = """\
You write plausible WRONG implementations of a feature contract, to prove that its tests catch real
mistakes. You see the contract and a correct reference patch. Write exactly 3 wrong patches.

Requirements:
- Each wrong patch violates EXACTLY ONE named rule (breaks_rule) in a subtle, realistic way that a careless
  engineer could make (an off-by-one, a wrong precedence, a missing case, a slightly different message).
  Everything else must still behave like the reference.
- The 3 patches should break different rules where the contract has more than one rule.
- Each patch is a list of edits applied ON TOP OF the reference patch, as WHOLE replacement blocks:
  replace_symbol with the COMPLETE new source of a function, method or class (start from its source in
  <source>, which is the code AFTER the reference patch, and change only the lines needed for the mistake),
  insert_after_symbol or create_file. Never a diff or a partial snippet.
- The code must still import and run; do not break unrelated behaviour."""


def adversary_request(contract: dict[str, Any], reference_patch: str, feedback: str | None = None,
                      source: str | None = None) -> DraftRequest:
    return _req("adversary", ADV_SYSTEM, {"contract": contract, "reference_patch": reference_patch,
                                          "source": source, "feedback": feedback}, AdversaryDraft, 12000)
