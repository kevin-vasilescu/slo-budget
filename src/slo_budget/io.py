"""CSV loading and validation."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

import numpy as np
import pandas as pd
from numpy.typing import NDArray


class DataError(ValueError):
    """Raised for invalid input data."""


def _parse_time(value: str) -> tuple[int, bool]:
    text = str(value).strip()
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise DataError(f"Unparsable timestamp {value!r} (expected ISO 8601).") from exc
    naive = dt.tzinfo is None
    if naive:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.timestamp()), naive


def load_events(path: str, interval: Optional[int] = None):
    """Load events CSV into sorted epoch seconds, total and bad arrays."""
    try:
        df = pd.read_csv(path, encoding="utf-8-sig")
    except FileNotFoundError as exc:
        raise DataError(f"Input file not found: {path}") from exc
    except pd.errors.EmptyDataError as exc:
        raise DataError("Input file is empty.") from exc
    required = {"timestamp", "total", "bad"}
    missing = required - set(df.columns)
    if missing:
        raise DataError(f"Missing required columns: {', '.join(sorted(missing))}.")
    if df.empty:
        raise DataError("Input file has no data rows.")
    naive_seen = False
    epochs = []
    for i, raw in enumerate(df["timestamp"], start=2):
        epoch, naive = _parse_time(raw)
        naive_seen = naive_seen or naive
        epochs.append(epoch)
    try:
        total = df["total"].astype(float).to_numpy()
        bad = df["bad"].astype(float).to_numpy()
    except (ValueError, TypeError) as exc:
        raise DataError("Columns total and bad must be numeric.") from exc
    for i in range(len(epochs)):
        if total[i] < 0:
            raise DataError(f"Row {i + 2}: total must be >= 0.")
        if bad[i] < 0:
            raise DataError(f"Row {i + 2}: bad must be >= 0.")
        if bad[i] > total[i] + 1e-9:
            raise DataError(f"Row {i + 2}: bad ({bad[i]}) is greater than total ({total[i]}).")
    order = np.argsort(epochs, kind="stable")
    epochs_arr = np.asarray(epochs, dtype=np.int64)[order]
    total = total[order]
    bad = bad[order]
    if np.any(np.diff(epochs_arr) == 0):
        raise DataError("Duplicate timestamps are not allowed.")
    return epochs_arr, total, bad, interval, naive_seen
