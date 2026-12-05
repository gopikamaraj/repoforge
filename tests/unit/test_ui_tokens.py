"""WCAG AA contrast (4.5:1 for text) of the design tokens' text pairs, in light and dark."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

TOKENS = Path(__file__).resolve().parents[2] / "src" / "repoforge" / "ui" / "static" / "tokens.css"

# (text, background) pairs the pages actually use for text
PAIRS = [("--fg", "--bg"), ("--fg", "--surface"), ("--fg", "--surface-2"), ("--muted", "--bg"), ("--muted", "--surface"),
         ("--accent", "--bg"), ("--accent", "--surface"), ("--accent-strong", "--accent-soft"), ("--accent-ink", "--accent"),
         ("--pass", "--pass-soft"), ("--fail", "--fail-soft"), ("--warn", "--warn-soft"), ("--pending", "--pending-soft"),
         ("--pass", "--bg"), ("--fail", "--bg"), ("--bg", "--fg")]


def _block(css: str, selector_re: str) -> dict[str, str]:
    m = re.search(selector_re + r"\s*\{(.*?)\}", css, re.S | re.M)
    assert m, selector_re
    return dict(re.findall(r"(--[\w-]+):\s*(#[0-9a-fA-F]{6})", m.group(1)))


def _lum(hex_: str) -> float:
    rgb = [int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a: str, b: str) -> float:
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def themes() -> dict[str, dict[str, str]]:
    css = TOKENS.read_text(encoding="utf-8")
    light = _block(css, r"^:root")
    dark = {**light, **_block(css, r':root\[data-theme="dark"\]')}
    return {"light": light, "dark": dark}


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("fg,bg", PAIRS)
def test_text_pairs_meet_aa(theme, fg, bg):
    t = themes()[theme]
    ratio = contrast(t[fg], t[bg])
    assert ratio >= 4.5, f"{theme}: {fg} on {bg} = {ratio:.2f}"


def test_auto_dark_matches_forced_dark():
    css = TOKENS.read_text(encoding="utf-8")
    forced = _block(css, r':root\[data-theme="dark"\]')
    auto = _block(css, r':root:not\(\[data-theme="light"\]\)')
    assert forced == auto
