# bank-var-backtest

Daily [value at risk](docs/glossary.md#value-at-risk-var) for a book of six Canadian bank stocks, with and without a Canada bond, backtested against the losses that followed.

## In plain words

Banks must guess how much they could lose tomorrow on a bad day. This repo makes that
guess four ways, once a day from 2012 to 2026, for two books: six big Canadian bank
stocks, and the same stocks with a Canada government bond. Then it counts how often
the real loss was worse than the guess, and checks whether those bad days came too
often or bunched together.

## Try it

```bash
make setup
make demo     # simulated returns, no downloads and no keys
make report   # fetches prices and yields and rebuilds every number below
```

## Result

Each model gives a one-day 99% [VaR](docs/glossary.md#value-at-risk-var) and a 97.5%
[expected shortfall (ES)](docs/glossary.md#expected-shortfall-es) from only the days
before. All are scored on the same 3,744 trading days, from 2012-01-03 to 2026-12-01.
If a model is right, about 37.4 [exception](docs/glossary.md#exception) days are
expected.

Six bank stocks, equal weight:

| Model | Exceptions | Kupiec p | Bunching p | Most in 250 days | Red-zone windows | ES ratio |
|---|---|---|---|---|---|---|
| Historical, 250 days | 55 | 0.007 | 0.0001 | 11 | 238 | 1.1 |
| Historical, 500 days | 49 | 0.0699 | 0.0004 | 12 | 259 | 1.06 |
| Normal, 250 days ([baseline](docs/glossary.md#baseline)) | 97 | 0.0000 | 0.0000 | 17 | 853 | 1.29 |
| [GARCH](docs/glossary.md#garch) filtered, 500 days | 50 | 0.0497 | 0.7009 | 9 | 0 | 1.02 |

60% in the bank stocks and 40% in a 10-year Government of Canada bond:

| Model | Exceptions | Kupiec p | Bunching p | Most in 250 days | Red-zone windows | ES ratio |
|---|---|---|---|---|---|---|
| Historical, 250 days | 58 | 0.0018 | 0.0000 | 12 | 342 | 1.11 |
| Historical, 500 days | 51 | 0.0348 | 0.0006 | 11 | 233 | 1.06 |
| Normal, 250 days ([baseline](docs/glossary.md#baseline)) | 91 | 0.0000 | 0.0000 | 17 | 777 | 1.27 |
| GARCH filtered, 500 days | 51 | 0.0348 | 0.7274 | 7 | 0 | 1.06 |

How to read the columns:

- "Kupiec p" is the [Kupiec test](docs/glossary.md#kupiec-test). Below 0.05 means too <!-- not-a-claim -->
  many exceptions to be bad luck. <!-- not-a-claim -->
- "Bunching p" is the [Christoffersen test](docs/glossary.md#christoffersen-test) of
  independence. Below 0.05 means exceptions come in clusters. <!-- not-a-claim -->
- "Red-zone windows" counts the 3,495 trailing 250-day windows that sat in the red
  [traffic light zone](docs/glossary.md#traffic-light-zones).
- "ES ratio" is the mean real loss over the mean forecast ES on the days the loss beat
  the 97.5% VaR. Above 1 means ES was too small.

What the numbers say:

- Only the GARCH filtered model
  ([filtered historical simulation](docs/glossary.md#filtered-historical-simulation))
  has exceptions that do not bunch. It never reaches the red zone, and its ES ratio is
  the closest to 1 on the bank book.
- It still fails the Kupiec test at the 5% level on both books, by a small margin on
  the bank book (p = 0.0497).
- Adding the bond cut the average VaR but not the share of exceptions. The worst
  250 days of the 250-day historical model on that book ended on 2022-10-11. Over
  those days the 10-year yield more than doubled, so the bond fell with the stocks.

![Daily return of the 60/40 book against the 250-day historical VaR, and the trailing 250-day exception count for each model](reports/figures/banks_bond.png)

![Daily return of the 60/40 book against each model's VaR, February to April 2020](reports/figures/banks_bond_2020.png)

In the second chart, the GARCH filtered VaR jumps within a day of the first big
losses in March 2020, while the other three lines move slowly. It also jumps after
the big gain on 2020-03-13, because the model treats a large move either way as a sign
of risk.

## How I worked

- Evaluation plan: [docs/eval_plan.md](docs/eval_plan.md). It was written after the
  first run, and it says so.
- Decision records: [docs/decisions/](docs/decisions/).
- Bloomberg terminal checks, done only on the terminal: [docs/bloomberg_checks.md](docs/bloomberg_checks.md).
- A fifth model, scaled by option [implied volatility](docs/glossary.md#implied-volatility),
  runs only on a Bloomberg terminal from [terminal/](terminal/README.md). Its pass rules
  were written down before any Bloomberg data was seen.
- A test makes sure no forecast uses data from its own day or later, for every model.
- The GARCH variance code was checked against the `arch` package's own output.

## How it works

```mermaid
flowchart LR
    A[Yahoo prices] --> C[Daily returns]
    B[Bank of Canada yields] --> C
    C --> D[Two books]
    D --> E[VaR and ES from the days before]
    E --> F[Exceptions and tests]
    F --> G[reports/metrics.json and charts]
```

1. `prices.py` and `boc.py` fetch prices and the 10-year yield, and stop on bad rows.
2. `bonds.py` prices a 10-year bond from the yield each day to get its return.
3. `var_models.py` makes each day's VaR and ES from the 250 or 500 days before it.
4. `backtest.py` marks exceptions and runs the Kupiec and Christoffersen tests.
5. `evaluate.py` writes the numbers and the charts. Raw data is never committed.

## What's weak

1. One price source. Yahoo's data is checked against itself, not against a second
   source, until the Bloomberg check is done.
2. The bond is made up: a new 10-year par bond each day, priced from the benchmark
   yield. It is not a real bond with its own price.
3. The GARCH model reacts to big gains as much as to big losses.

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
| `terminal/` | Code and formulas for the Bloomberg terminal test; no data |
| `tests/` | Unit and data tests |
| `tools/` | Checks for claims, readability, writing style and links |
<!-- repo-map:end -->

## License

MIT. See [LICENSE](LICENSE).
