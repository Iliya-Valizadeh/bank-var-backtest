# 0007: Publish the forecast before the day starts

Date: 2026-12-22. Status: accepted.

## Context

A [backtest](../glossary.md#backtest) is run after the fact. Even an honest one was built by someone who had seen the
history. A forecast that is public before the market opens cannot be adjusted later.

## Decision

A scheduled job runs each weekday evening, and twice more the next morning before Toronto
opens in case prices were missing. It adds one line to
`reports/live/forecasts.csv` with the next trading day's 99%
[value at risk (VaR)](../glossary.md#value-at-risk-var) for the seven-asset book. Then it scores the
line before it.

- The program refuses to add a line while the market is open, or for a day that has already
  started.
- A line is never edited, even if the data source corrects an old price.
- No verdict is given before 250 scored days, the length of the Basel check.
- Currencies come from the Bank of Canada, which posts them the same afternoon. The
  Federal Reserve's come out weekly, too late for a daily forecast.

- Each run rebuilds the returns from the newest data before it scores. The Bank of Canada
  can post a yield a day late, so a return can move a little after its first score.

## Consequences

If every try fails, that day has no forecast. The gap stays visible in the file.

On December 23 I found that Yahoo can return no close for the last day overnight. A run at
that hour would have added a line for a day that was already over. The rule about days that
have started was added before it happened, and a test covers it.
