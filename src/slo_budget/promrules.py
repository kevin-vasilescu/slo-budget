"""Prometheus multiwindow multi-burn-rate alert rule generation."""
from __future__ import annotations

from typing import Optional

from .durations import prom_duration
from .models import Rule

_ALLOWED = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-")


def _check_name(name: str, label: str) -> None:
    if not name or any(ch not in _ALLOWED for ch in name):
        raise ValueError(f"Invalid {label} {name!r}: use only letters, digits, '_' and '-'.")


def prometheus_rules(
    slo_name: str,
    objective: float,
    rules: list[Rule],
    error_ratio_expr: str,
    period_seconds: float,
    for_seconds: Optional[int] = None,
) -> str:
    """Render deterministic Prometheus YAML for the given rules."""
    _check_name(slo_name, "slo_name")
    if "{window}" not in error_ratio_expr:
        raise ValueError("error_ratio_expr must contain the literal token {window}.")
    budget = 1.0 - objective
    lines = ["groups:", f"  - name: slo-{slo_name}-burn", "    rules:"]
    for rule in rules:
        alert = f"SLOBurn_{slo_name}_{rule.name}"
        alert = "".join(ch if ch.isalnum() or ch == "_" else "_" for ch in alert)
        long_expr = error_ratio_expr.replace("{window}", prom_duration(rule.long_seconds))
        short_expr = error_ratio_expr.replace("{window}", prom_duration(rule.short_seconds))
        pct = rule.burn * rule.long_seconds / period_seconds * 100.0
        lines.append(f"      - alert: {alert}")
        lines.append("        expr: |")
        lines.append("          (")
        lines.append(f"            {long_expr}")
        lines.append(f"              > ({rule.burn:.12g} * {budget:.12g})")
        lines.append("          )")
        lines.append("          and")
        lines.append("          (")
        lines.append(f"            {short_expr}")
        lines.append(f"              > ({rule.burn:.12g} * {budget:.12g})")
        lines.append("          )")
        if for_seconds is not None:
            lines.append(f"        for: {prom_duration(for_seconds)}")
        lines.append("        labels:")
        lines.append(f"          severity: {rule.severity}")
        lines.append(f"          slo: {slo_name}")
        lines.append("        annotations:")
        lines.append(
            f'          summary: "SLO {slo_name}: error budget burning at '
            f'{rule.burn:.12g}x over {prom_duration(rule.long_seconds)} and '
            f'{prom_duration(rule.short_seconds)} ({pct:.6g}% of the budget)"'
        )
    return "\n".join(lines) + "\n"
