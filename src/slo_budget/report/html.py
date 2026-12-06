"""Self-contained HTML report with inline SVG charts."""
from __future__ import annotations

from typing import Any

from .analysis import SloResult, fmt_time


def _svg_line(points: list[tuple[float, float]], width: int = 600, height: int = 200) -> str:
    if not points:
        return "<svg></svg>"
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    if max_x == min_x:
        max_x = min_x + 1
    if max_y == min_y:
        max_y = min_y + 1
    def sx(x): return (x - min_x) / (max_x - min_x) * (width - 40) + 20
    def sy(y): return height - 20 - (y - min_y) / (max_y - min_y) * (height - 40)
    path = " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in points)
    return (
        f'<svg viewBox="0 0 {width} {height}" width="100%" height="{height}">'
        f'<polyline fill="none" stroke="#2563eb" stroke-width="2" points="{path}"/>'
        f"</svg>"
    )


def to_html(result: SloResult) -> str:
    """Render a self-contained responsive HTML report."""
    status = result.status or "NO_DATA"
    color = "#16a34a" if status == "MET" else "#dc2626" if status == "BREACHED" else "#6b7280"
    cons_points = []
    n = len(result.times)
    K_p = result.config.period // result.interval
    if n >= K_p:
        import numpy as np
        from .windows import rolling_sum
        T = rolling_sum(result.total, K_p)
        B = rolling_sum(result.bad, K_p)
        for i in range(K_p - 1, n):
            if T[i] > 0:
                cons_points.append((i, float(B[i] / ((1 - result.config.objective) * T[i]))))
    chart = _svg_line(cons_points) if cons_points else "<p>No full period available.</p>"
    rules_rows = "".join(
        f"<tr><td>{r.name}</td><td>{r.severity}</td><td>{r.burn}</td>"
        f"<td>{r.threshold_ratio:.6g}</td><td>{len(r.episodes)}</td>"
        f"<td>{'yes' if r.currently_firing else 'no'}</td></tr>"
        for r in result.rules
    )
    viol_rows = "".join(
        f"<tr><td>{v['start']}</td><td>{v['end']}</td><td>{v['duration_minutes']:.0f}</td></tr>"
        for v in result.violations
    ) or "<tr><td colspan=3>None</td></tr>"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SLO report</title>
<style>
body{{font-family:system-ui,sans-serif;margin:2rem;max-width:900px}}
.badge{{display:inline-block;padding:0.25rem 0.75rem;border-radius:9999px;color:#fff;background:{color}}}
table{{border-collapse:collapse;width:100%;margin:1rem 0}}
th,td{{border:1px solid #d1d5db;padding:0.5rem;text-align:left}}
th{{background:#f3f4f6}}
@media print{{body{{margin:0}}}}
</style>
</head>
<body>
<h1>SLO report</h1>
<p><span class="badge">{status}</span></p>
<p>{result.summary()}</p>
<h2>Rolling budget consumed</h2>
{chart}
<h2>Rules</h2>
<table><tr><th>Rule</th><th>Severity</th><th>Burn</th><th>Threshold</th><th>Episodes</th><th>Firing now</th></tr>
{rules_rows}</table>
<h2>Violations</h2>
<table><tr><th>Start</th><th>End</th><th>Duration (min)</th></tr>
{viol_rows}</table>
<p>Generated at {fmt_time(result.as_of)}.</p>
</body>
</html>
"""
