# bank-var-backtest

Daily [value at risk](docs/glossary.md#value-at-risk-var) for a book of six Canadian bank stocks, backtested against the losses that followed.

## In plain words

Banks must guess how much they could lose tomorrow on a bad day. This repo makes that
guess three simple ways for a book of six big Canadian bank stocks, once a day from
2012 to 2026. Then it counts how often the real loss was worse than the guess, and
asks whether that happened more often than the guess promised.

## Try it

```bash
make setup
make demo     # simulated returns, no downloads and no keys
make report   # fetches prices from Yahoo Finance and rebuilds every number below
```

## Result

Each model gives a one-day 99% [value at risk (VaR)](docs/glossary.md#value-at-risk-var)
from only the days before. All three are scored on the same 3,744 trading days, from
2012-01-03 to 2026-12-01. If a model is right, about 37.4
[exception](docs/glossary.md#exception) days are expected.

| Model | Exceptions | Share of days | Kupiec p-value | Most in any 250 days | Zone on 2026-12-01 |
|---|---|---|---|---|---|
| Historical, 250 days | 55 | 1.47% | 0.007 | 11 | amber |
| Historical, 500 days | 49 | 1.31% | 0.0699 | 12 | amber |
| Normal, 250 days ([baseline](docs/glossary.md#baseline)) | 97 | 2.59% | 0.0000 | 17 | red |

- "Historical" is [historical simulation](docs/glossary.md#historical-simulation).
  "Normal" assumes returns follow a bell curve.
- All three models were beaten more often than 1 day in 100. <!-- not-a-claim -->
- The [Kupiec test](docs/glossary.md#kupiec-test) rejects the 250-day historical model
  and the normal model at the 5% level. It does not reject the 500-day historical
  model (p = 0.0699). That model still had the most exceptions of the three in early
  2020: 12 in 250 days.
- The normal model sat in the red [traffic light zone](docs/glossary.md#traffic-light-zones)
  on 853 of the 3,495 trailing 250-day windows. Its worst window ended in September
  2015, not in 2020.

![Daily return of the book against the 250-day historical VaR, and the trailing 250-day exception count for each model](reports/figures/pnl_vs_var.png)

Look at early 2020 in the top panel. The VaR line drops only after the losses have
already happened, so the first big loss days of March 2020 are all exceptions.

## How I worked

- Evaluation plan: [docs/eval_plan.md](docs/eval_plan.md). It was written after the
  first run, and it says so.
- Decision records: [docs/decisions/](docs/decisions/).
- Bloomberg terminal checks, done only on the terminal: [docs/bloomberg_checks.md](docs/bloomberg_checks.md).
- A test makes sure no forecast uses data from its own day or later.

## How it works

```mermaid
flowchart LR
    A[Yahoo prices, fetched at run time] --> B[Daily total returns]
    B --> C[Equal-weight book return]
    C --> D[VaR from the days before]
    D --> E[Exceptions and tests]
    E --> F[reports/metrics.json and chart]
```

1. `prices.py` fetches adjusted closes and dividends and stops on bad rows.
2. Each day's book return is the average of the six stock returns.
3. `var_models.py` makes each day's VaR from the 250 or 500 days before it.
4. `backtest.py` marks exceptions, runs the Kupiec test and sorts each window into zones.
5. `evaluate.py` writes the numbers and the chart. Raw prices are never committed.

## What's weak

1. One price source. Yahoo's data is checked against itself, not against a second
   source, until the Bloomberg check is done.
2. The book holds only bank stocks, equal weight, reset each day. A bond leg comes next.
3. Only the share of exceptions is tested so far, not whether they bunch together.

The full list is in [docs/whats_weak.md](docs/whats_weak.md).

## Docs

- Tutorial: [docs/tutorial.md](docs/tutorial.md)
- How-to guides: [docs/how-to/](docs/how-to/)
- Reference: [docs/reference.md](docs/reference.md)
- Explanation: [docs/explanation.md](docs/explanation.md)
- Glossary: [docs/glossary.md](docs/glossary.md)
- Model card: [MODEL_CARD.md](MODEL_CARD.md)
- Changes: [CHANGELOG.md](CHANGELOG.md)

## Repo map

<!-- repo-map:start -->
| Path | What it holds |
|---|---|
| `.github/` | CI workflows and GitHub settings |
| `CLAIMS.md` | Every number in the docs, with its source file and command |
| `data/` | Small data files, or scripts that download the data |
| `docs/` | Evaluation plan, decisions, glossary and the four kinds of docs |
| `Makefile` | One command for each step: setup, lint, test, eval, demo |
| `reports/` | Generated results, including metrics.json |
| `src/` | The package code |
| `tests/` | Unit and data tests |
| `tools/` | Checks for claims, readability, writing style and links |
<!-- repo-map:end -->

## License

MIT. See [LICENSE](LICENSE).
