"""Deterministic synthetic sample data."""
from __future__ import annotations

import math
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path


def _daily_shape(hour_frac: float) -> float:
    if hour_frac <= 4.0:
        return 200.0
    if hour_frac <= 14.0:
        return 200.0 + (1500.0 - 200.0) * (hour_frac - 4.0) / 10.0
    return 1500.0 - (1500.0 - 200.0) * (hour_frac - 14.0) / 10.0


def generate_sample(days: int = 45, interval: int = 300, seed: int = 42, out_dir: str = "."):
    """Write a deterministic events.csv for a fictional service."""
    rng = random.Random(seed)
    end = datetime(2025, 6, 30, 23, 55, tzinfo=timezone.utc)
    total_intervals = days * 86400 // interval
    start = end - timedelta(seconds=interval * (total_intervals - 1))
    per_day = 86400 // interval
    gap_start_day, gap_len = 8, 30 * 60 // interval
    rows = []
    for i in range(total_intervals):
        t = start + timedelta(seconds=interval * i)
        r1, r2, r3 = rng.random(), rng.random(), rng.random()
        day_index = i // per_day
        offset = i % per_day
        if day_index == gap_start_day and 100 <= offset < 100 + gap_len:
            continue
        hour_frac = (t.hour * 3600 + t.minute * 60 + t.second) / 3600.0
        base = _daily_shape(hour_frac)
        weekend = t.weekday() >= 5
        factor = 0.6 if weekend else 1.0
        noise = 0.9 + 0.2 * r1
        total = base * factor * noise
        ratio = 0.0002 * (0.5 + r2)
        if day_index == 33 and 240 <= offset < 258:
            ratio = 0.8
        if day_index == 25 and 96 <= offset < 102:
            ratio = 0.6
        if day_index == 12 and 200 <= offset < 203:
            ratio = 0.25
        if day_index == 20 and 120 <= offset < 120 + 12 * 60 // 5:
            ratio = 0.02 + ratio
        bad = math.floor(total * ratio + r3)
        bad = min(bad, math.floor(total))
        rows.append((t, int(total), bad))
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    path = out / "events.csv"
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("timestamp,total,bad\n")
        for t, total, bad in rows:
            fh.write(f"{t.strftime('%Y-%m-%dT%H:%M:%SZ')},{total},{bad}\n")
    return path
