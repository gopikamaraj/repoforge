"""Verdict precedence (Master section 7). Pure function of gate results; no I/O, easy to test exhaustively.

1. Integrity violation                      -> BLOCKED
2. Infrastructure prevents trusted run      -> BLOCKED
3. Repeated inconsistent results            -> FLAKY
4. Mandatory evidence missing               -> UNVERIFIED
5. Mandatory behavioural check fails        -> FAIL
6. All mandatory gates pass                 -> PASS

A SKIPPED mandatory gate is missing evidence, so it can never produce PASS. Non-mandatory SKIPPED gates are
reported but do not block a PASS.
"""

from __future__ import annotations

from collections.abc import Sequence

from repoforge.core.enums import GateStatus, ResultErrorKind, Verdict
from repoforge.verification.models import GateResult


def decide(gates: Sequence[GateResult]) -> tuple[Verdict, str]:
    mandatory = [g for g in gates if g.mandatory]
    if not mandatory:
        return Verdict.UNVERIFIED, "no mandatory gate was evaluated"

    for g in gates:
        if g.status is GateStatus.BLOCKED and g.error_kind is ResultErrorKind.INTEGRITY:
            return Verdict.BLOCKED, f"{g.gate.value} {g.name}: integrity violation: {g.reason}"
    for g in gates:
        if g.status is GateStatus.BLOCKED:
            return Verdict.BLOCKED, f"{g.gate.value} {g.name}: {g.reason}"
    for g in mandatory:
        if g.status is GateStatus.FLAKY:
            return Verdict.FLAKY, f"{g.gate.value} {g.name}: {g.reason}"
    for g in mandatory:
        if g.status in (GateStatus.UNVERIFIED, GateStatus.SKIPPED):
            return Verdict.UNVERIFIED, f"{g.gate.value} {g.name}: {g.reason or g.status.value.lower()}"
    for g in mandatory:
        if g.status is GateStatus.FAIL:
            return Verdict.FAIL, f"{g.gate.value} {g.name}: {g.reason}"
    if all(g.status is GateStatus.PASS for g in mandatory):
        return Verdict.PASS, "all mandatory gates passed"
    return Verdict.UNVERIFIED, "gate statuses did not resolve to a verdict"  # unreachable guard: never PASS by default
