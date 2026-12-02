# Model card: bank-var-backtest

Short form of the model card from Mitchell et al., "Model Cards for Model Reporting"
(https://arxiv.org/abs/1810.03993). Every number here needs a row in
[CLAIMS.md](CLAIMS.md).

## Model details

Three one-day 99% [value at risk (VaR)](docs/glossary.md#value-at-risk-var) models:
[historical simulation](docs/glossary.md#historical-simulation) on the last 250 days,
the same on the last 500 days, and a normal curve on the last 250 days. Built by Iliya
Valizadeh. Version 0.1.0. MIT license.

## Intended use

A worked example of how a VaR model is [backtested](docs/glossary.md#backtest). It is
not a risk system, and its numbers should not guide real trades or capital.

## Factors

Results differ by period: calm years, the 250 days to September 2015, and March 2020 give
very different [exception](docs/glossary.md#exception) counts. They also depend on the book, which is narrow.

## Metrics

Exception counts, the [Kupiec test](docs/glossary.md#kupiec-test) and Basel
[traffic light zones](docs/glossary.md#traffic-light-zones). See
[the evaluation plan](docs/eval_plan.md).

## Evaluation data

Daily returns of an equal-weight book of six TSX bank stocks, scored on each day from
2012-01-03 to 2026-12-01.

## Training data

None in the usual sense. Each day's VaR is computed from the 250 or 500 days before it.

## Results

See the table in the [README](README.md#result).

## Ethical considerations

None direct: the data is public market prices and no person is scored.

## Caveats and recommendations

The full list of limits is in [docs/whats_weak.md](docs/whats_weak.md).
