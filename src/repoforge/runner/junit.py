"""JUnit XML parsing for pytest output.

The XML is written by code running in a sandbox, so it is untrusted input. Rules:

* DOCTYPE and ENTITY declarations are rejected before parsing (entity-expansion attacks).
* Size is capped.
* Anything missing, empty, malformed, or without a single test case raises ``InvalidResultError``;
  the caller must never turn that into a pass (ADR-014).
* Skipped and xfail results are SKIPPED, never PASSED.
* Duplicate test identities are reported as ambiguous instead of silently merged.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET  # noqa: S405 - input is pre-screened below
from dataclasses import dataclass, field

from repoforge.core.enums import FailureClass, TestOutcome

MAX_JUNIT_BYTES = 20 * 1024 * 1024
_MISSING_API = re.compile(
    r"\b(ImportError|ModuleNotFoundError|AttributeError|NameError)\b"
    # A new keyword or positional parameter that does not exist yet, e.g.
    # "TypeError: Parameter.__init__() got an unexpected keyword argument 'conflicts_with'".
    r"|\bTypeError\b[^\n]*?(got an unexpected keyword argument|takes \d+ positional arguments? but \d+ (were|was) given)"
)
_DID_NOT = re.compile(r"\bFailed: DID NOT (RAISE|WARN)\b")
_INVALID_TEST = re.compile(r"\b(SyntaxError|IndentationError|TabError)\b|fixture '[^']*' not found")


class InvalidResultError(Exception):
    """The JUnit file cannot be trusted. Maps to INVALID_RESULT."""


@dataclass(frozen=True)
class ParsedTest:
    identity: str
    outcome: TestOutcome
    failure_class: FailureClass | None = None
    message: str = ""


@dataclass
class ParsedJUnit:
    tests: list[ParsedTest] = field(default_factory=list)
    ambiguous_identities: list[str] = field(default_factory=list)
    collection_errors: list[ParsedTest] = field(default_factory=list)

    def by_identity(self) -> dict[str, ParsedTest]:
        return {t.identity: t for t in self.tests}


def classify_failure(text: str) -> FailureClass:
    if _INVALID_TEST.search(text):
        return FailureClass.INVALID_TEST
    if _MISSING_API.search(text):
        return FailureClass.MISSING_API
    # pytest.raises / pytest.warns that did not trigger is a behavioural assertion too.
    if "AssertionError" in text or "assert " in text or _DID_NOT.search(text):
        return FailureClass.ASSERTION
    return FailureClass.OTHER


def parse_junit(data: bytes | None) -> ParsedJUnit:
    if not data:
        raise InvalidResultError("JUnit XML is missing or empty")
    if len(data) > MAX_JUNIT_BYTES:
        raise InvalidResultError(f"JUnit XML exceeds {MAX_JUNIT_BYTES} bytes")
    head = data.lower()
    if b"<!doctype" in head or b"<!entity" in head:
        raise InvalidResultError("JUnit XML contains a DOCTYPE or ENTITY declaration")
    try:
        root = ET.fromstring(data)  # noqa: S314 - screened above
    except ET.ParseError as exc:
        raise InvalidResultError(f"JUnit XML is malformed: {exc}") from exc

    if root.tag not in ("testsuites", "testsuite"):
        raise InvalidResultError(f"Unexpected JUnit root element <{root.tag}>")

    parsed = ParsedJUnit()
    seen: dict[str, int] = {}
    for case in root.iter("testcase"):
        classname = case.get("classname", "")
        name = case.get("name", "")
        identity = f"{classname}::{name}" if classname else name
        outcome, fclass, message = _outcome(case)
        test = ParsedTest(identity=identity, outcome=outcome, failure_class=fclass, message=message[:500])
        if not name and outcome is TestOutcome.ERROR:
            # pytest reports collection failures as a nameless testcase; it has no stable identity.
            parsed.collection_errors.append(test)
            continue
        if not name:
            raise InvalidResultError("A testcase without a name has a non-error outcome")
        seen[identity] = seen.get(identity, 0) + 1
        parsed.tests.append(test)

    parsed.ambiguous_identities = sorted(i for i, n in seen.items() if n > 1)
    if not parsed.tests and not parsed.collection_errors:
        raise InvalidResultError("JUnit XML contains no test cases")
    return parsed


def _outcome(case: ET.Element) -> tuple[TestOutcome, FailureClass | None, str]:
    error = case.find("error")
    failure = case.find("failure")
    skipped = case.find("skipped")
    if failure is not None:
        text = f"{failure.get('type', '')} {failure.get('message', '')} {failure.text or ''}"
        return TestOutcome.FAILED, classify_failure(text), failure.get("message", "") or ""
    if error is not None:
        text = f"{error.get('type', '')} {error.get('message', '')} {error.text or ''}"
        return TestOutcome.ERROR, classify_failure(text), error.get("message", "") or ""
    if skipped is not None:
        return TestOutcome.SKIPPED, None, skipped.get("message", "") or ""
    return TestOutcome.PASSED, None, ""
