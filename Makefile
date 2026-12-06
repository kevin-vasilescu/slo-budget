
.PHONY: test lint golden bench demo

test:
	pytest

lint:
	ruff check .
	ruff format --check .
	mypy --strict src

golden:
	pytest tests/test_golden.py --update-golden

bench:
	python benchmarks/bench.py

demo:
	python -m slo_budget sample --out examples
	python -m slo_budget analyze examples/events.csv --format html --out examples/report.html
