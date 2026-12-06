"""Windowed sums, ratios, and burn rates via cumulative sums."""
from __future__ import annotations

from typing import Optional

import numpy as np
from numpy.typing import NDArray

TOL_RATIO = 1e-12


def rolling_sum(values: NDArray[np.float64], window: int) -> NDArray[np.float64]:
    """Return the trailing sum of ``window`` values for each index.

    Entries whose window is not fully inside the data are NaN.
    """
    arr = np.asarray(values, dtype=float)
    n = arr.shape[0]
    out = np.full(n, np.nan)
    if window <= 0 or window > n:
        return out
    cum = np.concatenate([[0.0], np.cumsum(arr)])
    idx = np.arange(window - 1, n)
    out[idx] = cum[idx + 1] - cum[idx + 1 - window]
    return out


def window_ratio(
    total: NDArray[np.float64], bad: NDArray[np.float64], window: int
) -> NDArray[np.float64]:
    """Return trailing bad/total ratio per index (NaN when undefined)."""
    t = rolling_sum(total, window)
    b = rolling_sum(bad, window)
    out = np.full(t.shape[0], np.nan)
    valid = ~np.isnan(t) & (t > 0)
    out[valid] = b[valid] / t[valid]
    return out


def burn_rate(ratio: NDArray[np.float64], objective: float) -> NDArray[np.float64]:
    """Convert a ratio series into a burn-rate series."""
    return ratio / (1.0 - objective)


def fire_flags(
    total: NDArray[np.float64],
    bad: NDArray[np.float64],
    long_window: int,
    short_window: int,
    objective: float,
    burn: float,
) -> NDArray[np.bool_]:
    """Return per-index firing flags (long AND short over threshold)."""
    thr = burn * (1.0 - objective)
    long_r = window_ratio(total, bad, long_window)
    short_r = window_ratio(total, bad, short_window)
    n = total.shape[0]
    fire = np.zeros(n, dtype=bool)
    if n < long_window:
        return fire
    ok = ~np.isnan(long_r) & ~np.isnan(short_r)
    fire[ok] = (long_r[ok] + TOL_RATIO >= thr) & (short_r[ok] + TOL_RATIO >= thr)
    return fire


def episodes_from_flags(flags: NDArray[np.bool_]) -> list[tuple[int, int]]:
    """Return inclusive (start, end) index pairs of maximal True runs."""
    arr = np.asarray(flags, dtype=bool)
    if arr.size == 0:
        return []
    padded = np.concatenate([[False], arr, [False]])
    diff = np.diff(padded.astype(int))
    starts = np.where(diff == 1)[0]
    ends = np.where(diff == -1)[0] - 1
    return [(int(s), int(e)) for s, e in zip(starts, ends)]
