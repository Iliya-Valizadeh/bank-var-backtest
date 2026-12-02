# Claims

Every number in this repo's Markdown files has a row here. Each row says where the
number comes from and which command makes that file. `make check-docs` fails if a
number in the docs has no row, or if a row does not match its source.

Small whole numbers (0 to 10), years, dates and version numbers are skipped. To skip
one line by hand, add the comment `<!-- not-a-claim -->` to it.

| Claim | Value | Source | Command |
|---|---|---|---|
| [VaR](docs/glossary.md#value-at-risk-var) level | 99% | `reports/metrics.json#backtest.level` | `make report` |
| Days scored | 3,744 | `reports/metrics.json#backtest.scored_days` | `make report` |
| Exceptions expected at 99% | 37.4 | `reports/metrics.json#backtest.models.hs250.expected` | `make report` |
| Short window | 250 days | `reports/metrics.json#backtest.windows.hs250` | `make report` |
| Long window | 500 days | `reports/metrics.json#backtest.windows.hs500` | `make report` |
| Trailing 250-day windows | 3,495 | `reports/metrics.json#backtest.trailing_windows` | `make report` |
| Historical 250: exceptions | 55 | `reports/metrics.json#backtest.models.hs250.exceptions` | `make report` |
| Historical 250: share of days | 1.47% | `reports/metrics.json#backtest.models.hs250.exception_rate_pct` | `make report` |
| Historical 250: Kupiec p-value | 0.007 | `reports/metrics.json#backtest.models.hs250.kupiec_p` | `make report` |
| Historical 250: most in 250 days | 11 | `reports/metrics.json#backtest.models.hs250.max_250d_exceptions` | `make report` |
| Historical 500: exceptions | 49 | `reports/metrics.json#backtest.models.hs500.exceptions` | `make report` |
| Historical 500: share of days | 1.31% | `reports/metrics.json#backtest.models.hs500.exception_rate_pct` | `make report` |
| Historical 500: Kupiec p-value | 0.0699 | `reports/metrics.json#backtest.models.hs500.kupiec_p` | `make report` |
| Historical 500: most in 250 days | 12 | `reports/metrics.json#backtest.models.hs500.max_250d_exceptions` | `make report` |
| Normal 250: exceptions | 97 | `reports/metrics.json#backtest.models.normal250.exceptions` | `make report` |
| Normal 250: share of days | 2.59% | `reports/metrics.json#backtest.models.normal250.exception_rate_pct` | `make report` |
| Normal 250: Kupiec p-value | 0.0000 | `reports/metrics.json#backtest.models.normal250.kupiec_p` | `make report` |
| Normal 250: most in 250 days | 17 | `reports/metrics.json#backtest.models.normal250.max_250d_exceptions` | `make report` |
| Normal 250: red-zone windows | 853 | `reports/metrics.json#backtest.models.normal250.zone_days.red` | `make report` |
| Daily book returns used | 4,244 | `reports/metrics.json#data.return_days` | `make report` |
| Adjustment check tolerance | 5 basis points | `reports/metrics.json#data.adjustment_check_tolerance_bp` | `make report` |
| Daily move treated as a data error | 25% | `src/bank_var/prices.py` | none (a setting) |

Example row, for the format only:
`| Test AUC | 0.58 (0.55 to 0.61) | reports/metrics.json#auc | make eval |`
