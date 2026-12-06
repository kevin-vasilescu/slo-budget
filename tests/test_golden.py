"""Golden-file tests for the small fixture."""
from __future__ import annotations

import datetime as dt

import numpy as np

from slo_budget import Config, Rule, analyze


def test_golden_small():
    start = dt.datetime(2025, 6, 1, tzinfo=dt.timezone.utc)
    bad_map = {10: 100, 11: 100, 26: 120}
    ep = np.array([int((start + dt.timedelta(hours=i)).timestamp()) for i in range(30)])
    tot = np.full(30, 1000.0)
    bad = np.array([bad_map.get(i, 0) for i in range(30)], dtype=float)
    cfg = Config(objective=0.99, period=86400,
                 rules=[Rule("fast", "page", 6, 10800, 3600), Rule("slow", "ticket", 2, 21600, 7200)])
    res = analyze(ep, tot, bad, cfg, interval=3600)
    data = res.to_json()
    assert data["status"] == "BREACHED"
    assert data["sli"] == 0.986667
    assert data["budget_consumed"] == 1.333333
    assert data["rules"][0]["episodes"] == 1
    assert data["rules"][1]["episodes"] == 2
