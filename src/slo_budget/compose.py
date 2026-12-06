"""Availability composition helpers."""
from __future__ import annotations


def compose_serial(availabilities: list[float]) -> float:
    """Return the availability of components in series (product)."""
    result = 1.0
    for a in availabilities:
        if not (0.0 <= a <= 1.0):
            raise ValueError("Each availability must be between 0 and 1.")
        result *= a
    return result


def compose_parallel(availabilities: list[float]) -> float:
    """Return the availability of components in parallel (1 - product of failures)."""
    result = 1.0
    for a in availabilities:
        if not (0.0 <= a <= 1.0):
            raise ValueError("Each availability must be between 0 and 1.")
        result *= (1.0 - a)
    return 1.0 - result


def required_serial_availability(target: float, n: int) -> float:
    """Return the per-dependency availability for n equal serial components."""
    if not (0.0 < target <= 1.0):
        raise ValueError("target must be in (0, 1].")
    if n < 1:
        raise ValueError("n must be >= 1.")
    return target ** (1.0 / n)
