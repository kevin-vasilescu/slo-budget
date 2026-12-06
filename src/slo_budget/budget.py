"""Closed-form error-budget math."""
from __future__ import annotations

from typing import Optional

from .durations import parse_duration
from .models import Rule

TOL_RATIO = 1e-12


def allowed_bad_fraction(objective: float) -> float:
    """Return the fraction of bad events the objective allows."""
    return 1.0 - objective


def allowed_downtime_seconds(objective: float, period_seconds: float) -> float:
    """Return allowed downtime in seconds over ``period_seconds``."""
    return (1.0 - objective) * period_seconds


def threshold_ratio(rule: Rule, objective: float) -> float:
    """Return the error ratio at which ``rule`` starts firing."""
    return rule.burn * (1.0 - objective)


def budget_consumed_at_detection(rule: Rule, period_seconds: float) -> float:
    """Return the share of the period budget consumed when the rule fires."""
    return rule.burn * rule.long_seconds / period_seconds


def hours_to_exhaust(burn: float, period_seconds: float) -> float:
    """Return hours until the budget is exhausted at a constant burn."""
    return (period_seconds / 3600.0) / burn


def detection_time_seconds(
    rule: Rule, error_ratio: float, objective: float
) -> Optional[float]:
    """Return seconds until ``rule`` fires for a step to ``error_ratio``."""
    thr = threshold_ratio(rule, objective)
    if error_ratio < thr - TOL_RATIO:
        return None
    return rule.long_seconds * thr / error_ratio


def time_to_exhaustion_hours(
    remaining_fraction: float, burn: Optional[float], period_seconds: float
) -> Optional[float]:
    """Return hours until exhaustion given the remaining budget and burn."""
    if remaining_fraction <= 1e-9:
        return 0.0
    if burn is None or burn <= 0:
        return None
    return remaining_fraction * (period_seconds / 3600.0) / burn
