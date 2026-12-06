"""Duration parsing and formatting."""
from __future__ import annotations

_UNIT_SECONDS = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}


class DurationError(ValueError):
    """Raised when a duration string is invalid."""


def parse_duration(text: str) -> int:
    """Parse a duration like ``90s`` or ``3d`` into whole seconds."""
    if not text:
        raise DurationError("Duration must not be empty (use e.g. 30s, 5m, 6h, 3d, 1w).")
    unit = text[-1]
    if unit not in _UNIT_SECONDS:
        raise DurationError(
            f"Invalid duration {text!r}: missing or unknown unit "
            "(use s, m, h, d, or w, e.g. 30s, 5m, 6h, 3d, 1w)."
        )
    number = text[:-1]
    if not number.isdigit():
        raise DurationError(
            f"Invalid duration {text!r}: expected a whole positive number followed "
            "by a unit (compound, fractional, negative, and zero forms are not allowed)."
        )
    value = int(number)
    if value <= 0:
        raise DurationError(f"Invalid duration {text!r}: value must be greater than zero.")
    return value * _UNIT_SECONDS[unit]


def format_duration(seconds: int) -> str:
    """Format seconds as the largest exact PromQL unit (e.g. 5400 -> ``90m``)."""
    if seconds <= 0:
        raise DurationError("Duration seconds must be positive.")
    for unit, size in (("d", 86400), ("h", 3600), ("m", 60), ("s", 1)):
        if seconds % size == 0:
            return f"{seconds // size}{unit}"
    return f"{seconds}s"


def prom_duration(seconds: int) -> str:
    """Alias used when rendering PromQL ranges."""
    return format_duration(seconds)


def humanize_duration(seconds: float) -> str:
    """Render seconds as a human readable string like ``43 min 12 s``."""
    total = int(round(seconds))
    days, rem = divmod(total, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)
    parts = []
    if days:
        parts.append(f"{days} day" + ("s" if days != 1 else ""))
    if hours:
        parts.append(f"{hours} h")
    if minutes:
        parts.append(f"{minutes} min")
    if secs or not parts:
        parts.append(f"{secs} s")
    return " ".join(parts)
