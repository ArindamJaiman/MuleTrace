"""Single source of truth for MuleTrace operational risk policy and score thresholds.

Both runtime scoring (`scoring.py`) and evaluation (`evaluation.py`) import these
functions so alert decisions can never diverge between production UI and metrics.
"""

from __future__ import annotations

from dataclasses import dataclass

from .schemas import RiskLevel

POLICY_VERSION = "v2.0"

# Official signal family point caps
MAX_PASS_THROUGH = 30.0
MAX_NETWORK = 25.0
MAX_CONCENTRATION = 20.0
MAX_VELOCITY = 15.0
MAX_CROSS_BANK = 10.0
MAX_MERCHANT_REDUCTION = 20.0

# Operational high-priority policy (frozen from eval_dev calibration)
OPERATIONAL_HIGH_THRESHOLD = 65.0
OPERATIONAL_MONITOR_THRESHOLD = 35.0
MIN_INDEPENDENT_FAMILIES_HIGH = 2
MIN_FAMILY_STRENGTH_FOR_GATE = 0.25

# Historical score-only threshold experiment default (no family gate)
SCORE_EXPERIMENT_DEFAULT_THRESHOLD = 55.0

RISK_FAMILIES = ("pass_through", "network_structure", "concentration", "velocity", "cross_bank")


@dataclass(frozen=True)
class PolicyDecision:
    level: RiskLevel
    is_high_alert: bool
    capped_single_family: bool


def classify_risk(
    score: float,
    independent_families: int,
    high_threshold: float = OPERATIONAL_HIGH_THRESHOLD,
    monitor_threshold: float = OPERATIONAL_MONITOR_THRESHOLD,
    require_multi_family_gate: bool = True,
) -> PolicyDecision:
    """Shared classification function used identically by scoring and evaluation."""
    if score >= high_threshold:
        if require_multi_family_gate and independent_families < MIN_INDEPENDENT_FAMILIES_HIGH:
            return PolicyDecision(level="monitor", is_high_alert=False, capped_single_family=True)
        return PolicyDecision(level="high", is_high_alert=True, capped_single_family=False)
    if score >= monitor_threshold:
        return PolicyDecision(level="monitor", is_high_alert=False, capped_single_family=False)
    return PolicyDecision(level="low", is_high_alert=False, capped_single_family=False)
