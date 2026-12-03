# Changelog

All notable changes to this project are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and each release matches a
git tag.

## [Unreleased]

### Added

- A terminal kit in `terminal/`: an Excel workbook of `BDH` formulas and a Python
  script that test a model scaled by [implied volatility](docs/glossary.md#implied-volatility)
  on a Bloomberg terminal. Only pass or fail lines leave the terminal (ADR 0005).
- A second book: 60% bank stocks and 40% in a 10-year Government of Canada bond,
  priced from the Bank of Canada benchmark yield.
- [Filtered historical simulation](docs/glossary.md#filtered-historical-simulation)
  with [GARCH](docs/glossary.md#garch), refitted every 21 trading days.
- [Expected shortfall (ES)](docs/glossary.md#expected-shortfall-es) at 97.5% for every
  model, and a simple ES ratio check.
- The [Christoffersen test](docs/glossary.md#christoffersen-test) of independence and
  conditional coverage.
- A chart of every model's [VaR](docs/glossary.md#value-at-risk-var) from February to April 2020.

### Changed

- Results are reported per book. The bank-only numbers for the first three models are
  unchanged.

## First commit, 2026-12-02 (not tagged)

### Added

- Project skeleton generated from `ds-project-standard`.
- Price fetch from Yahoo Finance with a cache, a file hash and data checks.
- Historical (250 and 500 days) and normal VaR,
  with a rolling forecast that uses only past days.
- Exceptions, the [Kupiec test](docs/glossary.md#kupiec-test) and Basel zones, with
  tests for each.
- `make report` writes `reports/metrics.json` and one chart. `make demo` runs offline.

### Removed

- The template's worked example and its ML Test Score page, which described that
  example and not this project.
