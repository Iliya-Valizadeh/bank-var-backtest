# Reference

Facts to look up: commands, files and settings.

## Make targets

| Target | What it does |
|---|---|
| `make setup` | Installs the pinned packages with `uv` |
| `make lint` | Runs ruff and mypy |
| `make test` | Runs pytest with a coverage report for `src/` |
| `make eval` | Fetches data if needed, runs the [backtest](glossary.md#backtest) and writes `reports/` |
| `make report` | Same as `make eval` |
| `make demo` | Runs the backtest on simulated returns, with no downloads or keys |
| `make check-docs` | Runs the claims, readability, writing style, link and README checks |
| `make all` | Runs every step above in order |

To fetch prices and yields again, run `uv run python -m bank_var.evaluate --refresh`.

## Output files

| File | What it holds |
|---|---|
| `reports/metrics.json` | Every number in the README, plus the hashes of the data files used |
| `reports/figures/banks.png`, `banks_bond.png` | Daily return against [VaR](glossary.md#value-at-risk-var), and [exception](glossary.md#exception) counts, for each book |
| `reports/figures/banks_2020.png`, `banks_bond_2020.png` | Every model's VaR from February to April 2020 |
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
| `plots.py` | Draws the charts |
| `demo.py` | Runs the same backtest on simulated returns for `make demo` |

## Terminal kit

Code for a York Bloomberg terminal. The data stays there; see [terminal/README.md](../terminal/README.md).

| File | What it does |
|---|---|
| `terminal/iv_var.xlsx` | Pulls the data with `BDH` and runs the [implied volatility](glossary.md#implied-volatility) test in formulas |
| `terminal/iv_var.py` | The same test in Python, for BQuant |
| `terminal/make_workbook.py` | Builds the workbook |
