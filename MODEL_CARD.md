# Model card: bank-var-backtest

Short form of the model card from Mitchell et al., "Model Cards for Model Reporting"
(https://arxiv.org/abs/1810.03993). Every number here needs a row in
[CLAIMS.md](CLAIMS.md).

## Model details

Four one-day 99% [value at risk (VaR)](docs/glossary.md#value-at-risk-var) models,
each with a 97.5% [expected shortfall (ES)](docs/glossary.md#expected-shortfall-es):
[historical simulation](docs/glossary.md#historical-simulation) on the last 250 days,
the same on the last 500 days, a normal curve on the last 250 days, and
[filtered historical simulation](docs/glossary.md#filtered-historical-simulation)
with [GARCH](docs/glossary.md#garch) on the last 500 days. Built by Iliya Valizadeh.
Version 0.1.0 plus the unreleased changes in [CHANGELOG.md](CHANGELOG.md). MIT license.

## Intended use

A worked example of how VaR and ES models are [backtested](docs/glossary.md#backtest).
It is not a risk system, and its numbers should not guide real trades or capital.

## Factors

Results differ by period (calm years, 2008, 2015, March 2020, 2022) and by book: the bank
stocks alone, with a bond, or seven assets.

## Metrics

[Exception](docs/glossary.md#exception) counts, the
[Kupiec test](docs/glossary.md#kupiec-test), the
[Christoffersen test](docs/glossary.md#christoffersen-test), Basel
[traffic light zones](docs/glossary.md#traffic-light-zones) and a simple ES ratio. See
[the evaluation plan](docs/eval_plan.md).

## Evaluation data

Daily returns of two books, scored on each day from 2012-01-03 to 2026-12-01: six TSX
bank stocks at equal weight, and the same stocks with a 10-year Government of Canada
bond. A third book of seven assets is scored from 2008-02-20 to 2026-12-18, and one more
forecast is published each weekday in [reports/live](reports/live/README.md). The challenger from
the [64-market study](docs/study_results.md) publishes one there too.

## Training data

Each day's forecast uses only the 250 or 500 days before it. The GARCH parameters are
refitted on the last 500 days every 21 trading days.

## Results

See the tables in the [README](README.md#result) and in
[docs/first_two_books.md](docs/first_two_books.md).

## Ethical considerations

None direct: the data is public market prices and yields, and no person is scored.

## Caveats and recommendations

The full list of limits is in [docs/whats_weak.md](docs/whats_weak.md).
