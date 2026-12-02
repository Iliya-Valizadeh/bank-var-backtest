# Reference

Facts to look up: commands, files and settings.

## Make targets

| Target | What it does |
|---|---|
| `make setup` | Installs the pinned packages with `uv` |
| `make lint` | Runs ruff and mypy |
| `make test` | Runs pytest with a coverage report for `src/` |
| `make eval` | Fetches prices if needed, runs the [backtest](glossary.md#backtest) and writes `reports/` |
| `make report` | Same as `make eval` |
| `make demo` | Runs the backtest on simulated returns, with no downloads or keys |
| `make check-docs` | Runs the claims, readability, writing style, link and README checks |
| `make all` | Runs every step above in order |

To fetch prices again, run `uv run python -m bank_var.evaluate --refresh`.

## Output files

| File | What it holds |
|---|---|
| `reports/metrics.json` | Every number in the README, plus the hash of the price file used |
| `reports/figures/pnl_vs_var.png` | The README chart |
| `data/raw/prices_yahoo.csv` | The fetched prices. Not committed. |

## Package

| Module | What it does |
|---|---|
| `prices.py` | Fetches prices from Yahoo, caches them, checks them and builds daily returns |
| `var_models.py` | Historical and normal [VaR](glossary.md#value-at-risk-var), and the rolling forecast that uses only past days |
| `backtest.py` | Exceptions, the [Kupiec test](glossary.md#kupiec-test) and the Basel zones |
| `evaluate.py` | Runs the backtest for `make eval` and writes the files above |
| `plots.py` | Draws the chart |
| `demo.py` | Runs the same backtest on simulated returns for `make demo` |
