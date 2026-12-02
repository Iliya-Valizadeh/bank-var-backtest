# 0002: Fetch prices from Yahoo at run time and do not commit them

Date: 2026-12-02. Status: accepted.

## Context

The book needs daily total returns for six TSX bank stocks. Bloomberg data is not an
option for the repo: York's library guide says data from its terminals must stay on
the terminal (https://researchguides.library.yorku.ca/c.php?g=679626).

## Options

- Yahoo Finance through `yfinance`. No key, adjusted closes and dividends included.
- Stooq. On 2026-12-02 its CSV download link returned a web page instead of data, so
  it could not be used without a key.
- Paid or keyed sources, such as Alpha Vantage. They need an account.

## Decision

Yahoo, fetched at run time into `data/raw/`, which git ignores. Each run writes the
SHA-256 hash of the price file to `reports/metrics.json`. The adjusted returns are
checked against returns rebuilt from Yahoo's own closes and dividends.

## Consequences

There is no second source in the repo. The check against a second source is done by
hand on a Bloomberg terminal, and only the date and a pass or fail go in
[bloomberg_checks.md](../bloomberg_checks.md).
