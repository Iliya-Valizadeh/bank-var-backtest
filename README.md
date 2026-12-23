# bank-var-backtest

**Before the market opens each weekday, this repo publishes how much a book of seven assets could lose that day. The next morning it scores itself in public.**

Newest forecast and the score so far: [reports/live](reports/live/README.md). It started on 2026-12-22, so the record is still short.

![Each day's return against the limit published before it](reports/live/live.png)

Two books were tested on every trading day since early 2008, with the crisis and the
Covid crash in them. Here is what came out:

- A sold option can hide its risk. I built a book with an S&P 500 option, an interest
  rate swap and a currency forward. A model that only looks at small moves was beaten on
  167 days when 46 were expected. Pricing everything again under each past move was beaten
  on 44, and passes.
- A bad price can hide a failure. Yahoo's US dollar price is filed a day late. On it, the
  best model for the seven assets passes with 56 bad days. I checked it against the Bank of
  Canada, moved to the Federal Reserve's rates, and it had 61. The test allows 59.
- A crisis costs more than the weights suggest. A repeat of 2020 would cost the seven-asset
  book 15.81% of its value. Bank stocks are 35% of the money and 57.83% of the risk.

## In plain words

A bank must say how much it could lose tomorrow on a bad day. That number is called
[value at risk (VaR)](docs/glossary.md#value-at-risk-var). This repo works it out four
ways for two sample books: one of stocks, a bond, currencies, gold and commodities, and one
with an option, a swap and a currency forward. Then it counts how often the real loss was worse. A good model is beaten
about once in a hundred days, and those days should not come in a row.

## Try it

```bash
make setup
make demo     # simulated returns, no downloads and no keys
make verify   # rebuilds the test results from the committed files, no download
make live     # the next trading day's limit, from today's data
make report   # fetches everything and rebuilds every number (slow)
```

## Result

### Options and swaps

Each evening the book sells a one-month S&P 500 put on US$10 million of index and
[delta](docs/glossary.md#delta) hedges it. It also receives fixed on a C$10 million five-year
[interest rate swap](docs/glossary.md#interest-rate-swap) and buys US$2 million forward. The
design was [committed](docs/decisions/0008-options-and-swaps-book.md) before the first run.

![Daily result of the options book against two 99% limits](reports/figures/options_book.png)

| Model | Bad days (46 expected) | Kupiec p | Bunching p | Shortfall test p | Red-zone days |
|---|---|---|---|---|---|
| Delta only ([baseline](docs/glossary.md#baseline)) | 167 | 0.0000 | 0.0000 | 0.0005 | 1,700 |
| Delta plus [gamma and vega](docs/glossary.md#gamma-and-vega) | 64 | 0.0120 | 0.0730 | 0.0635 | 63 |
| [Full pricing](docs/glossary.md#full-pricing) | 44 | 0.7608 | 0.0084 | 0.8381 | 0 |
| Full pricing, moves scaled to today's volatility | 44 | 0.7608 | 0.0084 | 0.9000 | 0 |

- On 2020-03-16 the book lost C$548,774. The delta limit that day was C$36,065, and the scaled
  full pricing limit was C$803,662. Most of the loss came from volatility (C$371,737) and
  gamma (C$222,813), which a delta model cannot see.
- The Basel [attribution test](docs/glossary.md#profit-and-loss-attribution) agrees. Delta alone
  is green in 11 of 18 blocks of 250 days. With gamma and vega it is green in all 18.
- Full pricing gets the count right but not the timing. Its bad days still bunch, so in a
  sudden sell-off it is a day late.
- The two full pricing rows have the same count by chance. They share only 23 of those days.

### Seven assets

Seven assets, all in Canadian dollars, scored from 2008-02-20 to 2026-12-18. Each day's
99% limit uses only the days before it.

| Model | Bad days | Kupiec p | Bunching p | Most in 250 days | Red-zone days | Tail ratio |
|---|---|---|---|---|---|---|
| Historical, 250 days | 78 | 0.0000 | 0.0000 | 13 | 430 | 1.09 |
| Historical, 500 days | 72 | 0.0004 | 0.0000 | 19 | 440 | 1.07 |
| Normal, 250 days (baseline) | 104 | 0.0000 | 0.0000 | 15 | 697 | 1.22 |
| [GARCH](docs/glossary.md#garch) filtered, 500 days | 61 | 0.036 | 0.2555 | 8 | 0 | 1.04 |

- "Bad days" are [exceptions](docs/glossary.md#exception), days when the loss beat the
  limit. The [Kupiec test](docs/glossary.md#kupiec-test) accepts 34 to 59 of them.
- "Bunching p" is the [Christoffersen test](docs/glossary.md#christoffersen-test). A small
  value means bad days come in clusters.
- "Red-zone days" sat in the red [traffic light zone](docs/glossary.md#traffic-light-zones),
  where Basel adds the most capital.
- "Tail ratio" compares the real loss on the worst days with the forecast
  [expected shortfall (ES)](docs/glossary.md#expected-shortfall-es). Above 1 means the
  forecast was too small.

### What a crisis would do to it

![What each scenario does to the book](reports/figures/stress.png)

Six [stress scenarios](docs/glossary.md#stress-scenario) replay real market moves, and four
are round shocks. 2022 is the odd one: the bond fell together with the stocks, so it
did not help. A simulation of 10-day losses held up better than the daily models. Its 99%
limit was beaten in 6 of 411 periods, with 4.1 expected.

The results also come as a [risk pack](reports/) with five
[key risk indicators](docs/glossary.md#key-risk-indicator): an Excel workbook with live
formulas and four PowerPoint slides, both built by `make pack`.

### An AI agent that checks the prices

The late dollar price made me ask who checks the data. So I built an agent that does. It is
a small Gemini model with six read-only tools. It picks what to look at, writes down what
it saw for each kind of error, and then files a report.

I planted errors in real price tables and scored it once on 48 cases it had never seen,
next to fixed rules on the same tables:

| | Errors found | False alarms | Clean tables left alone |
|---|---|---|---|
| AI agent | 27 of 35 | 1 | 12 of 13 |
| Fixed rules | 33 of 35 | 17 | 11 of 13 |

The rules catch more, but they also call normal days errors, most of all in March 2020.
The agent looks at the other series first and leaves those days alone. Its weak spot is a
single wrong price that comes straight back, where it found 1 of 7. Next I would let the
rules flag and the agent decide.

On the practice cases two changes took it from 10 to 14 of 15 errors. I made the
instructions clearer, and I made it write one line of evidence for each check before its
verdict.

### The first two books

The project started with six bank stocks, alone and with a bond, over 3,744 days. The
story was the same: the GARCH filtered model did best and sat right on the line. The
tables are in [docs/first_two_books.md](docs/first_two_books.md).

## How I worked

- Evaluation plan: [docs/eval_plan.md](docs/eval_plan.md). It was written after the
  first run, and it says so.
- The weights of the seven assets and the whole options book were set before any result was
  seen. The agent was set
  up on 20 practice cases, committed, and only then scored on the 48 others.
- Decision records: [docs/decisions/](docs/decisions/).
- Bloomberg terminal checks, done only on the terminal: [docs/bloomberg_checks.md](docs/bloomberg_checks.md).
- A fifth model, scaled by option [implied volatility](docs/glossary.md#implied-volatility),
  runs only on a Bloomberg terminal from [terminal/](terminal/README.md). Its pass rules
  were written down before any Bloomberg data was seen.
- A test makes sure no forecast uses data from its own day or later, for every model.
- The GARCH variance code was checked against the `arch` package's own output.
- The Kupiec test is checked against the ranges usually quoted from Kupiec's paper, and the Basel zones
  against the exact binomial. Both coverage tests were run on 5,000 simulated histories
  to see how often they reject a true model: [docs/robustness.md](docs/robustness.md).
- The price fetch for the tests stops on a fixed date, and every daily flag is
  committed, so `make verify` rebuilds the test results with no download.
  CI runs it.
- Three of the weaknesses were tested instead of only listed: the quantile rule,
  the GARCH refit rate and a GARCH that reacts more to losses.

## How it works

```mermaid
flowchart LR
    A[Stock and fund prices] --> C[Daily returns in Canadian dollars]
    B[Central bank yields and currencies] --> C
    C --> D[Four books]
    D --> E[VaR and ES from the days before]
    E --> F[Bad days and tests]
    D --> S[Stress scenarios]
    F --> G[Reports, Excel and slides]
    S --> G
    E --> L[Live forecast each weekday]
```

1. `prices.py`, `boc.py` and `markets.py` fetch the prices, yields and currencies, and stop on
   bad rows.
2. `bonds.py` prices a 10-year bond from the yield each day to get its return.
3. `var_models.py` makes each day's VaR and ES from the 250 or 500 days before it.
4. `pricing.py` prices the option, the swap and the forward. `options_book.py` tests that book.
5. `backtest.py` marks exceptions and runs the Kupiec and Christoffersen tests.
6. `multi_asset.py` and `evaluate.py` write the numbers and the charts. Raw data is never
   committed.
7. `live.py` runs each weekday morning on GitHub and adds one line to the public record.

## What's weak

1. The pass or fail calls sit close to the line. A few bad days more or less flip a
   verdict, as the late dollar price showed.
2. The books, the risk limits and the scenarios are mine. The option uses one volatility for
   all strikes, so a real crash would cost it more.
3. The live record is young. It needs 250 scored days before it says anything about the
   model.
4. The agent was tested on planted errors, one per table. Real errors can be messier. It
   still lets most single wrong prices through.

The full list is in [docs/whats_weak.md](docs/whats_weak.md).

## Docs

- Tutorial: [docs/tutorial.md](docs/tutorial.md)
- How-to guides: [docs/how-to/](docs/how-to/)
- Reference: [docs/reference.md](docs/reference.md)
- Checks on the checks, with the simulation and sensitivity results: [docs/robustness.md](docs/robustness.md)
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
