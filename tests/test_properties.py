"""Hypothesis property tests."""
from __future__ import annotations

import pytest
from hypothesis import given, strategies as st

from slo_budget import allowed_downtime_seconds, compose_serial, compose_parallel, required_serial_availability


@given(st.floats(min_value=0.001, max_value=0.999), st.floats(min_value=60, max_value=86400*365))
def test_allowed_downtime_linear(objective, period):
    assert allowed_downtime_seconds(objective, period) == pytest.approx((1-objective)*period, rel=1e-9)


@given(st.floats(min_value=0.01, max_value=0.99), st.integers(min_value=1, max_value=10))
def test_required_serial(target, n):
    req = required_serial_availability(target, n)
    assert req ** n == pytest.approx(target, rel=1e-9)


@given(st.floats(min_value=0.5, max_value=0.999), st.floats(min_value=0.5, max_value=0.999))
def test_compose_bounds(a, b):
    assert compose_serial([a, b]) <= min(a, b) + 1e-12
    assert compose_parallel([a, b]) >= max(a, b) - 1e-12
