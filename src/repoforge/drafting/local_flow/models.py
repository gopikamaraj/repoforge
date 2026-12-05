"""Output schemas of the local flow's model steps. Each is small and flat, so a local model can fill it.

Every model step answers with exactly one of these (JSON-schema structured output). Code then runs
the step's own checks; a failure is sent back with the exact error (``step.py``).
"""

from __future__ import annotations

import ast
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from repoforge.contracts.models import RuleKind
from repoforge.generation.edits import ModelEdit
from repoforge.generation.roles import _edits_parse

TaskType = Literal["feature", "change", "bugfix"]
ApiSurface = Literal["new-parameter", "new-type", "new-function", "changed-behaviour"]
CaseKind = Literal["normal", "boundary", "invalid", "interaction", "guard"]


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- B. ideation --------------------------------------------------------------------------

class CellTags(_M):
    task_type: TaskType
    area: str
    rule_kind: RuleKind
    api_surface: ApiSurface
    rule_count: int = Field(ge=1, le=4)


class Idea(_M):
    name: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,40}[a-z0-9]$", description="slug, e.g. 'option-aliases'")
    title: str = Field(min_length=10, max_length=90, description="short task title")
    behaviour: str = Field(min_length=10, max_length=240, description="one line: what the feature does")
    new_names: list[str] = Field(description="new public names: 'pkg.Name', 'pkg.mod.Name', 'pkg.Class.member' "
                                             "or 'pkg.mod.func(param=)'. Empty for a pure behaviour change.")
    changed_names: list[str] = Field(description="existing public names whose behaviour changes")
    anchors: list[str] = Field(min_length=1, max_length=3, description="anchor ids from <anchors> that change")
    rule_sketch: list[str] = Field(min_length=1, max_length=4, description="1-3 short rule sketches")
    estimated_changed_lines: int = Field(ge=1, le=400)
    tags: CellTags

    @field_validator("new_names", "changed_names")
    @classmethod
    def _no_empty_call_parens(cls, v: list[str]) -> list[str]:
        """'pkg.f()' means the function 'pkg.f'; only 'pkg.f(param=)' carries meaning in parentheses."""
        return [n.strip()[:-2] if n.strip().endswith("()") else n.strip() for n in v]


# --- C. spec, field by field ---------------------------------------------------------------


class ApiItem(_M):
    name: str = Field(description="importable dotted path, e.g. 'pkg.mod.func' or 'pkg.Class.method'")
    kind: Literal["function", "method", "class", "parameter", "attribute"]
    signature: str = Field(min_length=5, description="Python signature line, e.g. 'def f(a: int, b: str = \"x\") -> str' "
                                                     "or 'class Name(Base)'")
    summary: str = Field(min_length=5, max_length=200)


class ApiDraft(_M):
    items: list[ApiItem] = Field(min_length=1, max_length=4)


class RuleItem(_M):
    id: str = Field(pattern=r"^R[1-4]$")
    kind: RuleKind
    given: str = Field(min_length=5, max_length=300)
    when: str = Field(min_length=5, max_length=300)
    then: str = Field(min_length=5, max_length=400, description="concrete: exact value, exception type + message "
                                                                "fragment, or exact output fragment / exit code")


class RulesDraft(_M):
    rules: list[RuleItem] = Field(min_length=1, max_length=4)


class Expect(_M):
    value: str | None = Field(default=None, description="Python literal the expression must equal, e.g. \"'abc'\", "
                                                        "'3', '(1, 2)', 'None', 'True'")
    raises: str | None = Field(default=None, description="exception type, e.g. 'ValueError' or 'pkg.SomeError'")
    match: str | None = Field(default=None, description="fragment the exception message must contain")
    exit_code: int | None = Field(default=None, description="CLI cases: expected exit code")
    output_contains: list[str] | None = Field(default=None, description="CLI cases: fragments of result.output")
    output_not_contains: list[str] | None = Field(default=None)

    @field_validator("value")
    @classmethod
    def _bare_text_is_a_string(cls, v: str | None) -> str | None:
        """Local models often write a string result without its quotes (``hello`` for ``'hello'``). A value
        must be a literal, so text that is not one and has no quotes or brackets can only mean that string."""
        if v is None:
            return v
        if v and not v.strip():
            return repr(v)  # a bare newline or space: the model wrote the character itself
        t = v.strip()
        try:
            ast.literal_eval(t)
            return v
        except (ValueError, SyntaxError):
            pass
        if t and t[0] not in "[({" and not set(t) & {"'", '"'} and any(ch.isalpha() for ch in t):
            return repr(t)  # words without quotes; text with no letter at all (e.g. '，1') stays an error
        return v


class CaseItem(_M):
    kind: CaseKind
    type: Literal["call", "cli"]
    setup: str = Field(default="", description="Python statements run first (may be empty)")
    expr: str | None = Field(default=None, description="call cases: one Python expression")
    command: str | None = Field(default=None, description="cli cases: Python code that defines a command named cli")
    args: list[str] | None = Field(default=None, description="cli cases: command-line arguments")
    input: str | None = Field(default=None, description="cli cases: text sent to stdin")
    expect: Expect
    why: str = Field(default="", max_length=200, description="which part of the rule this case pins")

    @model_validator(mode="before")
    @classmethod
    def _null_value_means_none(cls, data: Any) -> Any:
        """``"value": null`` in a call case (no exception) can only mean the expression returns None."""
        if isinstance(data, dict) and data.get("type") == "call" and isinstance(data.get("expect"), dict):
            e = data["expect"]
            if "value" in e and e["value"] is None and not e.get("raises"):
                data = {**data, "expect": {**e, "value": "None"}}
        return data


class CasesDraft(_M):
    cases: list[CaseItem] = Field(min_length=1, max_length=8)


class OneCase(_M):
    case: CaseItem


# --- D / F. code ---------------------------------------------------------------------------

class CodeDraft(_M):
    edits: list[ModelEdit] = Field(min_length=1, max_length=8)
    notes: str = Field(default="", max_length=300)

    @field_validator("edits")
    @classmethod
    def _valid_python(cls, v: list[object]) -> list[object]:
        return _edits_parse(v)


class WrongDraft(_M):
    mistake: str = Field(min_length=10, max_length=240, description="the one plausible mistake, in one sentence")
    edits: list[ModelEdit] = Field(min_length=1, max_length=4)

    @field_validator("edits")
    @classmethod
    def _valid_python(cls, v: list[object]) -> list[object]:
        return _edits_parse(v)


# --- E. arbitration and setup repair -------------------------------------------------------

class Arbitration(_M):
    verdict: Literal["implementation_wrong", "case_contradicts_rule", "case_ambiguous"]
    reason: str = Field(min_length=5, max_length=400)
    corrected_expect: Expect | None = Field(default=None, description="only for case_contradicts_rule")


class SetupFix(_M):
    setup: str = Field(default="", description="the corrected setup statements")
    command: str | None = Field(default=None, description="cli cases: the corrected command definition")


# --- C3a / C3b (Step 3c, structured cases): the model fills slots and values; code renders Python ----

SLOT = r"^[a-z_][a-z0-9_]{0,30}$"


class Slot(_M):
    name: str = Field(pattern=SLOT, description="slot name used as {name} in the pattern")
    meaning: str = Field(default="", max_length=120, description="what the slot holds")


class CallPattern(_M):
    """One way to exercise a rule, with named slots that each case fills with values."""

    type: Literal["call", "cli"]
    setup: str = Field(default="", description="Python statements run first; may contain {slot}s")
    expr: str | None = Field(default=None, description="call: ONE Python expression with {slot}s, e.g. "
                                                       "'pkg.wrap({text}, width={width})'")
    command: str | None = Field(default=None, description="cli: Python code that defines a command named cli")
    args: list[str] | None = Field(default=None, description="cli: argv items, each a literal or '{slot}'")
    input_slot: str | None = Field(default=None, description="cli: the slot whose value is sent to stdin, if any")
    slots: list[Slot] = Field(default_factory=list, max_length=6)


class PatternDraft(_M):
    pattern: CallPattern


class ReturnsValue(_M):
    kind: Literal["returns"]
    value: Any = Field(description="the exact JSON value the call returns (a JSON string, number, list, "
                                   "object, true/false or null)")


class ReturnsBytes(_M):
    kind: Literal["returns_bytes"]
    text: str = Field(description="the returned bytes, written as UTF-8 text")


class Raises(_M):
    kind: Literal["raises"]
    exception: str = Field(min_length=3, description="exception type, e.g. 'ValueError' or 'pkg.BadThing'")
    message_fragment: str = Field(default="", description="a fragment of the exception message")


class CliResult(_M):
    kind: Literal["cli"]
    exit_code: int
    output_fragment: str = Field(default="", description="a fragment of the command's output")


Expected = ReturnsValue | ReturnsBytes | Raises | CliResult


class CaseValues(_M):
    kind: CaseKind
    slots: dict[str, Any] = Field(default_factory=dict, description="slot name -> JSON value; "
                                  "{\"py\": \"<expression>\"} for a value JSON cannot write")
    expected: Expected = Field(discriminator="kind")
    why: str = Field(default="", max_length=200)


class ValuesDraft(_M):
    cases: list[CaseValues] = Field(min_length=1, max_length=8)


class OneValues(_M):
    case: CaseValues


class FillDraft(_M):
    """Expected results for inputs code chose (boundary values), in the same order."""

    expected: list[Expected] = Field(min_length=1, max_length=4)


# --- D body-only (Step 3c): code writes the skeleton, the model writes the body ------------------

class BodyDraft(_M):
    body: str = Field(min_length=1, description="the statements of the function body only: no def line, no "
                                                "docstring; imports the body needs may go at its start")
    helpers: list[ModelEdit] = Field(default_factory=list, max_length=3,
                                     description="optional whole-block edits of OTHER code that must change too")
    notes: str = Field(default="", max_length=300)

    @field_validator("body")
    @classmethod
    def _body_parses(cls, v: str) -> str:
        """The body must parse. A body whose first line is at column 0 but whose other lines are indented as
        if inside the function (seen in the Step 3c shakedown) is re-indented by code: the other lines are
        dedented on their own. A body that parses as written is never changed."""
        import textwrap

        def ok(body: str) -> SyntaxError | None:
            try:
                ast.parse("def _f():\n" + textwrap.indent(body or "pass", "    ") + "\n")
                return None
            except SyntaxError as exc:
                return exc

        plain = textwrap.dedent(v).strip("\n")
        err = ok(plain)
        if err is None:
            return plain
        head, _, rest = plain.partition("\n")
        fixed = (head.strip() + "\n" + textwrap.dedent(rest)).strip("\n")
        if rest and ok(fixed) is None:
            return fixed
        raise ValueError(f"the body is not valid Python: {err.msg} (line {(err.lineno or 2) - 1})")

    @field_validator("helpers")
    @classmethod
    def _helpers_parse(cls, v: list[object]) -> list[object]:
        return _edits_parse(v)
