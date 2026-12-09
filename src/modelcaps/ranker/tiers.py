"""Frozen-cutoff S/A/B/C tiering, eligible-leader S-promotion, and model confidence rules."""

from __future__ import annotations

import math

from modelcaps.schema import Confidence, ScopeCalibration, Tier

_Z_90 = 1.645
_GLOBAL_MAX_HW = 6.0
_GLOBAL_MIN_UNSAT = 4
_DOMAIN_MAX_HW = 8.0
_DOMAIN_MIN_UNSAT = 2
_LEADER_MAX_MARGIN = 4.0


def assign_model_confidence(global_se: float | None, global_n_unsat: int) -> Confidence:
    """Assign model-level confidence from global scope SE and unsaturated observation count."""
    if (
        global_se is not None
        and math.isfinite(global_se)
        and global_se >= 0.0
        and global_n_unsat >= _GLOBAL_MIN_UNSAT
        and _Z_90 * global_se <= _GLOBAL_MAX_HW
    ):
        return "established"
    return "provisional"


def _eligible_leader(scope_cal: ScopeCalibration) -> tuple[float, float] | None:
    leader = scope_cal.leader
    if not isinstance(leader, dict):
        return None
    l_c = leader.get("c_hat")
    l_se = leader.get("se")
    l_unsat = leader.get("n_unsaturated")
    if l_c is None or l_se is None:
        return None
    if not (math.isfinite(l_c) and math.isfinite(l_se)) or l_se < 0.0:
        return None
    if _Z_90 * l_se > _DOMAIN_MAX_HW:
        return None
    if l_unsat is not None and int(l_unsat) < _DOMAIN_MIN_UNSAT:
        return None
    return float(l_c), float(l_se)


def assign_irt_tier(
    c_hat: float,
    se: float,
    n_unsat: int,
    scope_cal: ScopeCalibration,
) -> tuple[Tier, bool]:
    """Assign (tier, is_provisional) for a calibrated IRT domain using frozen cutoffs and leader CI."""
    if scope_cal.status != "calibrated" or scope_cal.cutoffs is None:
        raise ValueError(f"cannot assign IRT tier for uncalibrated scope {scope_cal.scope!r}")
    if not math.isfinite(c_hat):
        raise ValueError(f"c_hat must be finite, got {c_hat!r}")

    is_provisional = (
        n_unsat < _DOMAIN_MIN_UNSAT
        or not math.isfinite(se)
        or se < 0.0
        or _Z_90 * se > _DOMAIN_MAX_HW
    )

    cutoffs = scope_cal.cutoffs
    if c_hat >= cutoffs["S"]:
        return "S", is_provisional

    if not is_provisional and (leader := _eligible_leader(scope_cal)) is not None:
        l_c, l_se = leader
        if c_hat >= l_c - min(_Z_90 * l_se, _LEADER_MAX_MARGIN):
            return "S", False

    if c_hat >= cutoffs["A"]:
        return "A", is_provisional
    if c_hat >= cutoffs["B"]:
        return "B", is_provisional
    return "C", is_provisional
