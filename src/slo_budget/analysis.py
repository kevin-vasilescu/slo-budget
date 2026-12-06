"""End-to-end analysis pipeline."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

import numpy as np
from numpy.typing import NDArray

from . import budget as B
from .models import Config, Rule
from .windows import burn_rate, episodes_from_flags, fire_flags, rolling_sum, window_ratio


def fmt_time(epoch: int) -> str:
    return datetime.fromtimestamp(epoch, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class RuleStats:
    name: str
    severity: str
    burn: float
    long_seconds: int
    short_seconds: int
    threshold_ratio: float
    budget_consumed_at_detection: float
    hours_to_exhaust: float
    long_burn: Optional[float]
    short_burn: Optional[float]
    episodes: list[dict[str, Any]] = field(default_factory=list)
    firing_intervals: int = 0
    firing_minutes: float = 0.0
    first_fire: Optional[str] = None
    last_fire: Optional[str] = None
    currently_firing: bool = False
    single_error_trips_share: float = 0.0
    evaluated: bool = True


@dataclass
class SloResult:
    config: Config
    interval: int
    as_of: int
    times: list[int]
    total: NDArray[np.float64]
    bad: NDArray[np.float64]
    warnings: list[str]
    status: Optional[str]
    sli: Optional[float]
    budget_consumed: Optional[float]
    budget_remaining: Optional[float]
    period_complete: bool
    overall_sli: Optional[float]
    burn_rates: dict[str, Optional[float]]
    exhaustion_hours: Optional[float]
    rules: list[RuleStats]
    violations: list[dict[str, Any]]
    checkpoints: list[dict[str, Any]]
    daily: list[dict[str, Any]]
    kpi_total: float
    kpi_bad: float

    def summary(self) -> str:
        obj = self.config.objective * 100
        period_h = self.config.period / 3600.0
        label = f"{period_h/24:.0f}d" if period_h >= 24 else f"{period_h:.0f}h"
        if self.status is None:
            return f"As of {fmt_time(self.as_of)}, there is no traffic data to evaluate the SLO."
        st = self.status
        parts = [
            f"As of {fmt_time(self.as_of)}, the {label} SLO of {obj:.3f}% is {st}: "
            f"SLI {self.sli*100:.4f}%, {self.budget_consumed*100:.2f}% of the error budget "
            f"consumed ({self.budget_remaining*100:.2f}% remaining)."
        ]
        if self.budget_remaining is not None and self.budget_remaining <= 0:
            parts.append("The budget is already exhausted.")
        elif self.exhaustion_hours is None:
            parts.append("At the current burn rate no errors are draining the budget.")
        else:
            parts.append(
                f"At the current burn rate the budget lasts about "
                f"{self.exhaustion_hours:.1f} hours."
            )
        return " ".join(parts)

    def to_json(self) -> dict[str, Any]:
        return {
            "as_of": fmt_time(self.as_of),
            "interval_seconds": self.interval,
            "objective": self.config.objective,
            "status": self.status,
            "sli": round(self.sli, 6) if self.sli is not None else None,
            "budget_consumed": round(self.budget_consumed, 6) if self.budget_consumed is not None else None,
            "budget_remaining": round(self.budget_remaining, 6) if self.budget_remaining is not None else None,
            "overall_sli": round(self.overall_sli, 6) if self.overall_sli is not None else None,
            "warnings": self.warnings,
            "rules": [
                {
                    "name": r.name, "severity": r.severity, "burn": r.burn,
                    "long_seconds": r.long_seconds, "short_seconds": r.short_seconds,
                    "threshold_ratio": round(r.threshold_ratio, 6),
                    "episodes": len(r.episodes), "firing_intervals": r.firing_intervals,
                    "currently_firing": r.currently_firing,
                }
                for r in self.rules
            ],
            "violations": self.violations,
        }

    def to_markdown(self) -> str:
        lines = [f"# SLO report\n", f"- As of: {fmt_time(self.as_of)}",
                 f"- Objective: {self.config.objective}", f"- Status: {self.status}",
                 "", self.summary(), "", "## Rules", "",
                 "| Rule | Long burn | Short burn | Threshold | Episodes | Firing now |",
                 "|---|---|---|---|---|---|"]
        for r in self.rules:
            lb = f"{r.long_burn:.4g}" if r.long_burn is not None else "n/a"
            sb = f"{r.short_burn:.4g}" if r.short_burn is not None else "n/a"
            lines.append(f"| {r.name} | {lb} | {sb} | {r.threshold_ratio:.6g} | "
                         f"{len(r.episodes)} | {r.currently_firing} |")
        if self.violations:
            lines += ["", "## Violations", ""]
            for v in self.violations:
                lines.append(f"- {v['start']} to {v['end']} ({v['duration_minutes']:.0f} min)")
        return "\n".join(lines) + "\n"


def _grid(epochs, total, bad, interval_opt, cfg: Config, warnings):
    n = epochs.shape[0]
    if interval_opt is None:
        if n < 2:
            raise ValueError("Interval cannot be inferred from a single row; pass --interval.")
        diffs = np.diff(epochs)
        interval = int(diffs[diffs > 0].min())
    else:
        interval = interval_opt
    if interval < 60 or interval > 86400 or 86400 % interval != 0:
        raise ValueError("interval must be between 60 and 86400 seconds and divide 86400.")
    for i, t in enumerate(epochs):
        if int(t) % interval != 0:
            raise ValueError(f"Row {i + 2}: timestamp is not aligned to the {interval}s interval.")
    diffs = np.diff(epochs)
    for i, d in enumerate(diffs):
        if d % interval != 0:
            raise ValueError(f"Row {i + 3}: gap {d}s is not a multiple of the {interval}s interval.")
    first = int(epochs[0])
    last = int(epochs[-1])
    full = np.arange(first, last + interval, interval, dtype=np.int64)
    full_total = np.zeros(full.shape[0])
    full_bad = np.zeros(full.shape[0])
    idx = ((epochs - first) // interval).astype(int)
    full_total[idx] = total
    full_bad[idx] = bad
    missing = full.shape[0] - n
    if missing > 0:
        longest = int(np.max(np.diff(full[idx]))) // interval - 1 if missing else 0
        warnings.append(
            f"{missing} missing interval(s) were filled with zero counts "
            f"(longest gap {longest} interval(s))."
        )
    return full, full_total, full_bad, interval


def analyze(epochs, total, bad, config: Optional[Config] = None, interval=None) -> SloResult:
    cfg = config or Config()
    cfg.validate()
    warnings: list[str] = []
    full, tot, bd, interval = _grid(epochs, total, bad, interval or cfg.interval, cfg, warnings)
    if cfg.period % interval != 0:
        raise ValueError("period must be a multiple of the interval.")
    as_of = cfg.as_of if cfg.as_of is not None else int(full[-1]) + interval
    if as_of % interval != 0:
        raise ValueError("as_of must be on the interval grid.")
    keep = full + interval <= as_of
    dropped = int((~keep).sum())
    if dropped:
        warnings.append(f"{dropped} row(s) after as_of were dropped.")
    full, tot, bd = full[keep], tot[keep], bd[keep]
    n = full.shape[0]
    evals = full + interval
    K_p = cfg.period // interval

    def window_stats(window_idx):
        T = rolling_sum(tot, window_idx)
        Bb = rolling_sum(bd, window_idx)
        return T, Bb

    if n >= K_p:
        T, Bb = window_stats(K_p)
        Tp, Bp = T[-1], Bb[-1]
        complete = True
    else:
        Tp, Bp = float(tot.sum()), float(bd.sum())
        complete = False
        warnings.append("History is shorter than the period; status covers a partial period.")

    if Tp <= 0:
        status = None
        sli = None
        consumed = None
        remaining = None
    else:
        sli = 1.0 - Bp / Tp
        allowed = (1.0 - cfg.objective) * Tp
        consumed = Bp / allowed
        remaining = 1.0 - consumed
        status = "MET" if consumed <= 1.0 + 1e-9 else "BREACHED"

    overall_total = float(tot.sum())
    overall_bad = float(bd.sum())
    overall_sli = 1.0 - overall_bad / overall_total if overall_total > 0 else None

    windows: dict[int, Optional[float]] = {}
    for w in {cfg.period, cfg.projection_window}:
        windows[w] = None
    for r in cfg.rules:
        windows[r.long_seconds // interval] = None
        windows[r.short_seconds // interval] = None
    burn_rates: dict[str, Optional[float]] = {}
    for w in sorted(windows):
        if w > n or w <= 0:
            continue
        T, _ = window_stats(w)
        rr = window_ratio(tot, bd, w)
        if not np.isnan(rr[-1]):
            burn_rates[str(w)] = float(burn_rate(np.array([rr[-1]]), cfg.objective)[0])
        else:
            burn_rates[str(w)] = None
        windows[w] = burn_rates[str(w)]

    proj_k = cfg.projection_window // interval
    proj_burn = windows.get(proj_k)
    exhaustion = B.time_to_exhaustion_hours(remaining, proj_burn, cfg.period) if remaining is not None else None

    rule_stats: list[RuleStats] = []
    for rule in cfg.rules:
        K_l = rule.long_seconds // interval
        K_s = rule.short_seconds // interval
        thr = B.threshold_ratio(rule, cfg.objective)
        rs = RuleStats(
            name=rule.name, severity=rule.severity, burn=rule.burn,
            long_seconds=rule.long_seconds, short_seconds=rule.short_seconds,
            threshold_ratio=thr,
            budget_consumed_at_detection=B.budget_consumed_at_detection(rule, cfg.period),
            hours_to_exhaust=B.hours_to_exhaust(rule.burn, cfg.period),
            long_burn=windows.get(K_l), short_burn=windows.get(K_s),
        )
        if n < K_l:
            rs.evaluated = False
            warnings.append(f"Rule {rule.name!r} has insufficient history and was not evaluated.")
            rule_stats.append(rs)
            continue
        flags = fire_flags(tot, bd, K_l, K_s, cfg.objective, rule.burn)
        rs.firing_intervals = int(flags.sum())
        rs.firing_minutes = rs.firing_intervals * interval / 60.0
        rs.currently_firing = bool(flags[-1])
        long_r = window_ratio(tot, bd, K_l)
        for s, e in episodes_from_flags(flags):
            run_len = e - s + 1
            peak = float(np.nanmax(burn_rate(long_r[s:e + 1], cfg.objective)))
            budget_at_first = None
            i0 = s
            if i0 + 1 >= K_p:
                T0, B0 = window_stats(K_p)
                tt = T0[i0]
                bb = B0[i0]
                if tt > 0:
                    budget_at_first = float(bb / ((1 - cfg.objective) * tt))
            rs.episodes.append({
                "rule": rule.name, "severity": rule.severity,
                "start": fmt_time(int(evals[s])), "end": fmt_time(int(evals[e])),
                "duration_minutes": run_len * interval / 60.0,
                "peak_long_burn": round(peak, 6),
                "budget_at_first_fire": round(budget_at_first, 6) if budget_at_first is not None else None,
            })
        if rs.episodes:
            rs.first_fire = rs.episodes[0]["start"]
            rs.last_fire = fmt_time(int(evals[int(np.where(flags)[0][-1])]))
        valid = ~np.isnan(long_r) & (rolling_sum(tot, K_l) > 0)
        if valid.any():
            Tv = rolling_sum(tot, K_l)[valid]
            share = float(np.mean((1.0 / Tv) >= thr - 1e-12))
            rs.single_error_trips_share = share
            if share > 0.05:
                warnings.append(
                    f"rule {rule.name} can be tripped by a single failed request when traffic is low"
                )
        rule_stats.append(rs)

    violations: list[dict[str, Any]] = []
    if n >= K_p:
        T, Bb = window_stats(K_p)
        with np.errstate(divide="ignore", invalid="ignore"):
            cons = np.where(T > 0, Bb / ((1 - cfg.objective) * T), np.nan)
        compliant = np.where(np.isnan(cons), True, cons <= 1.0 + 1e-9)
        noncompliant = np.zeros(n, dtype=bool)
        noncompliant[K_p - 1:] = ~compliant[K_p - 1:]
        for s, e in episodes_from_flags(noncompliant):
            peak = float(np.nanmax(cons[s:e + 1]))
            violations.append({
                "start": fmt_time(int(evals[s])), "end": fmt_time(int(evals[e])),
                "duration_minutes": (e - s + 1) * interval / 60.0,
                "peak_consumed": round(peak, 6),
                "ongoing": e == n - 1,
            })

    checkpoints: list[dict[str, Any]] = []
    if n >= K_p:
        T, Bb = window_stats(K_p)
        for i in range(K_p - 1, n):
            e = int(evals[i])
            if e % 86400 == 0:
                tt, bb = T[i], Bb[i]
                if tt > 0:
                    c = bb / ((1 - cfg.objective) * tt)
                    checkpoints.append({
                        "time": fmt_time(e), "sli": round(1 - bb / tt, 6),
                        "budget_consumed": round(c, 6),
                        "budget_remaining": round(1 - c, 6),
                        "compliant": bool(c <= 1.0 + 1e-9), "partial": False,
                    })
        if consumed is not None:
            checkpoints.append({
                "time": fmt_time(as_of), "sli": round(sli, 6),
                "budget_consumed": round(consumed, 6),
                "budget_remaining": round(remaining, 6),
                "compliant": bool(consumed <= 1.0 + 1e-9),
                "partial": not complete,
            })

    daily: list[dict[str, Any]] = []
    day_seconds = 86400
    day_keys = (full // day_seconds).astype(np.int64)
    per_day = day_seconds // interval
    for day in sorted(set(day_keys.tolist())):
        mask = day_keys == day
        dt = float(tot[mask].sum())
        db = float(bd[mask].sum())
        count = int(mask.sum())
        daily.append({
            "date": datetime.fromtimestamp(int(day) * day_seconds, tz=timezone.utc).strftime("%Y-%m-%d"),
            "total": dt, "bad": db,
            "error_ratio": round(db / dt, 6) if dt > 0 else None,
            "burn": round((db / dt) / (1 - cfg.objective), 6) if dt > 0 else None,
            "complete": bool(count == per_day and int(evals[full.shape[0]-1]) <= as_of),
        })

    return SloResult(
        config=cfg, interval=interval, as_of=as_of, times=full.tolist(),
        total=tot, bad=bd, warnings=warnings, status=status, sli=sli,
        budget_consumed=consumed, budget_remaining=remaining,
        period_complete=complete, overall_sli=overall_sli,
        burn_rates=burn_rates, exhaustion_hours=exhaustion, rules=rule_stats,
        violations=violations, checkpoints=checkpoints, daily=daily,
        kpi_total=overall_total, kpi_bad=overall_bad,
    )
