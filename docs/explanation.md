# Explanation

Background and reasons. This page says why the project works the way it does. The
tutorial and how-to guides say what to type.

## Why this approach

Banks report a daily [value at risk (VaR)](glossary.md#value-at-risk-var) and must
[backtest](glossary.md#backtest) it: count the days the real loss was worse, and
explain too many. This repo does the same for a small public book, so every step can
be rerun from public data. The models are simple on purpose. The point is the check,
not the model.

## Choices and their costs

- Prices are fetched at run time and not committed. Anyone can rebuild the numbers,
  but a later fetch can differ if Yahoo revises its history. Each run records a hash
  of the file it used. See [ADR 0002](decisions/0002-price-source.md).
- The 1% point of past returns uses linear interpolation. See <!-- not-a-claim -->
  [ADR 0001](decisions/0001-historical-quantile.md).
- Every model is scored on the same days, so the 250-day models lose their first 250
  days of scores to match the 500-day model.
