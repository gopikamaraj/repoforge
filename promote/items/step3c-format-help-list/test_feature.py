"""Feature tests rendered by RepoForge from the contract's cases: Add click.formatting.format_help_list for bulleted help text."""

import re

import pytest

import click
from click.testing import CliRunner
import click.formatting


def rule(rule_id, kind, case_id=None):
    """RepoForge coverage tag: the rule, case kind and case id this test pins (checked statically)."""

    def tag(fn):
        fn.repoforge_rules = getattr(fn, "repoforge_rules", ()) + ((rule_id, kind, case_id),)
        return fn

    return tag


def own_streams(fn):
    """Run the case with its own stdin/stdout/stderr, so a case that closes a standard stream cannot
    close pytest's capture (seen: open_file('-') closing sys.stdout failed every later test). A decorator,
    not a fixture: pytest's capture resets sys.stdout at the start of each test call."""
    import functools
    import io
    import sys

    @functools.wraps(fn)
    def run(*args, **kwargs):
        saved = sys.stdin, sys.stdout, sys.stderr
        sys.stdin, sys.stdout, sys.stderr = (io.TextIOWrapper(io.BytesIO(), encoding="utf-8") for _ in range(3))
        try:
            return fn(*args, **kwargs)
        finally:
            sys.stdin, sys.stdout, sys.stderr = saved

    return run


def json_like(value):
    """For cases whose expected value was written as JSON: JSON has lists but no tuples, so a returned
    tuple is compared as a list (recursively)."""
    if isinstance(value, (list, tuple)):
        return [json_like(v) for v in value]
    if isinstance(value, dict):
        return {k: json_like(v) for k, v in value.items()}
    return value


@rule("R1", "normal", "R1-normal-1")
@own_streams
def test_r1_normal_1():
    # A long string is wrapped with the bullet and subsequent lines indented by two spaces as per R1.
    actual = json_like(click.formatting.format_help_list(['a very long string that exceeds the width'], width=10, bullet='-'))
    expected = '- a very\n  long\n  string\n  that\n  exceeds\n  the\n  width'
    assert actual == expected, f"expected {expected!r}, got {actual!r}"


@rule("R1", "boundary", "R1-boundary-1")
@own_streams
def test_r1_boundary_1():
    # Strings that fit within the width do not wrap and use the specified bullet.
    actual = json_like(click.formatting.format_help_list(['short', 'medium length'], width=78, bullet='*'))
    expected = '* short\n* medium length'
    assert actual == expected, f"expected {expected!r}, got {actual!r}"


@rule("R1", "interaction", "R1-interaction-1")
@own_streams
def test_r1_interaction_1():
    # Testing multiple items with a custom bullet and large width (interaction between bullet application and list processing)
    actual = json_like(click.formatting.format_help_list(['item 1', 'item 2'], width=100, bullet='+'))
    expected = '+ item 1\n+ item 2'
    assert actual == expected, f"expected {expected!r}, got {actual!r}"


@rule("R1", "boundary", "R1-boundary-2")
@own_streams
def test_r1_boundary_2():
    # boundary input chosen by code
    actual = json_like(click.formatting.format_help_list(['a very long string that exceeds the width'], width=9, bullet='-'))
    expected = '- a very\n  long\n  string\n  that\n  exceeds\n  the\n  width'
    assert actual == expected, f"expected {expected!r}, got {actual!r}"


@rule("R1", "boundary", "R1-boundary-4")
@own_streams
def test_r1_boundary_4():
    # boundary input chosen by code
    actual = json_like(click.formatting.format_help_list([], width=10, bullet='-'))
    expected = ''
    assert actual == expected, f"expected {expected!r}, got {actual!r}"


@rule("R2", "normal", "R2-normal-1")
@own_streams
def test_r2_normal_1():
    actual = json_like(click.formatting.format_help_list(items=['short', 'medium length'], width=78, bullet='*'))
    expected = '* short\n* medium length'
    assert actual == expected, f"expected {expected!r}, got {actual!r}"


@rule("R2", "interaction", "R2-interaction-1")
@own_streams
def test_r2_interaction_1():
    # Tests wrapping of a long item with a custom bullet and ensures subsequent lines are indented by two spaces.
    actual = json_like(click.formatting.format_help_list(items=['item one continued', 'item two'], width=13, bullet='+'))
    expected = '+ item one\n  continued\n+ item two'
    assert actual == expected, f"expected {expected!r}, got {actual!r}"


@rule("R2", "boundary", "R2-boundary-2")
@own_streams
def test_r2_boundary_2():
    # boundary input chosen by code
    actual = json_like(click.formatting.format_help_list(items=['short', 'medium length'], width=77, bullet='*'))
    expected = '* short\n* medium length'
    assert actual == expected, f"expected {expected!r}, got {actual!r}"


@rule("R2", "boundary", "R2-boundary-3")
@own_streams
def test_r2_boundary_3():
    # boundary input chosen by code
    actual = json_like(click.formatting.format_help_list(items=['short', 'medium length'], width=79, bullet='*'))
    expected = '* short\n* medium length'
    assert actual == expected, f"expected {expected!r}, got {actual!r}"


@rule("R2", "boundary", "R2-boundary-4")
@own_streams
def test_r2_boundary_4():
    # boundary input chosen by code
    actual = json_like(click.formatting.format_help_list(items=[], width=78, bullet='*'))
    expected = ''
    assert actual == expected, f"expected {expected!r}, got {actual!r}"
