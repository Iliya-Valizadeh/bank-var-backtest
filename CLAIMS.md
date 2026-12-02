# Claims

Every number in this repo's Markdown files has a row here. Each row says where the
number comes from and which command makes that file. `make check-docs` fails if a
number in the docs has no row, or if a row does not match its source.

Small whole numbers (0 to 10), years, dates and version numbers are skipped. To skip
one line by hand, add the comment `<!-- not-a-claim -->` to it.

The model rows list, in order: exceptions, Kupiec p, bunching p, most in 250 days,
red-zone windows and [ES](docs/glossary.md#expected-shortfall-es) ratio. Each value is read from that model's object in
`reports/metrics.json`.

| Claim | Value | Source | Command |
|---|---|---|---|
| [VaR](docs/glossary.md#value-at-risk-var) and [ES](docs/glossary.md#expected-shortfall-es) levels | 99%, 97.5% | `reports/metrics.json#backtest` | `make report` |
| Days scored | 3,744 | `reports/metrics.json#backtest.scored_days` | `make report` |
| Exceptions expected at 99% | 37.4 | `reports/metrics.json#backtest.books.banks.models.hs250.expected` | `make report` |
| Windows | 250 and 500 days | `reports/metrics.json#backtest.windows` | `make report` |
| [GARCH](docs/glossary.md#garch) refit | every 21 days | `reports/metrics.json#backtest.garch_refit_days` | `make report` |
| Trailing 250-day windows | 3,495 | `reports/metrics.json#backtest.trailing_windows` | `make report` |
| Book weights | 60%, 40% | `reports/metrics.json#backtest.books.banks_bond.weights` | `make report` |
| Banks, historical 250 | 55, 0.007, 0.0001, 11, 238, 1.1 | `reports/metrics.json#backtest.books.banks.models.hs250` | `make report` |
| Banks, historical 500 | 49, 0.0699, 0.0004, 12, 259, 1.06 | `reports/metrics.json#backtest.books.banks.models.hs500` | `make report` |
| Banks, normal 250 | 97, 0.0000, 17, 853, 1.29 | `reports/metrics.json#backtest.books.banks.models.normal250` | `make report` |
| Banks, GARCH filtered 500 | 50, 0.0497, 0.7009, 1.02 | `reports/metrics.json#backtest.books.banks.models.fhs500` | `make report` |
| Banks and bond, historical 250 | 58, 0.0018, 12, 342, 1.11 | `reports/metrics.json#backtest.books.banks_bond.models.hs250` | `make report` |
| Banks and bond, historical 500 | 51, 0.0348, 0.0006, 11, 233, 1.06 | `reports/metrics.json#backtest.books.banks_bond.models.hs500` | `make report` |
| Banks and bond, normal 250 | 91, 17, 777, 1.27 | `reports/metrics.json#backtest.books.banks_bond.models.normal250` | `make report` |
| Banks and bond, GARCH filtered 500 | 51, 0.0348, 0.7274, 1.06 | `reports/metrics.json#backtest.books.banks_bond.models.fhs500` | `make report` |
| Daily returns used | 4,244 | `reports/metrics.json#data.return_days` | `make report` |
| Days with the yield carried forward | 23 | `reports/metrics.json#data.days_yield_carried_forward` | `make report` |
| Adjustment check tolerance | 5 basis points | `reports/metrics.json#data.adjustment_check_tolerance_bp` | `make report` |
| Daily move treated as a data error | 25% | `src/bank_var/prices.py` | none (a setting) |

Example row, for the format only:
`| Test AUC | 0.58 (0.55 to 0.61) | reports/metrics.json#auc | make eval |`
