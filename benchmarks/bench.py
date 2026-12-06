"""Benchmark analyze() on ~1.58M one-minute rows."""
from __future__ import annotations

import time

import numpy as np

from slo_budget import Config, analyze


def main():
    n = 3 * 365 * 24 * 60
    start = 1735689600
    epochs = start + np.arange(n) * 60
    total = np.full(n, 100.0)
    bad = np.zeros(n)
    bad[1000:1100] = 50
    cfg = Config()
    t0 = time.perf_counter()
    res = analyze(epochs, total, bad, cfg, interval=60)
    elapsed = time.perf_counter() - t0
    print(f"rows={n} elapsed={elapsed:.3f}s status={res.status}")


if __name__ == "__main__":
    main()
