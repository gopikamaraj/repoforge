"""JUnit parsing: anything untrustworthy must raise, never degrade into a pass."""

import pytest

from repoforge.core.enums import FailureClass, TestOutcome
from repoforge.runner.junit import InvalidResultError, classify_failure, parse_junit

SUITE = """<?xml version="1.0" encoding="utf-8"?><testsuites><testsuite name="pytest" tests="{n}">{body}</testsuite></testsuites>"""


def suite(body: str, n: int = 1) -> bytes:
    return SUITE.format(body=body, n=n).encode()


def test_parses_pass_fail_error_skip():
    xml = suite(
        '<testcase classname="t.test_a" name="test_ok"/>'
        '<testcase classname="t.test_a" name="test_bad"><failure message="assert 1 == 2">AssertionError</failure></testcase>'
        '<testcase classname="t.test_a" name="test_err"><error message="boom">RuntimeError</error></testcase>'
        '<testcase classname="t.test_a" name="test_skip"><skipped message="why"/></testcase>',
        4,
    )
    parsed = parse_junit(xml)
    outcomes = {t.identity: t.outcome for t in parsed.tests}
    assert outcomes == {
        "t.test_a::test_ok": TestOutcome.PASSED, "t.test_a::test_bad": TestOutcome.FAILED,
        "t.test_a::test_err": TestOutcome.ERROR, "t.test_a::test_skip": TestOutcome.SKIPPED,
    }


def test_xfail_is_skipped_not_passed():
    xml = suite('<testcase classname="t" name="test_x"><skipped type="pytest.xfail" message="xfail"/></testcase>')
    assert parse_junit(xml).tests[0].outcome is TestOutcome.SKIPPED


@pytest.mark.parametrize("data", [None, b"", b"   ", b"not xml", b"<testsuites><testsuite></testsuite></testsuites>",
                                  b"<html></html>", b"<testsuites><testsuite><testcase classname='a'/></testsuite></testsuites>"])
def test_untrustworthy_input_raises(data):
    with pytest.raises(InvalidResultError):
        parse_junit(data)


def test_entity_expansion_is_rejected_before_parsing():
    bomb = b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;&a;&a;">]><testsuites><testsuite><testcase name="&b;"/></testsuite></testsuites>'
    with pytest.raises(InvalidResultError, match="DOCTYPE"):
        parse_junit(bomb)


def test_oversized_input_is_rejected(monkeypatch):
    monkeypatch.setattr("repoforge.runner.junit.MAX_JUNIT_BYTES", 100)
    with pytest.raises(InvalidResultError, match="exceeds"):
        parse_junit(suite('<testcase classname="t" name="test_a"/>' * 10))


def test_duplicate_identities_are_flagged_not_merged():
    xml = suite('<testcase classname="t" name="test_a"/><testcase classname="t" name="test_a"><failure message="x"/></testcase>', 2)
    assert parse_junit(xml).ambiguous_identities == ["t::test_a"]


def test_collection_error_is_kept_separately():
    xml = suite('<testcase classname="" name=""><error message="collection failure">ImportError: cannot import name multiply</error></testcase>')
    parsed = parse_junit(xml)
    assert not parsed.tests and len(parsed.collection_errors) == 1
    assert parsed.collection_errors[0].failure_class is FailureClass.MISSING_API


@pytest.mark.parametrize("text,expected", [
    ("AssertionError: assert 7 == 12", FailureClass.ASSERTION),
    ("AttributeError: module 'calculator' has no attribute 'multiply'", FailureClass.MISSING_API),
    ("ImportError: cannot import name 'multiply'", FailureClass.MISSING_API),
    ("NameError: name 'x' is not defined", FailureClass.MISSING_API),
    ("SyntaxError: invalid syntax", FailureClass.INVALID_TEST),
    ("fixture 'db' not found", FailureClass.INVALID_TEST),
    ("ZeroDivisionError: division by zero", FailureClass.OTHER),
    ("TypeError: Parameter.__init__() got an unexpected keyword argument 'conflicts_with'", FailureClass.MISSING_API),
    ("TypeError: f() takes 1 positional argument but 2 were given", FailureClass.MISSING_API),
    ("TypeError: unsupported operand type(s) for +: 'int' and 'str'", FailureClass.OTHER),
    # pytest.raises / pytest.warns that did not trigger: wrong behaviour, not a crash.
    ("Failed: DID NOT RAISE <class 'click.exceptions.BadParameter'>", FailureClass.ASSERTION),
    ("Failed: DID NOT WARN. No warnings of type (<class 'UserWarning'>,) were emitted.", FailureClass.ASSERTION),
    ("Failed: Timeout >10.0s", FailureClass.OTHER),
])
def test_failure_classification(text, expected):
    assert classify_failure(text) is expected
