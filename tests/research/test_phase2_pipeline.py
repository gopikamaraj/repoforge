"""Phase 2 Stage 2.4: the mutant-equivalence filter and the test renderer use the same case derivers for every rule
kind (invocation, declaration, help), so a filter can never be stricter than the tests (Phase 1 surprise 2)."""

from __future__ import annotations

from pathlib import Path

import pytest

from repoforge.adapters.click_bindings.tests_render import render_module
from repoforge.ir import load_feature
from repoforge.synth import cases as derivers
from repoforge.synth.mutants import equivalent

ROOT = Path(__file__).resolve().parents[2]
SPECS = sorted((ROOT / "specs" / "click").rglob("*.ir.yaml"))
# One spec per observation kind (help records, a declaration check, guards from new API keywords).
COVERING = [ROOT / "specs/click/new-p1/option-example.ir.yaml", ROOT / "specs/click/new-p1/env-presence.ir.yaml",
            ROOT / "specs/click/new/max-uses.ir.yaml"]


def _spy(monkeypatch: pytest.MonkeyPatch) -> dict[str, list[str]]:
    calls: dict[str, list[str]] = {}
    for kind, name in derivers.OBSERVERS.items():
        real = getattr(derivers, name)

        def spy(feature, real=real, kind=kind):  # noqa: ANN001, ANN202
            calls.setdefault(kind, []).append(feature.id)
            return real(feature)

        monkeypatch.setattr(derivers, name, spy)
    return calls


def test_every_observation_kind_has_a_deriver():
    assert set(derivers.OBSERVERS) == {"invocation", "declaration", "help"}
    for kind in derivers.OBSERVERS:
        assert callable(derivers.deriver(kind))


@pytest.mark.parametrize("spec", COVERING, ids=lambda p: p.stem)
def test_renderer_and_filter_consult_the_same_derivers(spec, monkeypatch):
    f = load_feature(spec)
    calls = _spy(monkeypatch)
    render_module(f, derivers.deriver("invocation")(f), [])
    rendered = {k for k in calls}
    calls.clear()
    equivalent(f, f, random_rows=5)
    filtered = {k for k in calls}
    assert rendered == filtered == set(derivers.OBSERVERS)


@pytest.mark.parametrize("spec", SPECS, ids=lambda p: f"{p.parent.name}/{p.stem}")
def test_filter_compares_at_least_every_rendered_observation(spec):
    """For an unchanged feature the filter walks every case; it must have compared at least as many observations of
    each kind as the renderer turns into tests (guards included)."""
    f = load_feature(spec)
    inv = derivers.deriver("invocation")(f)
    rendered = {"invocation": sum(not c.plain for c in inv), "guard": sum(c.plain for c in inv),
                "declaration": len(derivers.deriver("declaration")(f)), "help": len(derivers.deriver("help")(f))}
    res = equivalent(f, f, random_rows=0)
    assert res["equivalent"]
    for kind, n in rendered.items():
        assert res["by_kind"][kind] >= n, (kind, res["by_kind"], rendered)
