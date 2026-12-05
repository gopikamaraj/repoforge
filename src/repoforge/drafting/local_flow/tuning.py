"""Step 3c switches for the local flow. ``none`` is exactly Step 3b's behaviour, so before and after can be
compared on the same cells; ``cases`` switches on Stages 1-2 only (the ablation); ``all`` switches on 1-4.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from typing import Any


@dataclass(frozen=True)
class Tuning:
    profile: str = "none"
    # Stage 1: C3a call pattern + C3b JSON values; code renders the Python of every case
    structured_cases: bool = False
    # Stage 1.3: code derives boundary inputs (n-1, n+1, empty, one item); the model gives their results
    boundary_by_code: bool = False
    # Stage 2: duplicates dropped by code, pin check right after C3b with single-case repair, E3 replaces
    # a case once instead of failing the idea when a drop would break coverage or the 20% limit
    case_repair: bool = False
    # Stage 3: code writes the skeleton and the model only the body; best-of-N, repair from the best;
    # whitespace-visible feedback
    body_only_reference: bool = False
    reference_best_of: int = 3
    repair_from_best: bool = False
    visible_feedback: bool = False
    # Stage 4: bounded keep_alive on every request; thinking steps at a small temperature with a cap
    keep_alive: str | None = None
    think_temperature: float = 0.0
    think_cap_tokens: int | None = None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


_CASES = Tuning(profile="cases", structured_cases=True, boundary_by_code=True, case_repair=True)
PROFILES: dict[str, Tuning] = {
    "none": Tuning(),
    "cases": _CASES,
    "all": replace(_CASES, profile="all", body_only_reference=True, reference_best_of=6, repair_from_best=True,
                   visible_feedback=True, keep_alive="30m", think_temperature=0.2,
                   # B and C2 have 12,000 output tokens; the cap leaves about 1,500 for the answer. In Step 3b
                   # first tries that answered thought for up to ~11,400 tokens, so a lower cap cuts them off
                   think_cap_tokens=10500),
}


def tuning_for(profile: str, **overrides: Any) -> Tuning:
    if profile not in PROFILES:
        raise ValueError(f"unknown tuning profile {profile!r}; one of {sorted(PROFILES)}")
    t = PROFILES[profile]
    return replace(t, **{k: v for k, v in overrides.items() if v is not None})
