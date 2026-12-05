"""Verdict precedence (Master section 7), exhaustively."""

import itertools

import pytest

from repoforge.core.enums import GateId, GateStatus, ResultErrorKind, Verdict
from repoforge.verification.models import GateResult
from repoforge.verification.verdict import decide

GATES = [GateId.G0, GateId.G1, GateId.G2, GateId.G3]


def gate(gid, status, mandatory=True, kind=None):
    return GateResult(gate=gid, name=gid.value, status=status, mandatory=mandatory, reason="r", error_kind=kind)


def test_all_pass():
    assert decide([gate(g, GateStatus.PASS) for g in GATES])[0] is Verdict.PASS


def test_no_gates_is_never_pass():
    assert decide([])[0] is Verdict.UNVERIFIED


def test_only_non_mandatory_gates_is_never_pass():
    assert decide([gate(GateId.G4, GateStatus.PASS, mandatory=False)])[0] is Verdict.UNVERIFIED


def test_skipped_mandatory_gate_is_never_pass():
    gates = [gate(GateId.G0, GateStatus.PASS), gate(GateId.G2, GateStatus.SKIPPED)]
    assert decide(gates)[0] is Verdict.UNVERIFIED


def test_skipped_non_mandatory_gate_does_not_block_pass():
    gates = [gate(GateId.G0, GateStatus.PASS), gate(GateId.G4, GateStatus.SKIPPED, mandatory=False)]
    assert decide(gates)[0] is Verdict.PASS


@pytest.mark.parametrize("others", [GateStatus.PASS, GateStatus.FAIL, GateStatus.UNVERIFIED, GateStatus.FLAKY])
def test_blocked_beats_everything(others):
    assert decide([gate(GateId.G0, GateStatus.BLOCKED), gate(GateId.G2, others)])[0] is Verdict.BLOCKED


def test_flaky_beats_unverified_and_fail():
    assert decide([gate(GateId.G2, GateStatus.FLAKY), gate(GateId.G3, GateStatus.UNVERIFIED)])[0] is Verdict.FLAKY
    assert decide([gate(GateId.G2, GateStatus.FLAKY), gate(GateId.G3, GateStatus.FAIL)])[0] is Verdict.FLAKY


def test_unverified_beats_fail():
    assert decide([gate(GateId.G2, GateStatus.FAIL), gate(GateId.G3, GateStatus.UNVERIFIED)])[0] is Verdict.UNVERIFIED


def test_fail_beats_pass():
    assert decide([gate(GateId.G2, GateStatus.FAIL), gate(GateId.G3, GateStatus.PASS)])[0] is Verdict.FAIL


def test_integrity_block_is_labelled_as_integrity():
    verdict, reason = decide([gate(GateId.G6, GateStatus.BLOCKED, kind=ResultErrorKind.INTEGRITY)])
    assert verdict is Verdict.BLOCKED and "integrity violation" in reason


def test_pass_requires_every_mandatory_gate_to_pass():
    """Exhaustive: over all status combinations of three mandatory gates, PASS appears only when all are PASS."""
    for combo in itertools.product(list(GateStatus), repeat=3):
        verdict, _ = decide([gate(g, s) for g, s in zip([GateId.G0, GateId.G2, GateId.G3], combo, strict=True)])
        assert (verdict is Verdict.PASS) == all(s is GateStatus.PASS for s in combo), combo
