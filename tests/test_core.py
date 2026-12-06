"""Core tests for slo-budget."""
from __future__ import annotations

import datetime as dt
from pathlib import Path

import numpy as np
import pytest

from slo_budget import (
    Config,
    Rule,
    analyze,
    allowed_downtime_seconds,
    detection_time_seconds,
    load_events,
    parse_duration,
    format_duration,
    compose_serial,
    compose_parallel,
    required_serial_availability,
)
from slo_budget.promrules import prometheus_rules
from slo_budget.sample_data import generate_sample


def test_example_1_allowed_downtime():
    assert allowed_downtime_seconds(0.999, 30 * 86400) == pytest.approx(2592.0, rel=1e-6)
    assert allowed_downtime_seconds(0.999, 365 * 86400) == pytest.approx(31536.0, rel=1e-6)
    assert allowed_downtime_seconds(0.999, 7 * 86400) == pytest.approx(604.8, rel=1e-6)


def test_example_2_detection_times():
    rule = Rule("page-fast", "page", 14.4, 3600, 300)
    assert detection_time_seconds(rule, 1.0, 0.999) == pytest.approx(51.84, rel=1e-6)
    assert detection_time_seconds(rule, 0.1, 0.999) == pytest.approx(518.4, rel=1e-6)
    assert detection_time_seconds(rule, 0.01, 0.999) is None
    assert detection_time_seconds(rule, 0.0144, 0.999) == pytest.approx(3600.0, rel=1e-6)
    assert detection_time_seconds(rule, 0.0143, 0.999) is None


def test_example_4_durations():
    assert parse_duration("30s") == 30
    assert parse_duration("5m") == 300
    assert parse_duration("1h") == 3600
    assert parse_duration("3d") == 259200
    assert parse_duration("1w") == 604800
    assert format_duration(300) == "5m"
    assert format_duration(3600) == "1h"
    assert format_duration(5400) == "90m"
    assert format_duration(86400) == "1d"
    assert format_duration(90) == "90s"
    assert format_duration(604800) == "7d"
    for bad in ["1h30m", "0m", "-5m", "5", "5x", "1.5h", ""]:
        with pytest.raises(ValueError):
            parse_duration(bad)


@pytest.fixture
def small_events():
    start = dt.datetime(2025, 6, 1, tzinfo=dt.timezone.utc)
    bad_map = {10: 100, 11: 100, 26: 120}
    rows = [
        (int((start + dt.timedelta(hours=i)).timestamp()), 1000, bad_map.get(i, 0))
        for i in range(30)
    ]
    ep = np.array([r[0] for r in rows])
    tot = np.array([r[1] for r in rows], dtype=float)
    bad = np.array([r[2] for r in rows], dtype=float)
    return ep, tot, bad


def test_example_5_small_fixture(small_events):
    ep, tot, bad = small_events
    cfg = Config(
        objective=0.99, period=86400,
        rules=[Rule("fast", "page", 6, 10800, 3600), Rule("slow", "ticket", 2, 21600, 7200)],
    )
    res = analyze(ep, tot, bad, cfg, interval=3600)
    assert res.status == "BREACHED"
    assert res.sli == pytest.approx(0.986667, abs=1e-5)
    assert res.budget_consumed == pytest.approx(1.333333, abs=1e-5)
    assert len(res.rules[0].episodes) == 1
    assert len(res.rules[1].episodes) == 2
    assert res.violations[0]["duration_minutes"] == 240.0


def test_example_6_as_of(small_events):
    ep, tot, bad = small_events
    as_of = int(dt.datetime(2025, 6, 1, 13, tzinfo=dt.timezone.utc).timestamp())
    cfg = Config(
        objective=0.99, period=86400, as_of=as_of,
        rules=[Rule("fast", "page", 6, 10800, 3600), Rule("slow", "ticket", 2, 21600, 7200)],
    )
    res = analyze(ep, tot, bad, cfg, interval=3600)
    assert res.status == "BREACHED"
    assert res.sli == pytest.approx(0.984615, abs=1e-5)
    assert res.rules[1].currently_firing is True
    assert res.rules[0].currently_firing is False
    assert len(res.violations) == 0


def test_example_7_compose():
    assert compose_serial([0.999, 0.9995, 0.99]) == pytest.approx(0.988515495, rel=1e-6)
    assert compose_parallel([0.9, 0.9, 0.9]) == pytest.approx(0.999, rel=1e-6)
    assert required_serial_availability(0.999, 3) == pytest.approx(0.99966656, abs=1e-8)


def test_example_8_prometheus_rules():
    template = 'sum(rate(http_requests_total{job="checkout",code=~"5.."}[{window}])) / sum(rate(http_requests_total{job="checkout"}[{window}]))'
    yaml_text = prometheus_rules("checkout", 0.999, [
        Rule("page-fast", "page", 14.4, 3600, 300),
        Rule("page-slow", "page", 6.0, 21600, 1800),
        Rule("ticket", "ticket", 1.0, 259200, 21600),
    ], template, 30 * 86400)
    import yaml
    data = yaml.safe_load(yaml_text)
    assert len(data["groups"][0]["rules"]) == 3
    assert data["groups"][0]["rules"][0]["alert"] == "SLOBurn_checkout_page_fast"
    with pytest.raises(ValueError):
        prometheus_rules("checkout", 0.999, [Rule("page-fast", "page", 14.4, 3600, 300)], "no token", 30 * 86400)


def test_sample_data_deterministic(tmp_path: Path):
    p1 = generate_sample(out_dir=str(tmp_path / "a"))
    p2 = generate_sample(out_dir=str(tmp_path / "b"))
    assert p1.read_bytes() == p2.read_bytes()


def test_io_and_analysis(tmp_path: Path):
    p = tmp_path / "events.csv"
    p.write_text("timestamp,total,bad\n2025-06-01T00:00:00Z,100,1\n2025-06-01T01:00:00Z,100,0\n")
    ep, tot, bad, _, _ = load_events(str(p))
    assert len(ep) == 2
    res = analyze(ep, tot, bad, Config(objective=0.99, period=86400), interval=3600)
    assert res.status == "MET"
