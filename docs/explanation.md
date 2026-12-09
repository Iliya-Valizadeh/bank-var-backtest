# Explanation

Background and reasons. This page says why the project works the way it does. The
tutorial and how-to guides say what to type.

## Why this approach

Banks report a daily [value at risk (VaR)](glossary.md#value-at-risk-var) and must
[backtest](glossary.md#backtest) it: count the days the real loss was worse, and
explain too many. This repo does the same for two small public books, so every step
can be rerun from public data. The models run from simple to less simple, so the
backtest can show what each extra part buys.

## Choices and their costs

- Prices and yields are fetched at run time and not committed. Anyone can rebuild the
  numbers, but a later fetch can differ if a source revises its history. Each run
  records a hash of the files it used. See [ADR 0002](decisions/0002-price-source.md).
- The bond is priced in full from the yield each day, not with a duration shortcut.
  See [ADR 0003](decisions/0003-books-and-bond.md).
- The [GARCH](glossary.md#garch) model is refitted every 21 trading days. See
  [ADR 0004](decisions/0004-garch-refit.md). Refitting every day was tried and changes
  one verdict; see [robustness.md](robustness.md).
- Raw prices are not committed, but `reports/exceptions.csv` is. The test results can be
  rebuilt from it with `make verify`, and CI does so on every push.
- Every model is scored on the same days, so the 250-day models lose their first 250
  days of scores to match the 500-day models.
