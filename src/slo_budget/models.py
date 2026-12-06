"""Configuration and domain models."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .durations import parse_duration

_NAME_CHARS = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-")


class ConfigError(ValueError):
    """Raised when configuration values are invalid."""


class RuleError(ValueError):
    """Raised when a rule string is invalid."""


@dataclass(frozen=True)
class Rule:
    """A multiwindow multi-burn-rate alert rule."""

    name: str
    severity: str
    burn: float
    long_seconds: int
    short_seconds: int

    def validate(self) -> None:
        for label, value in (("name", self.name), ("severity", self.severity)):
            if not value or any(ch not in _NAME_CHARS for ch in value):
                raise RuleError(
                    f"Invalid {label} {value!r}: use only letters, digits, '_' and '-'."
                )
        if not (self.burn > 0):
            raise RuleError(f"Rule {self.name!r}: burn must be greater than zero.")
        if self.long_seconds <= self.short_seconds:
            raise RuleError(
                f"Rule {self.name!r}: long window must be larger than short window."
            )


@dataclass
class Config:
    """Analysis configuration."""

    objective: float = 0.999
    period: int = 30 * 86400
    interval: Optional[int] = None
    as_of: Optional[int] = None
    rules: list[Rule] = field(default_factory=lambda: default_policy())
    projection_window: int = 6 * 3600
    top: int = 10

    def validate(self) -> None:
        if not (0.0 < self.objective < 1.0):
            raise ConfigError("objective must be between 0 and 1 (exclusive), e.g. 0.999.")
        if self.interval is not None:
            iv = self.interval
            if iv < 60 or iv > 86400 or 86400 % iv != 0:
                raise ConfigError(
                    "interval must be a whole number of seconds between 60 and 86400 "
                    "that divides 86400 evenly."
                )
        if self.period <= 0:
            raise ConfigError("period must be a positive duration.")
        if self.projection_window <= 0:
            raise ConfigError("projection window must be a positive duration.")
        names: set[str] = set()
        for rule in self.rules:
            rule.validate()
            if rule.name in names:
                raise RuleError(f"Duplicate rule name {rule.name!r}.")
            names.add(rule.name)


def default_policy() -> list[Rule]:
    """Return the default Google SRE multiwindow burn-rate policy."""
    return [
        Rule("page-fast", "page", 14.4, 3600, 300),
        Rule("page-slow", "page", 6.0, 21600, 1800),
        Rule("ticket", "ticket", 1.0, 259200, 21600),
    ]


def parse_rule(text: str) -> Rule:
    """Parse ``NAME:SEVERITY:BURN:LONG:SHORT`` into a Rule."""
    parts = text.split(":")
    if len(parts) != 5:
        raise RuleError(
            f"Malformed rule {text!r}: expected NAME:SEVERITY:BURN:LONG:SHORT "
            "(e.g. fast:page:14.4:1h:5m)."
        )
    name, severity, burn_s, long_s, short_s = parts
    try:
        burn = float(burn_s)
    except ValueError as exc:
        raise RuleError(f"Rule {name!r}: burn {burn_s!r} is not a number.") from exc
    rule = Rule(name, severity, burn, parse_duration(long_s), parse_duration(short_s))
    rule.validate()
    return rule
