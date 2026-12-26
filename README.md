# bank-var-backtest

**Before the market opens each weekday, this repo publishes how much a book of seven assets could lose that day, and scores itself the next morning. Behind it are three trading books tested on every day since early 2008.**

The 2008 crisis and the Covid crash are both in those years. Here is what came out:

- One model can learn from many markets. I taught it 64 of them and committed the
  [plan](docs/study_plan.md) before the test. On 2010 to 2026 its 99% line scored 5.1% better than
  [GARCH](docs/glossary.md#garch) and was crossed on 1.00% of days. [Results](docs/study_results.md).
- A sold option can hide its risk. I built a book with an S&P 500 option, an interest
  rate swap and a currency forward. [Delta](docs/glossary.md#delta) [VaR](docs/glossary.md#value-at-risk-var) had 167
  [exceptions](docs/glossary.md#exception) when 46 were expected. [Full revaluation](docs/glossary.md#full-pricing) had 44 and
  passes the Kupiec and [expected shortfall](docs/glossary.md#expected-shortfall-es) tests.
  It fails a third one, because its bad days still come in bunches.
- A bad price can hide a failure. Yahoo's US dollar price is filed a day late. On it, the
  best model for the seven assets passes with 56 exceptions. I checked it against the Bank of
  Canada, moved to the Federal Reserve's rates, and it had 61. The test allows 59.
- A hedge can fail when it is needed. I added a corporate bond with a
  [credit default swap](docs/glossary.md#credit-default-swap) covering 60% of it. In the Federal
  Reserve's 2026 market shock the swap pays back only 23.2% of what the bond loses on credit.
- A crisis costs more than the weights suggest. A repeat of 2020 would cost the seven-asset
  book 15.81% of its value. Bank stocks are 35% of the money and 57.83% of the risk.

## Live forecast

It started on 2026-12-22, so the record is still short.
The challenger that won the [64-market study](docs/study_results.md) has its own limit there too.
[Newest forecast and the score so far](reports/live/README.md).

![Each day's return against the limit published before it](reports/live/live.png)

## In plain words

A bank must say how much it could lose tomorrow on a bad day. That number is called
[value at risk (VaR)](docs/glossary.md#value-at-risk-var). This repo works it out four
ways for two sample books: one of stocks, a bond, currencies, gold and commodities, and one
with an option, a swap and a currency forward. Then it counts how often the real loss was worse. A good model is beaten
about once in a hundred days, and those days should not come in a row. A third book adds
credit. For that one it also works out the capital a Canadian bank would have to hold.

## Try it

```bash
make setup
make demo     # simulated returns, no downloads and no keys
make verify   # rebuilds the test results from the committed files, no download
make live     # the next trading day's limit, from today's data
make report   # fetches everything and rebuilds every number (slow)
```

## Result

| | Options and swaps book | Seven-asset book |
|---|---|---|
| Positions | Sold S&P 500 put with a delta hedge, five-year receive-fixed swap, bought US dollar forward | 35% bank stocks, 15% US stocks, 25% bond, 10% US dollars, 5% each in euros, gold and commodities |
| VaR and [ES](docs/glossary.md#expected-shortfall-es) | 99% one-day VaR and 97.5% ES | The same |
| Main model | Full revaluation of 500 past moves, scaled by EWMA volatility (decay 0.94) | [GARCH](docs/glossary.md#garch)(1,1) with a constant mean and normal errors on the book's return, refitted every 21 days, then 500 filtered past shocks | <!-- not-a-claim -->
| Pricing | Black-Scholes for the put, a bootstrapped Canada curve for the swap, interest parity for the forward | A new 10-year par bond each day, priced from its yield. Funds and stocks at adjusted closes |
| ES test | Acerbi and Szekely's second test, 2,000 simulations | Real loss over forecast ES | <!-- not-a-claim -->

### One model taught by 64 markets

Stocks, currencies, bonds and oil teach one model how big tomorrow's move will be. The
[plan and the code](docs/study_plan.md) were committed before the test years were scored,
and the test ran once.

| Against | Change in [quantile loss](docs/glossary.md#quantile-loss) | 95% interval |
|---|---|---|
| GARCH fitted to each market | 5.1% lower | 2.6% to 8.0% lower |
| A stronger GARCH that sees the VIX | 2.7% lower | 1.5% to 3.9% lower |

![Loss of each model against GARCH](reports/figures/study.png)

The lead comes from rough years such as 2020 and 2011. In 2022 it was level with GARCH and
in 2026 so far it is 1.2% worse. [Every model, year and limit](docs/study_results.md).

### Options and swaps

Each evening the book sells a one-month S&P 500 put on US$10 million of index and
[delta](docs/glossary.md#delta) hedges it. It also receives fixed on a C$10 million five-year
[interest rate swap](docs/glossary.md#interest-rate-swap) and buys US$2 million forward. The
design was [committed](docs/decisions/0008-options-and-swaps-book.md) before the first run.

![Daily result of the options book against two 99% limits](reports/figures/options_book.png)

| Model | Exceptions (46 expected) | Kupiec p | Christoffersen p | ES test p | Red-zone days |
|---|---|---|---|---|---|
| Delta ([baseline](docs/glossary.md#baseline)) | 167 | 0.0000 | 0.0000 | 0.0005 | 1,700 |
| Delta plus [gamma and vega](docs/glossary.md#gamma-and-vega) | 64 | 0.0120 | 0.0730 | 0.0635 | 63 |
| Full revaluation, 500-day historical | 44 | 0.7608 | 0.0084 | 0.8381 | 0 |
| Full revaluation, scaled to current volatility (main model) | 44 | 0.7608 | 0.0084 | 0.9000 | 0 |

- On 2020-03-16 the book lost C$548,774. Delta VaR that day was C$36,065, and the main
  model's was C$803,662. Most of the loss came from volatility (C$371,737) and
  gamma (C$222,813), which delta cannot see.
- The Basel [attribution test](docs/glossary.md#profit-and-loss-attribution) agrees. Delta alone
  is green in 11 of 18 blocks of 250 days. With gamma and vega it is green in all 18.
- Full revaluation gets the count right but not the timing. Its exceptions still cluster, so
  in a sudden sell-off it is a day late.
- The last two rows have the same count by chance. They share only 23 of those days.

### A desk with credit risk: capital and the Fed's shock

The desk holds the options and swaps book plus US$5 million of a Baa corporate bond and
US$3 million of default protection on it. I
[wrote the design down](docs/decisions/0009-capital-and-credit.md) and committed it before the first run.

![Capital, the Fed's shock, ten bad days and one bad day for the same desk](reports/figures/desk_capital.png)

| On 2026-12-18, in Canadian dollars | |
|---|---|
| 99% VaR for the next day | 404,567 |
| 97.5% ES over ten days | 1,232,545 |
| Loss in the Fed's 2026 severely adverse market shock | 2,415,738 |
| Capital under OSFI's [standardized approach](docs/glossary.md#standardized-approach) (the FRTB rules) | 2,501,851 |

- Before the run I wrote down the order I expected: ten bad days, then the Fed's shock, then
  the capital. It came out that way.
- The option is delta hedged, so its delta charge is zero. Its
  [curvature](docs/glossary.md#curvature) is still 42.5% of all the capital.
- The daily limit had 44 exceptions in 4,604 days, with 46.0 expected. It passes both Kupiec
  (p = 0.7608) and Christoffersen (p = 0.4428).
- The rule barely reacts to a crisis. Over 220 dates since 2008 the highest capital was 1.5
  times the lowest. The daily VaR went up 30.9 times and peaked on 2020-03-17.
- The capital code gives the same answers as the examples printed in OSFI's guideline. A
  separate program [written in R](r/challenger.R) works out the capital and the coverage tests
  again on every commit.

### Seven assets

Seven assets, all in Canadian dollars, scored from 2008-02-20 to 2026-12-18. Each day's
99% limit uses only the days before it.

| Model | Exceptions | Kupiec p | Christoffersen p | Most in 250 days | Red-zone days | ES ratio |
|---|---|---|---|---|---|---|
| Historical, 250 days | 78 | 0.0000 | 0.0000 | 13 | 430 | 1.09 |
| Historical, 500 days | 72 | 0.0004 | 0.0000 | 19 | 440 | 1.07 |
| Normal, 250 days (baseline) | 104 | 0.0000 | 0.0000 | 15 | 697 | 1.22 |
| [GARCH](docs/glossary.md#garch) filtered, 500 days | 61 | 0.036 | 0.2555 | 8 | 0 | 1.04 |

- The [Kupiec test](docs/glossary.md#kupiec-test) checks the number of exceptions and accepts 34 to 59.
  The [Christoffersen test](docs/glossary.md#christoffersen-test) checks that they do not cluster.
- "Red-zone days" sat in the red [traffic light zone](docs/glossary.md#traffic-light-zones),
  where Basel adds the most capital.
- "ES ratio" compares the real loss on the worst days with the forecast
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

The late dollar price made me ask who checks the data, so I built an agent that does. On 48
unseen price tables it found 27 of 35 planted errors with 1 false alarm. Fixed rules found
33 with 17 false alarms. How it works and where it fails: [docs/data_agent.md](docs/data_agent.md).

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
    C --> D[Five books]
    D --> E[VaR and ES from the days before]
    E --> F[Exceptions and tests]
    D --> S[Stress scenarios]
    D --> K[Regulatory capital, checked in R]
    F --> G[Reports, Excel and slides]
    S --> G
    K --> G
    E --> L[Live forecast each weekday]
```

1. `prices.py`, `boc.py` and `markets.py` fetch the prices, yields and currencies, and stop on
   bad rows.
2. `bonds.py` prices a 10-year bond from the yield each day to get its return.
3. `var_models.py` makes each day's VaR and ES from the 250 or 500 days before it.
4. `pricing.py` prices the option, the swap and the forward. `options_book.py` tests that book.
   `credit.py` prices the bond and the default swap. `desk.py` tests the whole desk, and
   `capital.py` holds the regulator's rule.
5. `backtest.py` marks exceptions and runs the Kupiec and Christoffersen tests.
6. `multi_asset.py` and `evaluate.py` write the numbers and the charts. Raw data is never
   committed.
7. `live.py` runs each weekday on GitHub, before the next market open, and adds one line to
   the public record. `study/daily_publish.py` adds the challenger's line first.

## What's weak

1. The pass or fail calls sit close to the line. A few exceptions more or less flip a
   verdict, as the late dollar price showed.
2. The books, the risk limits and the scenarios are mine. The option uses one volatility for
   all strikes, so a real crash would cost it more. The credit spread comes from an index of
   long bonds, because daily default swap prices are not free.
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
| `r/` | An R program that recomputes the capital and the coverage tests |
| `reports/` | Generated results, including metrics.json |
| `src/` | The package code |
| `study/` | A test of new models on 64 markets. The plan is in `docs/study_plan.md`, the results in `docs/study_results.md` |
| `terminal/` | Code and formulas for the Bloomberg terminal test; no data |
| `tests/` | Unit and data tests |
| `tools/` | Checks for claims, readability, writing style and links |
<!-- repo-map:end -->

## License

MIT. See [LICENSE](LICENSE).
