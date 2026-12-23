# Changelog

All notable changes to this project are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and each release matches a
git tag.

## [Unreleased]

### Added

- The challenger from the study now publishes its own limit each weekday, next to the live
  model's ([ADR 0010](docs/decisions/0010-daily-challenger.md)). Its two checks were set before
  they were run.
- A study of one [VaR](docs/glossary.md#value-at-risk-var) model taught by 64 markets, scored
  once on 2010 to 2026 after its
  [plan](docs/study_plan.md) was committed. It beat [GARCH](docs/glossary.md#garch) and a stronger
  rival ([results](docs/study_results.md)).
- A desk with credit risk: a corporate bond and a [credit default swap](docs/glossary.md#credit-default-swap) join the options and
  swaps book. It gets a daily limit, capital under OSFI's [standardized approach](docs/glossary.md#standardized-approach) and
  the Fed's 2026 market shock. The design was committed before the first run
  ([ADR 0009](docs/decisions/0009-capital-and-credit.md)).
- A second calculation of that capital and of the coverage tests, written in R. CI runs it.
- A book with a sold [put option](docs/glossary.md#put-option), an [interest rate swap](docs/glossary.md#interest-rate-swap) and a
  US dollar forward, under four risk models, with a formal test of [expected shortfall](docs/glossary.md#expected-shortfall-es) and
  the Basel attribution test. The design was committed before the first run
  ([ADR 0008](docs/decisions/0008-options-and-swaps-book.md)).
- A live forecast: each weekday before the market opens, a GitHub job publishes the next
  loss limit for the seven-asset book and scores the last one ([ADR 0007](docs/decisions/0007-live-forecast.md)).
- A third book of seven assets in Canadian dollars, scored from 2008 on, with ten
  [stress scenarios](docs/glossary.md#stress-scenario), simulated 10-day losses and the share of risk from each asset
  ([ADR 0006](docs/decisions/0006-seven-assets-and-currency-source.md)).
- A risk pack: an Excel workbook and four slides with five [key risk indicators](docs/glossary.md#key-risk-indicator).
- An AI agent that checks market data for errors, scored against fixed rules on planted
  errors.
- `reports/exceptions.csv`, a 0 or 1 for each day, book and model, and `make verify`,
  which rebuilds the [exception](docs/glossary.md#exception) counts, [Kupiec](docs/glossary.md#kupiec-test) and Christoffersen p-values and Basel zones
  in `reports/metrics.json` from it with no download. CI runs it.
- `make robustness`: the Kupiec and Christoffersen tests run on 5,000 simulated
  histories, and the models rerun with other quantile rules, other [GARCH](docs/glossary.md#garch) refit
  rates and an asymmetric GARCH (GJR). Results are in [robustness.md](docs/robustness.md).
- A headline chart: exceptions per model against the range the
  [Kupiec test](docs/glossary.md#kupiec-test) accepts.
- Basel zones for 14 non-overlapping 250-day blocks, and the range of exception counts
  that the Kupiec test accepts, in `reports/metrics.json`.
- Tests of the Kupiec ranges usually quoted from his paper, of the Basel zones against the exact binomial, and
  of the tests' rejection rates on simulated data.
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

- The price fetch stops before 2026-12-02. It used to stop at today's date, so a rerun
  on a later day would have scored different days than the published numbers.
- Results are reported per book. The bank-only numbers for the first three models are
  unchanged.

### Fixed

- The live job stops when the price source has lost a trading day. On December 23, 2026 it had
  not, and one published line is slightly too high ([row 28](docs/whats_weak.md)).
- The live forecast can no longer add a line for a day that has already started. Yahoo
  sometimes has no close for the last day overnight, and a run at that hour would have dated
  a line back. The job now tries in the evening first and twice more in the morning.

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

### Fixed

- The two charts in the Excel risk pack. Each row was drawn as its own line, so the return
  and the VaR could not be read. The numbers in the sheets were right.

