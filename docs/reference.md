# Reference

Facts to look up: commands, files and settings.

## Make targets

| Target | What it does |
|---|---|
| `make setup` | Installs the pinned packages with `uv` |
| `make lint` | Runs ruff and mypy |
| `make test` | Runs pytest with a coverage report for `src/` |
| `make eval` | Fetches data if needed, runs the [backtest](glossary.md#backtest) and writes `reports/` |
| `make robustness` | Runs the simulations and sensitivity checks and writes `reports/robustness.json`. Slow: about half an hour |
| `make multi` | Backtests the seven-asset book, runs the stress scenarios and writes `reports/multi_asset.json` |
| `make options` | Backtests the options and swaps book and writes `reports/options_book.json` |
| `make desk` | Runs the desk with credit risk: daily limit, regulatory capital and the Fed's shock. About a minute |
| `make r-check` | Works the desk's capital and every coverage test out again in R. Needs R with `jsonlite` |
| `make pack` | Builds the Excel workbook and the slides from the seven-asset results |
| `make agent` | Scores the data agent on the test cases. Needs `GEMINI_API_KEY` and takes about a quarter of an hour |
| `make live` | Publishes the next trading day's limit from both models and scores the last one |
| `make verify` | Rebuilds the flag-based numbers of every book from the committed CSV files. No download, a few seconds |
| `make report` | `make eval`, `make robustness`, `make multi`, `make options`, `make desk` and `make pack` |
| `make demo` | Runs the backtest on simulated returns, with no downloads or keys |
| `make check-docs` | Runs the claims, readability, writing style, link and README checks |
| `make all` | Runs every step above in order |

To fetch prices and yields again, run `uv run python -m bank_var.evaluate --refresh` or
`uv run python -m bank_var.multi_asset --refresh`.

## Output files

| File | What it holds |
|---|---|
| `reports/metrics.json` | Every number in the README, plus the hashes of the data files used |
| `reports/exceptions.csv` | A 0 or 1 for each scored day, book and model: the day's loss was beyond the 99% [VaR](glossary.md#value-at-risk-var). `make verify` reads it |
| `reports/robustness.json` | Simulated rejection rates of the tests, and the sensitivity runs. See [robustness.md](robustness.md) |
| `reports/figures/headline.png` | Exceptions per model and book against the range the [Kupiec test](glossary.md#kupiec-test) accepts |
| `reports/figures/banks.png`, `banks_bond.png` | Daily return against [VaR](glossary.md#value-at-risk-var), and [exception](glossary.md#exception) counts, for each book |
| `reports/figures/banks_2020.png`, `banks_bond_2020.png` | Every model's VaR from February to April 2020 |
| `reports/multi_asset.json` | Every seven-asset number: tests, latest risk, stress losses and the currency check |
| `reports/multi_asset_exceptions.csv` | The same 0 or 1 flags for the seven-asset book |
| `reports/multi_asset_last_year.csv` | The last 250 days of returns, VaR and [ES](glossary.md#expected-shortfall-es), for the workbook |
| `reports/risk_pack.xlsx`, `risk_pack.pptx` | The risk pack, with [key risk indicators](glossary.md#key-risk-indicator) |
| `reports/figures/stress.png` | Loss in each [stress scenario](glossary.md#stress-scenario), split by asset |
| `reports/agent_tune.json`, `agent_test.json` | What the data agent and the fixed rules found on each case |
| `reports/live/forecasts.csv`, `challenger.csv` | One line per published forecast, from the live model and from the challenger. Lines are added and never edited |
| `data/raw/prices_yahoo.csv`, `yields_boc.csv` | The fetched data. Not committed. |

## Package

| Module | What it does |
|---|---|
| `prices.py` | Fetches prices from Yahoo, caches them, checks them and builds daily returns |
| `boc.py` | Fetches the 10-year Government of Canada yield from the Bank of Canada |
| `bonds.py` | Prices a 10-year bond from the yield and gives its daily return |
| `var_models.py` | Historical, normal and [GARCH](glossary.md#garch) filtered VaR and [ES](glossary.md#expected-shortfall-es), using only past days |
| `backtest.py` | Exceptions, the [Kupiec test](glossary.md#kupiec-test), the [Christoffersen test](glossary.md#christoffersen-test), Basel zones and the ES ratio |
| `evaluate.py` | Builds both books, runs the backtest for `make eval` and writes the files above |
| `verify.py` | Rebuilds the published test results from `exceptions.csv` for `make verify` |
| `robustness.py` | Simulates the tests, and reruns the models with other settings, for `make robustness` |
| `markets.py` | Fetches the seven assets and turns them into Canadian dollar returns |
| `multi_asset.py` | Backtests the seven-asset book and measures where its risk comes from |
| `scenarios.py` | The stress scenarios and the simulated 10-day losses |
| `risk_pack.py` | Writes the workbook and the slides |
| `data_cases.py` | Plants known errors in real price tables and scores what was found |
| `data_agent.py` | The AI agent, its tools and the fixed rules it is compared with |
| `live.py` | The public forecast and its score |
| `plots.py` | Draws the charts |
| `demo.py` | Runs the same backtest on simulated returns for `make demo` |

## Study scripts

Everything in `study/` belongs to the [64-market study](study_results.md).

| File | What it does |
|---|---|
| `run.py` | Runs the whole study from the public data |
| `daily_train.py` | Teaches the challenger's models for the daily run, once a year |
| `daily_publish.py` | Publishes the challenger's limit for the next trading day |
| `daily_check.py` | Scores the challenger once on the seven-asset book's own past |

## Terminal kit

Code for a York Bloomberg terminal. The data stays there; see [terminal/README.md](../terminal/README.md).

| File | What it does |
|---|---|
| `terminal/iv_var.xlsx` | Pulls the data with `BDH` and runs the [implied volatility](glossary.md#implied-volatility) test in formulas |
| `terminal/iv_var.py` | The same test in Python, for BQuant |
| `terminal/make_workbook.py` | Builds the workbook |
