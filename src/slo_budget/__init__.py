"""slo-budget: SLO compliance, error-budget and burn-rate analysis."""
from .analysis import SloResult, analyze
from .budget import (
    allowed_bad_fraction,
    allowed_downtime_seconds,
    budget_consumed_at_detection,
    detection_time_seconds,
    hours_to_exhaust,
    threshold_ratio,
    time_to_exhaustion_hours,
)
from .compose import compose_parallel, compose_serial, required_serial_availability
from .durations import format_duration, parse_duration
from .io import load_events
from .models import Config, Rule, default_policy, parse_rule
from .promrules import prometheus_rules
from .windows import rolling_sum

__version__ = "0.1.0"

__all__ = [
    "load_events", "analyze", "SloResult", "Config", "Rule", "default_policy",
    "parse_duration", "format_duration", "allowed_downtime_seconds",
    "detection_time_seconds", "time_to_exhaustion_hours", "rolling_sum",
    "allowed_bad_fraction", "budget_consumed_at_detection", "hours_to_exhaust",
    "threshold_ratio", "parse_rule", "compose_serial", "compose_parallel",
    "required_serial_availability", "prometheus_rules",
]
