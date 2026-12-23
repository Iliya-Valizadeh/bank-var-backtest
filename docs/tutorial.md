# Tutorial

This page walks you through one full run of bank-var-backtest, from a fresh clone to
the demo output. You need `uv`, `make`, and the Python version named in
`pyproject.toml`. `uv` can install that Python for you.

## Step 1: get the code

```bash
git clone https://github.com/Iliya-Valizadeh/bank-var-backtest.git
cd bank-var-backtest
```

## Step 2: install

```bash
make setup
```

## Step 3: run the demo

```bash
make demo
```

The demo makes simulated daily returns with calm and stormy stretches. It runs the
four [value at risk (VaR)](glossary.md#value-at-risk-var) models on them and prints
one row per model: the [exceptions](glossary.md#exception), the count expected, the
[Kupiec test](glossary.md#kupiec-test) p-value and the
[Christoffersen test](glossary.md#christoffersen-test) conditional coverage p-value.
The numbers are the same on every run.

## Step 4: run the real backtest

```bash
make eval
```

This fetches six bank stocks from Yahoo Finance and the 10-year yield from the Bank of
Canada. It builds both books, scores each model on every day it can, and writes
`reports/metrics.json` and the charts in `reports/figures/`. It takes a few minutes,
mostly to fit the [GARCH](glossary.md#garch) model. The README tables are built from that file.

Then run the seven-asset book and build the workbook and the slides from it:

```bash
make multi
make pack
```

`make report` runs `make eval` and then `make robustness`, the simulations and sensitivity
checks in [robustness.md](robustness.md). That takes about half an hour.
