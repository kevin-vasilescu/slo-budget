# Decisions

- Interval inference: smallest positive difference between consecutive sorted timestamps.
- Naive timestamps are treated as UTC with a warning.
- Rolling windows use cumulative sums (O(n)) rather than per-window loops.
- The default policy follows the Google SRE multiwindow multi-burn-rate convention.
