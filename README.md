# slo-budget

Turn request counts into SLO compliance, error-budget status, burn rates, alert replay and ready-to-paste Prometheus alert rules in one command.

## Why this exists

An SLO without burn-rate alerting only tells you after the fact. Single-threshold alerts are either noisy or slow. Multiwindow, multi-burn-rate rules page quickly for big outages and ticket for slow leaks. This tool shows the numbers, replays your history against the rules, and writes the rules.

## Features

- Rolling-window SLO compliance and error-budget status
- Burn rates over any window, with multiwindow multi-burn-rate alert replay
- Violation episodes, daily tables, and checkpoints
- Closed-form budget math (allowed downtime, detection time, time to exhaustion)
- Deterministic Prometheus alert-rule generation
- Serial/parallel availability composition
- Deterministic synthetic sample data

## Installation

```bash
pip install git+https://github.com/kevin-vasilescu/slo-budget.git
# with Excel export
pip install "slo-budget[excel] @ git+https://github.com/kevin-vasilescu/slo-budget.git"
```

## 60-second quickstart

```bash
slobudget sample --out ./tmp
slobudget validate ./tmp/events.csv
slobudget analyze ./tmp/events.csv
slobudget budget --objective 0.999 --period 30d
slobudget rules --objective 0.999 --period 30d --slo-name checkout \
  --error-ratio-expr 'sum(rate(http_requests_total{job="checkout",code=~"5.."}[{window}])) / sum(rate(http_requests_total{job="checkout"}[{window}]))'
slobudget compose --serial 0.999,0.9995,0.99
```

## Input format

One row per time bucket:

```csv
timestamp,total,bad
2025-06-01T00:00:00Z,1000,3
```

- `timestamp`: ISO 8601, start of the bucket, converted to UTC
- `total`: events in the bucket (>= 0)
- `bad`: bad events in the bucket (>= 0 and <= total)

Time-based SLIs are supported by convention: export one row per interval with `total = 1` and `bad = 1` when the interval was bad.

## How the math works

See [docs/formulas.md](docs/formulas.md) for every formula and worked example.

## Privacy

Input holds aggregate counts only; no user or request data. Traffic volumes can still be commercially sensitive, so do not commit real exports to a public repo. The tool makes no network requests and writes no files except the paths you pass.

## Development

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pre-commit install
make test
```

## License

MIT
