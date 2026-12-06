# Usage

## Input CSV

```csv
timestamp,total,bad
2025-06-01T00:00:00Z,1000,3
```

## Output schemas

JSON keys are sorted; ratios/burns rounded to 6 decimals; times in `YYYY-MM-DDTHH:MM:SSZ`.

## Rules YAML

One alert per rule, in rule order, with `expr`, `labels`, and `annotations`.
