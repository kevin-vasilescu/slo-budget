"""Typer CLI for slo-budget."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import typer

from .analysis import analyze as run_analysis, fmt_time
from .compose import compose_parallel, compose_serial, required_serial_availability
from .durations import humanize_duration, parse_duration
from .io import load_events
from .models import Config, Rule, default_policy, parse_rule
from .promrules import prometheus_rules
from .sample_data import generate_sample

app = typer.Typer(help="SLO budget and burn-rate analysis.", no_args_is_help=True)


def _parse_time(text: str) -> int:
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise typer.BadParameter(f"Invalid --as-of {text!r}: expected an ISO 8601 timestamp.") from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.timestamp())


def _rules(values: list[str]) -> list[Rule]:
    if not values:
        return default_policy()
    return [parse_rule(v) for v in values]


@app.command()
def analyze(
    events_csv: Path,
    objective: float = typer.Option(0.999, help="SLO objective, e.g. 0.999."),
    period: str = typer.Option("30d", help="Rolling period, e.g. 30d."),
    interval: Optional[str] = typer.Option(None, help="Bucket interval, e.g. 5m."),
    as_of: Optional[str] = typer.Option(None, help="Evaluation time (ISO 8601)."),
    rule: list[str] = typer.Option([], help="Rule NAME:SEVERITY:BURN:LONG:SHORT."),
    projection_window: str = typer.Option("6h", help="Projection window."),
    top: int = typer.Option(10, help="Top episodes to show."),
    fail_on_breach: bool = typer.Option(False, help="Exit 3 when the SLO is breached."),
    fail_on_firing: bool = typer.Option(False, help="Exit 4 when any rule is firing."),
    format: str = typer.Option("md", help="Report format: md, json, html, csv."),
    out: Optional[Path] = typer.Option(None, help="Write the full report to this path."),
):
    """Analyze an events CSV and print an SLO report."""
    try:
        period_seconds = parse_duration(period)
        interval_seconds = parse_duration(interval) if interval else None
        proj = parse_duration(projection_window)
        rules = _rules(list(rule))
        cfg = Config(
            objective=objective, period=period_seconds, interval=interval_seconds,
            as_of=_parse_time(as_of) if as_of else None, rules=rules,
            projection_window=proj, top=top,
        )
        epochs, total, bad, _, _ = load_events(str(events_csv), interval_seconds)
        result = run_analysis(epochs, total, bad, cfg)
    except (ValueError, typer.BadParameter) as exc:
        typer.echo(f"Error: {exc}")
        raise typer.Exit(1)
    typer.echo(result.summary())
    typer.echo()
    typer.echo(result.to_markdown())
    if out:
        if format == "json":
            text = result.to_json()
        elif format == "html":
            text = result.to_html()
        else:
            text = result.to_markdown()
        out.write_text(text, encoding="utf-8")
    if fail_on_breach and result.status == "BREACHED":
        raise typer.Exit(3)
    if fail_on_firing and any(r.currently_firing for r in result.rules):
        raise typer.Exit(4)


@app.command()
def budget(
    objective: float = typer.Option(0.999),
    period: str = typer.Option("30d"),
    rule: list[str] = typer.Option([]),
    error_ratio: str = typer.Option("1.0,0.1,0.01"),
    format: str = typer.Option("md"),
):
    """Show the allowed downtime and detection table for a policy."""
    try:
        period_seconds = parse_duration(period)
        rules = _rules(list(rule))
        cfg = Config(objective=objective, period=period_seconds, rules=rules)
        cfg.validate()
    except ValueError as exc:
        typer.echo(f"Error: {exc}")
        raise typer.Exit(1)
    allowed = (1.0 - objective) * period_seconds
    typer.echo(f"Allowed bad fraction: {1.0 - objective}")
    typer.echo(f"Allowed downtime: {humanize_duration(allowed)} ({allowed:.12g} s)")
    typer.echo()
    typer.echo("| rule | threshold ratio | budget at detection | hours to exhaust | detection times |")
    typer.echo("|---|---|---|---|---|")
    from .budget import budget_consumed_at_detection, detection_time_seconds, hours_to_exhaust
    for r in rules:
        dets = []
        for e in [float(x) for x in error_ratio.split(",")]:
            d = detection_time_seconds(r, e, objective)
            dets.append(f"{d:.12g} s" if d is not None else "never")
        typer.echo(
            f"| {r.name} | {r.burn*(1-objective):.12g} | "
            f"{budget_consumed_at_detection(r, period_seconds):.12g} | "
            f"{hours_to_exhaust(r.burn, period_seconds):.12g} | "
            f"{', '.join(dets)} |"
        )


@app.command()
def validate(events_csv: Path, interval: Optional[str] = typer.Option(None)):
    """Validate an events CSV and print the inferred interval and range."""
    try:
        iv = parse_duration(interval) if interval else None
        epochs, total, bad, _, _ = load_events(str(events_csv), iv)
        from .analysis import _grid
        full, _, _, interval_used = _grid(epochs, total, bad, iv, Config(), [])
    except ValueError as exc:
        typer.echo(f"Error: {exc}")
        raise typer.Exit(1)
    typer.echo(f"OK: {len(epochs)} rows, interval {interval_used}s, "
               f"range {fmt_time(int(epochs[0]))} to {fmt_time(int(epochs[-1]))}.")


@app.command()
def sample(
    days: int = typer.Option(45),
    interval: str = typer.Option("5m"),
    seed: int = typer.Option(42),
    out: Path = typer.Option(Path(".")),
):
    """Generate deterministic sample events.csv."""
    try:
        iv = parse_duration(interval)
        path = generate_sample(days=days, interval=iv, seed=seed, out_dir=str(out))
    except ValueError as exc:
        typer.echo(f"Error: {exc}")
        raise typer.Exit(1)
    typer.echo(f"Wrote {path}")


@app.command()
def compose(
    serial: Optional[str] = typer.Option(None),
    parallel: Optional[str] = typer.Option(None),
    period: str = typer.Option("30d"),
    target: Optional[float] = typer.Option(None),
):
    """Compute composite availability."""
    try:
        if serial and parallel:
            raise ValueError("Give either --serial or --parallel, not both.")
        if target is not None and parallel:
            raise ValueError("--target is only valid with --serial.")
        period_seconds = parse_duration(period)
        if serial:
            vals = [float(x) for x in serial.split(",")]
            result = compose_serial(vals)
            typer.echo(f"Serial availability: {result:.12g}")
            typer.echo(f"Allowed downtime over {period}: {humanize_duration((1-result)*period_seconds)}")
            if target is not None:
                req = required_serial_availability(target, len(vals))
                typer.echo(f"Required per-dependency availability: {req:.12g}")
        elif parallel:
            vals = [float(x) for x in parallel.split(",")]
            result = compose_parallel(vals)
            typer.echo(f"Parallel availability: {result:.12g}")
        else:
            raise ValueError("Give --serial or --parallel.")
    except ValueError as exc:
        typer.echo(f"Error: {exc}")
        raise typer.Exit(2)


@app.command()
def rules(
    objective: float = typer.Option(0.999),
    period: str = typer.Option("30d"),
    slo_name: str = typer.Option(..., "--slo-name"),
    error_ratio_expr: str = typer.Option(..., "--error-ratio-expr"),
    rule: list[str] = typer.Option([]),
    for_duration: Optional[str] = typer.Option(None, "--for"),
    out: Optional[Path] = typer.Option(None),
):
    """Generate Prometheus multiwindow burn-rate alert rules."""
    try:
        period_seconds = parse_duration(period)
        rs = _rules(list(rule))
        for_seconds = parse_duration(for_duration) if for_duration else None
        yaml_text = prometheus_rules(slo_name, objective, rs, error_ratio_expr, period_seconds, for_seconds)
    except ValueError as exc:
        typer.echo(f"Error: {exc}")
        raise typer.Exit(1)
    if out:
        out.write_text(yaml_text, encoding="utf-8")
    typer.echo(yaml_text)


@app.command()
def version():
    """Print the version."""
    from . import __version__
    typer.echo(__version__)


if __name__ == "__main__":
    app()
