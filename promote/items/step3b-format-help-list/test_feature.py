"""Feature tests rendered by RepoForge from the contract's cases: Add click.format_help_list for bulleted lists."""

import re

import pytest

import click
from click.testing import CliRunner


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


@rule("R1", "normal", "R1-normal-1")
@own_streams
def test_r1_normal_1():
    # Standard usage with a custom bullet character.
    items = ['a', 'b']
    actual = (click.format_help_list(items, bullet='*'))
    expected = '* a\n* b'
    assert actual == expected, f"expected {expected!r}, got {actual!r}"


@rule("R1", "boundary", "R1-boundary-1")
@own_streams
def test_r1_boundary_1():
    # Single item list should not have a trailing newline if it's the only item (based on rule R1 logic).
    items = ['a']
    actual = (click.format_help_list(items, bullet='*'))
    expected = '* a'
    assert actual == expected, f"expected {expected!r}, got {actual!r}"


@rule("R1", "interaction", "R1-interaction-1")
@own_streams
def test_r1_interaction_1():
    # Interaction between R1 (bulleting) and R2 (wrapping/indentation) to ensure subsequent lines are indented correctly.
    items = ['a long item']
    actual = (click.format_help_list(items, bullet='-', indent=2, width=10))
    expected = '- a long\n-  item'
    assert actual == expected, f"expected {expected!r}, got {actual!r}"


@rule("R2", "normal", "R2-normal-1")
@own_streams
def test_r2_normal_1():
    # Verifies that a long item is wrapped and subsequent lines are indented by the specified amount after the bullet.
    items = ['a long item']
    bullet = '-'
    indent = 2
    width = 10
    actual = (click.format_help_list(items, bullet=bullet, indent=indent, width=width))
    expected = '- a long\n-  item'
    assert actual == expected, f"expected {expected!r}, got {actual!r}"


@rule("R2", "boundary", "R2-boundary-1")
@own_streams
def test_r2_boundary_1():
    # Verifies behavior when the item fits within the width without needing a wrap.
    items = ['item']
    bullet = '-'
    indent = 2
    width = 10
    actual = (click.format_help_list(items, bullet=bullet, indent=indent, width=width))
    expected = '- item'
    assert actual == expected, f"expected {expected!r}, got {actual!r}"


@rule("R2", "interaction", "R2-interaction-1")
@own_streams
def test_r2_interaction_1():
    # Interacts with R1 (bullet usage) and R2 (indentation/wrapping) by using a different bullet and a larger indent to ensure
    items = ['line one line two']
    bullet = '*'
    indent = 3
    width = 12
    actual = (click.format_help_list(items, bullet=bullet, indent=indent, width=width))
    expected = '* line one\n*   line two'
    assert actual == expected, f"expected {expected!r}, got {actual!r}"
