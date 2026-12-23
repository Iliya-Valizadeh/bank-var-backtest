# Data

`raw/` holds the files that `make report` fetches: prices from Yahoo Finance and the
10-year yield from the Bank of Canada. Git ignores it, so no raw prices are committed
([ADR 0002](../docs/decisions/0002-price-source.md)).

Three things make the published numbers repeatable without the raw files:

- The price fetch stops before 2026-12-02, a date fixed in `prices.py`. A fresh
  download covers the same days as the published run, and does not slide with the clock.
- `reports/exceptions.csv` holds a 0 or 1 for each day, book and model. `make verify`
  rebuilds the exception counts, Kupiec and Christoffersen p-values and Basel zones in
  `reports/metrics.json` from it, with no download.
- Each run writes the SHA-256 hash of each raw file to `reports/metrics.json`.
  `make verify` compares them with the files in `raw/` when they exist.

The seven-asset book has its own files, named `markets_*.csv`, and its own end date in
`markets.py`. Its flags are in `reports/multi_asset_exceptions.csv`. The live forecast
always uses the newest data and keeps nothing here.

Yahoo can correct old prices. A fresh download that does not match the hash may give
slightly different results.
