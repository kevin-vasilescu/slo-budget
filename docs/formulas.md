# Formulas

- SLI = 1 - bad / total
- Error budget fraction = 1 - objective
- Allowed downtime = (1 - objective) x period
- Burn rate = (bad ratio over window) / (1 - objective)
- Threshold ratio = burn x (1 - objective)
- Budget consumed at detection = burn x long / period
- Detection time = long x threshold / error_ratio (valid when error_ratio >= threshold)
- Time to exhaustion = remaining x period / burn

## Worked example

Objective 0.999 over 30d: allowed downtime = 0.001 x 2592000 = 2592 s (43.2 min).
page-fast (14.4x, 1h long): detection at e=1.0 is 3600 x 0.0144 / 1.0 = 51.84 s.
